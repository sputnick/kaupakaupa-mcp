"""Install the local plugin in an isolated Codex profile and optionally test live searches."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path
from queue import Empty, Queue
from threading import Thread

from test_mcp import EXPECTED_TOOLS


def read_plugin(root, live=False):
    with tempfile.TemporaryDirectory(prefix="kaupakaupa-codex-test-") as temp:
        env = dict(os.environ, CODEX_HOME=temp)
        cwd = Path(temp) / "session"
        cwd.mkdir()
        for args in (["marketplace", "add", str(root)], ["add", "kaupakaupa@kaupakaupa-mcp"]):
            subprocess.run(["codex", "plugin", *args], cwd=cwd, env=env, check=True, timeout=45)
        command = [
            "codex", "app-server",
            "-c", f"sqlite_home={json.dumps(temp)}",
            "-c", f"log_dir={json.dumps(temp)}",
        ]
        with subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True, encoding="utf-8") as process:
            messages = Queue()

            def read_messages():
                for line in process.stdout:
                    messages.put(line)
                messages.put(None)

            Thread(target=read_messages, daemon=True).start()

            def send(method, params=None, request_id=None):
                message = {"method": method}
                if params is not None:
                    message["params"] = params
                if request_id is not None:
                    message["id"] = request_id
                process.stdin.write(json.dumps(message) + "\n")
                process.stdin.flush()

            def result(request_id):
                while True:
                    try:
                        line = messages.get(timeout=15)
                    except Empty as error:
                        raise RuntimeError(f"Codex timed out waiting for request {request_id}") from error
                    if line is None:
                        raise RuntimeError("Codex app-server exited before replying")
                    message = json.loads(line)
                    if message.get("id") == request_id:
                        if "error" in message:
                            raise RuntimeError(message["error"])
                        return message["result"]

            try:
                send("initialize", {"clientInfo": {"name": "kaupakaupa-plugin-test", "version": "1.0.0"}}, 1)
                result(1)
                send("initialized")
                send("plugin/read", {
                    "marketplacePath": str(root / ".agents/plugins/marketplace.json"),
                    "pluginName": "kaupakaupa",
                }, 2)
                plugin = result(2)["plugin"]
                send("skills/list", {"cwds": [str(cwd)]}, 3)
                skills = result(3)["data"][0]["skills"]
                if not any(skill["name"].split(":")[-1] == "kaupakaupa-shopping"
                           and skill["enabled"] and Path(skill["path"]).is_relative_to(Path(temp).resolve() / "plugins")
                           for skill in skills):
                    raise RuntimeError("Installed shopping skill was not enabled in the clean session")
                if live:
                    check_live(send, result)
                return plugin
            finally:
                process.terminate()
                process.wait(timeout=5)


def check_live(send, result):
    send("thread/start", {"ephemeral": True, "sandbox": "read-only"}, 4)
    thread = result(4)["thread"]["id"]
    send("mcpServerStatus/list", {"threadId": thread}, 5)
    servers = result(5)["data"]
    matches = [server for server in servers if "kaupakaupa" in server["name"]]
    if len(matches) != 1 or set(matches[0]["tools"]) != EXPECTED_TOOLS:
        raise RuntimeError(f"Unexpected installed inventory: {[(s['name'], list(s['tools'])) for s in matches]}")
    for index, (locale, query) in enumerate([("en", "iPhone 17 Pro 256GB"), ("is", "kaffivél")], 6):
        send("mcpServer/tool/call", {
            "threadId": thread, "server": matches[0]["name"], "tool": "search_products",
            "arguments": {"query": query, "locale": locale, "page_size": 3,
                          "sort": "price_asc", "match_words_only": True},
        }, index)
        answer = result(index)
        data = answer.get("structuredContent") or {}
        if answer.get("isError") or not data.get("products") or data.get("word_matches") != data["total"]:
            raise RuntimeError(f"Invalid installed search response for {locale}: {str(answer)[:300]}")
        print(f"{locale}: {len(data['products'])} word-matched results via installed plugin")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path(__file__).resolve().parents[1])
    parser.add_argument("--live", action="store_true", help="check installed tools and run two live searches")
    args = parser.parse_args()
    plugin = read_plugin(args.root.resolve(), args.live)
    if plugin["summary"]["name"] != "kaupakaupa" or plugin["mcpServers"] != ["kaupakaupa"]:
        raise RuntimeError("Codex did not discover the expected plugin and MCP server")
    skill_names = [skill["name"] for skill in plugin["skills"]]
    if skill_names not in (["kaupakaupa-shopping"], ["kaupakaupa:kaupakaupa-shopping"]):
        raise RuntimeError(f"Codex returned unexpected skills: {skill_names}")
    if plugin["hooks"]:
        raise RuntimeError("Codex discovered unexpected hooks")
    print("Codex installed the plugin, discovered its MCP server and enabled the shopping skill.")


if __name__ == "__main__":
    main()
