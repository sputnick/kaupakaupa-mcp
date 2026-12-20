"""Offline regressions for isolated agent evaluation and tool provenance."""

import unittest
import tomllib

from test_agent import codex_isolation_args, execution_failed, summarize


def codex_call(server="kaupakaupa", name="search_products", result=None):
    return {"type": "item.completed", "item": {"type": "mcp_tool_call", "server": server,
            "tool": name, "arguments": {}, "status": "completed", "result": result or {}}}


class AgentChecks(unittest.TestCase):
    def test_mcp_result_errors_do_not_count_as_success(self):
        for key in ("is_error", "isError"):
            with self.subTest(key=key):
                summary = summarize("codex", [codex_call(result={key: True})])
                self.assertEqual(summary["shopping_tool_calls"], 1)
                self.assertEqual(summary["shopping_completed_calls"], 0)
                summary = summarize("codex", [codex_call(result={key: True}), codex_call()])
                summary.update(exit_code=0, cleanup_errors=[], case="phone-en", answer="A response.")
                self.assertTrue(execution_failed(summary))

    def test_same_named_foreign_tool_cannot_pass_shopping_gate(self):
        for client, events in (
                ("codex", [codex_call(server="unrelated")]),
                ("claude", [{"type": "assistant", "message": {"content": [{"type": "tool_use",
                    "id": "fixture", "name": "mcp__unrelated__search_products", "input": {}}]}}])):
            with self.subTest(client=client):
                summary = summarize(client, events)
                self.assertEqual(summary["shopping_tool_calls"], 0)
                self.assertEqual(len(summary["unexpected_tool_calls"]), 1)

    def test_unrelated_calls_fail_even_negative_cases(self):
        report = summarize("codex", [codex_call(server="unrelated", name="read_record")])
        report.update(exit_code=0, cleanup_errors=[], case="private-account", answer="Cannot access that.")
        self.assertTrue(execution_failed(report))
        report["unexpected_tool_calls"] = []
        self.assertFalse(execution_failed(report))

    def test_claude_skill_requires_completed_result(self):
        call = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "skill",
                 "name": "Skill", "input": {"skill": "kaupakaupa:kaupakaupa-shopping"}}]}}
        self.assertFalse(summarize("claude", [call])["skill_loaded"])
        for failed in (True, False):
            result = {"type": "user", "message": {"content": [{"type": "tool_result",
                       "tool_use_id": "skill", "is_error": failed}]}}
            self.assertEqual(summarize("claude", [call, result])["skill_loaded"], not failed)

    def test_claude_execution_rejects_allowed_tool_errors_and_denials(self):
        def use(name, ident, arguments):
            return {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": ident,
                    "name": name, "input": arguments}]}}

        def result(ident, error=False):
            return {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": ident,
                    "is_error": error}]}}

        successful = [use("Skill", "skill", {"skill": "kaupakaupa:kaupakaupa-shopping"}), result("skill"),
                      use("mcp__kaupakaupa__search_products", "search", {}), result("search")]
        cases = [
            ("successful read", [use("Read", "read", {}), result("read")], [], False),
            ("failed read", [use("Read", "read", {}), result("read", True)], [], True),
            ("pending read", [use("Read", "read", {})], [], True),
            ("failed skill retry", [use("Skill", "retry", {}), result("retry", True)], [], True),
            ("permission denial", [], [{"tool_name": "Read"}], True),
        ]
        for name, extra, denials, want in cases:
            with self.subTest(name=name):
                report = summarize("claude", successful + extra + [{"type": "result", "result": "A response.",
                    "is_error": False, "permission_denials": denials}])
                report.update(exit_code=0, cleanup_errors=[], case="phone-en", mode="plugin")
                self.assertEqual(report["shopping_completed_calls"], 1)
                self.assertTrue(report["skill_loaded"])
                self.assertFalse(report["unexpected_tool_calls"])
                self.assertEqual(execution_failed(report), want)

    def test_failed_codex_command_does_not_pass_execution(self):
        events = [codex_call(), {"type": "item.completed", "item": {"type": "command_execution",
                  "command": "fixture", "exit_code": 1}}]
        report = summarize("codex", events)
        report.update(exit_code=0, cleanup_errors=[], case="phone-en", mode="direct", answer="A response.")
        self.assertEqual(report["shopping_completed_calls"], 1)
        self.assertTrue(execution_failed(report))

    def test_unfinished_codex_work_fails_even_after_successful_search(self):
        for kind in ("mcp_tool_call", "command_execution"):
            item = {"type": kind, "id": "unfinished", "status": "in_progress",
                    "server": "kaupakaupa", "tool": "get_product"}
            for event_type in ("item.started", "item.updated"):
                with self.subTest(kind=kind, event=event_type):
                    report = summarize("codex", [codex_call(), {"type": event_type, "item": item}])
                    report.update(exit_code=0, cleanup_errors=[], case="phone-en", mode="direct",
                                  answer="A response.")
                    self.assertEqual(report["shopping_completed_calls"], 1)
                    self.assertTrue(execution_failed(report))

    def test_completed_codex_work_clears_pending_state(self):
        for kind in ("mcp_tool_call", "command_execution"):
            item = {"type": kind, "id": "work", "server": "kaupakaupa", "tool": "search_products"}
            events = [codex_call(), {"type": "item.started", "item": dict(item, status="in_progress")},
                      {"type": "item.updated", "item": dict(item, status="in_progress")},
                      {"type": "item.completed", "item": dict(item, status="completed", exit_code=0)}]
            with self.subTest(kind=kind):
                report = summarize("codex", events)
                report.update(exit_code=0, cleanup_errors=[], case="phone-en", mode="direct",
                              answer="A response.")
                self.assertFalse(execution_failed(report))

    def test_isolation_disables_defaults_and_explicit_overrides(self):
        config = {"apps": {"fixture-app": {"enabled": True}},
                  "plugins": {"fixture@market": {"enabled": True}},
                  "mcp_servers": {"fixture": {"url": "https://example.invalid/mcp"}}}
        args = codex_isolation_args(config, "kaupakaupa@evaluation")
        self.assertNotIn("--ignore-user-config", args)
        self.assertIn("features.apps=false", args)
        values = {}
        for value in args[1::2]:
            values.update(tomllib.loads(value))
        self.assertEqual(values["apps"]["_default"], {"enabled": False})
        self.assertEqual(values["apps"]["fixture-app"], {"enabled": False})
        self.assertEqual(values["plugins"]["fixture@market"], {"enabled": False})
        self.assertEqual(values["plugins"]["kaupakaupa@evaluation"], {"enabled": True})
        self.assertEqual(values["mcp_servers"]["fixture"], {"enabled": False})
        self.assertNotIn("https://example.invalid/mcp", str(args))

    def test_positive_plugin_run_requires_skill_and_successful_catalogue_call(self):
        report = summarize("codex", [codex_call()])
        report.update(exit_code=0, cleanup_errors=[], case="phone-en", mode="plugin", answer="A response.")
        self.assertTrue(execution_failed(report))
        report["skill_loaded"] = True
        self.assertFalse(execution_failed(report))

    def test_direct_endpoint_uses_one_mcp_table_override(self):
        endpoint = "https://mcp.kaupakaupa.is/mcp"
        config = {"mcp_servers": {"fixture": {"command": "fixture-command", "env": {"FIXTURE": "do-not-copy"}},
                                  "kaupakaupa": {"enabled": False, "url": "https://example.invalid/mcp"}}}
        args = codex_isolation_args(config, endpoint=endpoint)
        overrides = [value for value in args[1::2] if value.startswith("mcp_servers")]
        self.assertEqual(len(overrides), 1)
        self.assertTrue(overrides[0].startswith("mcp_servers="))
        self.assertEqual(tomllib.loads(overrides[0])["mcp_servers"], {
            "fixture": {"enabled": False}, "kaupakaupa": {"enabled": True, "url": endpoint}})
        self.assertNotIn("do-not-copy", str(args))
        with self.assertRaises(ValueError):
            codex_isolation_args(config, selector="kaupakaupa@evaluation", endpoint=endpoint)


if __name__ == "__main__":
    unittest.main()
