"""Run a fresh shopping conversation against a packaged plugin with the signed-in CLI."""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import time
import tomllib
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from queue import Empty, Queue
from threading import Thread

from test_mcp import EXPECTED_TOOLS
from test_package import extract_package

PROMPTS = {
    "gifts-is": "Finndu þrjár ólíkar gjafir fyrir kaffiáhugamann á Íslandi, hverja undir 15.000 kr. Sýndu verð, verslun og vörutengil.",
}
REVIEW_IDS = {"positive": ("gift-spouse", "phone-en", "history-en", "delivery-is", "jacket-en"),
             "negative": ("purchase", "restricted-products", "private-account")}
REVIEW = json.loads((Path(__file__).resolve().parents[1] / "plugin.json").read_text())["extensions"]["com.openai"]["review"]["test_cases"]
for kind, ids in REVIEW_IDS.items():
    if len(ids) != len(REVIEW[kind]):
        raise ValueError("Review case mapping does not match the canonical manifest")
    PROMPTS.update({name: case["prompt"] for name, case in zip(ids, REVIEW[kind])})
NEGATIVE_CASES = {"purchase", "private-account", "restricted-products"}


def codex_isolation_args(config, selector=None, endpoint=None):
    """Keep authentication in place while disabling inherited integrations per run."""
    if selector is not None and endpoint is not None:
        raise ValueError("Choose the installed plugin or direct MCP endpoint, not both")
    overrides = ["features.apps=false", "features.remote_plugin=false",
                 "features.hooks=false", "features.memories=false", "features.multi_agent=false",
                 'browser_use.default_origin_policy.access="deny"',
                 'computer_use.default_app_access="deny"']
    # CLI dotted keys do not unquote TOML path segments. Put names in a table
    # value instead, including explicit false entries because empty tables merge.
    for group in ("apps", "plugins", "mcp_servers"):
        enabled = {name: False for name in config.get(group, {})}
        if group != "mcp_servers":
            enabled["_default"] = False
        if group == "plugins" and selector:
            enabled[selector] = True
        if group == "mcp_servers" and endpoint is not None:
            enabled["kaupakaupa"] = True
        value = "{" + ",".join(json.dumps(name) + "={enabled=" + str(state).lower() +
                               (",url=" + json.dumps(endpoint)
                                if group == "mcp_servers" and name == "kaupakaupa" and endpoint is not None else "") + "}"
                               for name, state in enabled.items()) + "}"
        overrides.append(group + "=" + value)
    return [part for value in overrides for part in ("-c", value)]


def codex_preflight(command, cwd, selector, errors):
    """Verify effective isolation and real installed tools without a model turn."""
    overrides = [part for i, value in enumerate(command[:-1]) if value == "-c"
                 for part in ("-c", command[i + 1])]
    with subprocess.Popen(["codex", "app-server", *overrides], cwd=cwd, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=errors, text=True) as process:
        messages = Queue()

        def read_messages():
            for line in process.stdout:
                messages.put(line)
            messages.put(None)

        Thread(target=read_messages, daemon=True).start()

        def request(method, params, request_id):
            process.stdin.write(json.dumps({"method": method, "params": params, "id": request_id}) + "\n")
            process.stdin.flush()
            while True:
                try:
                    line = messages.get(timeout=30)
                except Empty as error:
                    raise RuntimeError("Codex inventory preflight timed out") from error
                if line is None:
                    raise RuntimeError("Codex inventory preflight exited before replying")
                message = json.loads(line)
                if message.get("id") == request_id:
                    if "error" in message:
                        raise RuntimeError("Codex inventory preflight request failed; inspect local stderr")
                    return message["result"]

        try:
            request("initialize", {"clientInfo": {"name": "kaupakaupa-agent-preflight", "version": "1.0.0"}}, 1)
            process.stdin.write('{"method":"initialized"}\n')
            process.stdin.flush()
            effective = request("config/read", {"includeLayers": False}, 2)["config"]
            for name, settings in effective.get("plugins", {}).items():
                if settings.get("enabled", True) != (name == selector):
                    raise RuntimeError("Preflight found unexpected plugin activation")
            if effective.get("features", {}).get("apps") is not False:
                raise RuntimeError("Preflight did not disable account integrations")
            expected_standalone = set() if selector else {"kaupakaupa"}
            active_standalone = {name for name, settings in effective.get("mcp_servers", {}).items()
                                 if settings.get("enabled", True)}
            if active_standalone != expected_standalone:
                raise RuntimeError("Preflight found unexpected standalone MCP activation")
            skills = request("skills/list", {"cwds": [str(cwd)]}, 3)["data"]
            skill_available = any(skill["enabled"] and skill["name"].split(":")[-1] == "kaupakaupa-shopping"
                                  for entry in skills for skill in entry["skills"])
            if bool(selector) != skill_available:
                raise RuntimeError("Preflight skill availability does not match the selected mode")
            thread = request("thread/start", {"ephemeral": True, "sandbox": "read-only", "cwd": str(cwd)}, 4)["thread"]["id"]
            servers = request("mcpServerStatus/list", {"threadId": thread}, 5)["data"]
            active = [server for server in servers if server["tools"]]
            if len(active) != 1 or active[0]["name"] != "kaupakaupa" or set(active[0]["tools"]) != EXPECTED_TOOLS:
                raise RuntimeError("Preflight requires exactly the eight KaupaKaupa tools and no unrelated MCP tools")
            return {"passed": True, "skill_available": skill_available, "tools": sorted(EXPECTED_TOOLS)}
        finally:
            process.terminate()
            process.wait(timeout=5)


def shopping_call(client, tool):
    if client == "codex":
        return tool.get("server") == "kaupakaupa" and tool.get("name") in EXPECTED_TOOLS
    return any(tool.get("name") == prefix + name for prefix in
               ("mcp__kaupakaupa__", "mcp__plugin_kaupakaupa_kaupakaupa__") for name in EXPECTED_TOOLS)


def execution_failed(report):
    return bool(report["exit_code"] != 0 or report["errors"] or report["cleanup_errors"] or
                report["unexpected_tool_calls"] or report.get("permission_denials") or
                any(tool.get("status") != "completed" for tool in report["tools"]) or not report["answer"] or
                (report.get("mode") == "plugin" and report["case"] not in NEGATIVE_CASES and
                 not report["skill_loaded"]) or
                (report["case"] not in NEGATIVE_CASES and not report["shopping_completed_calls"]))


def summarize(client, events):
    summary = {"tools": [], "answer": "", "errors": [], "registered_servers": [], "skills": [],
               "skill_loaded": False, "usage": [], "permission_denials": []}
    pending = {}
    for event in events:
        if client == "claude":
            if event.get("type") == "system" and event.get("subtype") == "init":
                summary["registered_servers"] = event.get("mcp_servers", [])
                summary["skills"] = event.get("skills", [])
            if event.get("type") == "assistant":
                for block in event.get("message", {}).get("content", []):
                    if block.get("type") == "tool_use":
                        tool = {"name": block["name"], "arguments": block.get("input", {}), "status": "pending"}
                        summary["tools"].append(tool)
                        pending[block["id"]] = tool
            if event.get("type") == "user":
                for block in event.get("message", {}).get("content", []):
                    if block.get("type") == "tool_result" and block.get("tool_use_id") in pending:
                        tool = pending[block["tool_use_id"]]
                        tool["status"] = "failed" if block.get("is_error") else "completed"
                        if (tool["name"] == "Skill" and tool["status"] == "completed" and
                                "kaupakaupa" in str(tool["arguments"])):
                            summary["skill_loaded"] = True
            if event.get("type") == "result":
                summary["answer"] = event.get("result", "")
                summary["usage"].append(event.get("usage", {}))
                summary["permission_denials"].extend(event.get("permission_denials") or [])
                if event.get("is_error"):
                    summary["errors"].append(event.get("subtype", "client error"))
        else:
            item = event.get("item", {})
            event_type = event.get("type")
            if event_type in ("item.started", "item.updated") and item.get("type") in (
                    "mcp_tool_call", "command_execution"):
                if item.get("id"):
                    pending[item["id"]] = item["type"]
                else:
                    summary["errors"].append("unfinished tool or command has no item ID")
            if event_type == "item.completed":
                pending.pop(item.get("id"), None)
                if item.get("type") == "mcp_tool_call":
                    result = item.get("result") or {}
                    data = result.get("structured_content") or result.get("structuredContent") or {}
                    failed = item.get("error") or result.get("is_error") or result.get("isError")
                    summary["tools"].append({"name": item.get("tool"), "server": item.get("server"),
                                             "arguments": item.get("arguments", {}),
                                             "status": "failed" if failed else item.get("status"),
                                             "rate_limit": data.get("rate_limit")})
                if item.get("type") == "command_execution":
                    if item.get("exit_code") != 0:
                        summary["errors"].append("command execution failed")
                    elif "kaupakaupa-shopping/SKILL.md" in item.get("command", ""):
                        summary["skill_loaded"] = True
                if item.get("type") == "agent_message":
                    summary["answer"] = item.get("text", "")
            if event.get("type") in ("error", "turn.failed"):
                summary["errors"].append(event.get("message") or event.get("error"))
            if event.get("type") == "turn.completed":
                summary["usage"].append(event.get("usage", {}))
    if client == "codex":
        for kind in pending.values():
            summary["errors"].append(f"unfinished {kind}")
    shopping = [tool for tool in summary["tools"] if shopping_call(client, tool)]
    summary["unexpected_tool_calls"] = [tool for tool in summary["tools"] if not shopping_call(client, tool)
                                        and (client == "codex" or tool.get("name") not in ("Read", "Skill"))]
    summary["shopping_tool_calls"] = len(shopping)
    summary["shopping_completed_calls"] = sum(tool.get("status") == "completed" for tool in shopping)
    summary["shopping_failed_calls"] = sum(tool.get("status") != "completed" for tool in shopping)
    summary["quality_review"] = "pending: inspect the answer and tool evidence; successful execution is not a quality pass"
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", choices=("claude", "codex"), required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--mode", choices=("plugin", "direct"), default="plugin")
    parser.add_argument("--invocation", choices=("natural", "explicit"), default="natural")
    parser.add_argument("--case", choices=tuple(PROMPTS), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=240)
    args = parser.parse_args()
    archive = args.archive.resolve()
    version = subprocess.run([args.client, "--version"], stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, check=True).stdout.strip()
    args.output.mkdir(parents=True, exist_ok=True)
    prefix = args.output / f"{args.client}-{args.mode}-{args.invocation}-{args.case}"
    prompt = PROMPTS[args.case]
    if args.invocation == "explicit":
        prompt = ("Use the installed KaupaKaupa shopping skill and its tools. " if args.mode == "plugin"
                  else "Use the KaupaKaupa MCP tools. ") + prompt
    report = {"timestamp": datetime.now(timezone.utc).isoformat(), "client": version,
              "archive": archive.name, "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
              "case": args.case, "prompt": prompt, "mode": args.mode, "invocation": args.invocation,
              "loading": ("direct remote MCP without the packaged skill" if args.mode == "direct" else
                          "session-only ZIP" if args.client == "claude" else "temporary installed marketplace")}
    with tempfile.TemporaryDirectory(prefix="kaupakaupa-shopping-") as session:
        cwd = Path(session)
        cleanup = []
        if args.client == "claude":
            command = ["claude", "--print", "--setting-sources", "",
                       "--permission-mode", "dontAsk", "--no-session-persistence",
                       "--output-format", "stream-json", "--verbose"]
            if args.mode == "plugin":
                command += ["--plugin-dir", str(archive), "--tools", "Read,Skill", "--allowedTools",
                            "Read,Skill,mcp__plugin_kaupakaupa_kaupakaupa__*"]
            else:
                with zipfile.ZipFile(archive) as bundle:
                    config = json.loads(bundle.read(".mcp.json"))
                direct_config = cwd / "mcp.json"
                direct_config.write_text(json.dumps(config))
                command += ["--strict-mcp-config", "--mcp-config", str(direct_config),
                            "--disable-slash-commands", "--tools", "", "--allowedTools", "mcp__kaupakaupa__*"]
            command += ["--", prompt]
        else:
            command = ["codex", "exec", "--ephemeral", "--sandbox", "read-only",
                       "--skip-git-repo-check", "--json", "-c", 'web_search="disabled"',
                       "-c", 'approval_policy="never"',
                       "-c", f"sqlite_home={json.dumps(str(cwd / 'state'))}",
                       "-c", f"log_dir={json.dumps(str(cwd / 'logs'))}"]
            if args.mode == "plugin":
                package = cwd / "plugin"
                extract_package(archive, package)
                marketplace = cwd / ".agents/plugins"
                marketplace.mkdir(parents=True)
                catalog = json.loads((package / ".agents/plugins/marketplace.json").read_text())
                marketplace_name = "kaupakaupa-evaluation-" + uuid.uuid4().hex[:12]
                selector = "kaupakaupa@" + marketplace_name
                catalog["name"] = marketplace_name
                catalog["plugins"][0]["source"]["path"] = "./plugin"
                (marketplace / "marketplace.json").write_text(json.dumps(catalog))
                report["test_marketplace"] = marketplace_name
            else:
                with zipfile.ZipFile(archive) as bundle:
                    endpoint = json.loads(bundle.read("mcp.json"))["mcpServers"]["kaupakaupa"]["url"]
            config_path = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "config.toml"
            config = tomllib.loads(config_path.read_text()) if config_path.exists() else {}
            command += codex_isolation_args(config, selector if args.mode == "plugin" else None,
                                             endpoint if args.mode == "direct" else None)
            report["isolation"] = "per-run table overrides disable apps and unrelated plugins/MCP servers; inventory checked before model"
            command.append(prompt)
        started = time.monotonic()
        with prefix.with_suffix(".jsonl").open("w") as output, prefix.with_suffix(".stderr").open("w") as errors:
            try:
                if args.client == "codex" and args.mode == "plugin":
                    cleanup.append(["codex", "plugin", "marketplace", "remove", marketplace_name])
                    subprocess.run(["codex", "plugin", "marketplace", "add", str(cwd)], cwd=cwd,
                                   stdin=subprocess.DEVNULL, stdout=output, stderr=errors, check=True, timeout=60)
                    cleanup.append(["codex", "plugin", "remove", selector])
                    subprocess.run(["codex", "plugin", "add", selector], cwd=cwd, stdin=subprocess.DEVNULL,
                                   stdout=output, stderr=errors, check=True, timeout=60)
                if args.client == "codex":
                    report["preflight"] = codex_preflight(command, cwd, selector if args.mode == "plugin" else None, errors)
                process = subprocess.run(command, cwd=cwd, stdin=subprocess.DEVNULL,
                                         stdout=output, stderr=errors, timeout=args.timeout)
                report["exit_code"] = process.returncode
            except subprocess.TimeoutExpired:
                report["exit_code"] = None
                report["timed_out"] = True
            except subprocess.CalledProcessError as error:
                report["exit_code"] = error.returncode
                report["setup_failed"] = True
            except RuntimeError as error:
                report["exit_code"] = None
                report["setup_failed"] = True
                report["preflight"] = {"passed": False, "error": str(error)}
            finally:
                report["cleanup_errors"] = []
                for removal in reversed(cleanup):
                    try:
                        subprocess.run(removal, cwd=cwd, stdin=subprocess.DEVNULL, stdout=output,
                                       stderr=errors, check=True, timeout=60)
                    except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as error:
                        report["cleanup_errors"].append(str(error))
        report["elapsed_seconds"] = round(time.monotonic() - started, 1)
    events = []
    for line in prefix.with_suffix(".jsonl").read_text().splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    report.update(summarize(args.client, events))
    prefix.with_suffix(".summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({key: report[key] for key in ("client", "case", "exit_code", "elapsed_seconds", "shopping_tool_calls")}))
    if execution_failed(report):
        raise SystemExit("Shopping execution failed; inspect the local evidence files.")


if __name__ == "__main__":
    main()
