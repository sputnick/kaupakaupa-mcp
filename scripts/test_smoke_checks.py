"""Offline regression tests for failures the live smoke test must detect."""

import copy
import unittest

from test_mcp import check_search
from test_agent import summarize


class SearchChecksTest(unittest.TestCase):
    def setUp(self):
        self.result = {"structuredContent": {"total": 1, "word_matches": 1, "products": [{
            "id": "sample", "shop": "shop.example", "price": {"amount": 15000, "currency": "ISK"},
            "url": "https://go.kaupakaupa.is/c/sample",
        }]}}

    def test_discount_is_the_comparable_price(self):
        second = copy.deepcopy(self.result["structuredContent"]["products"][0])
        second["price"]["amount"] = 30000
        second["discount_price"] = {"amount": 16000, "currency": "ISK"}
        self.result["structuredContent"]["products"].append(second)
        check_search(self.result, word_only=True)
        second["discount_price"]["amount"] = 14000
        with self.assertRaisesRegex(RuntimeError, "ordered"):
            check_search(self.result, word_only=True)

    def test_wrong_currency_and_missing_links_fail(self):
        for field, value in [("price", {"amount": 15, "currency": "USD"}),
                             ("url", "https://go.kaupakaupa.is.example/c/sample"),
                             ("url", ""), ("shop", "")]:
            with self.subTest(field=field, value=value):
                result = copy.deepcopy(self.result)
                result["structuredContent"]["products"][0][field] = value
                with self.assertRaises(RuntimeError):
                    check_search(result)

    def test_missing_content_and_error_results_fail(self):
        for result in [{}, {"structuredContent": {"products": None}}, {"isError": True}]:
            with self.subTest(result=result), self.assertRaises(RuntimeError):
                check_search(result)

    def test_word_only_requires_matching_counts(self):
        self.result["structuredContent"]["word_matches"] = 0
        with self.assertRaisesRegex(RuntimeError, "counts"):
            check_search(self.result, word_only=True)

    def test_empty_result_is_valid(self):
        result = {"structuredContent": {"products": [], "total": 0, "word_matches": 0}}
        self.assertEqual(check_search(result, word_only=True)["total"], 0)

    def test_missing_counts_cannot_pass_as_empty_results(self):
        with self.assertRaisesRegex(RuntimeError, "counts"):
            check_search({"structuredContent": {"products": []}}, word_only=True)


class AgentEvidenceTest(unittest.TestCase):
    def test_claude_attempt_is_not_completed_evidence(self):
        attempt = {"type": "assistant", "message": {"content": [{
            "type": "tool_use", "id": "call1", "name": "mcp__plugin_kaupakaupa_kaupakaupa__search_products",
            "input": {"query": "coffee"},
        }]}}
        reply = {"type": "user", "message": {"content": [{
            "type": "tool_result", "tool_use_id": "call1", "is_error": True,
        }]}}
        self.assertEqual(summarize("claude", [attempt])["shopping_completed_calls"], 0)
        self.assertEqual(summarize("claude", [attempt, reply])["shopping_completed_calls"], 0)
        reply["message"]["content"][0]["is_error"] = False
        self.assertEqual(summarize("claude", [attempt, reply])["shopping_completed_calls"], 1)

    def test_codex_failure_or_unrelated_tool_is_not_shopping_evidence(self):
        event = {"type": "item.completed", "item": {
            "type": "mcp_tool_call", "server": "kaupakaupa", "tool": "search_products", "status": "failed",
        }}
        self.assertEqual(summarize("codex", [event])["shopping_completed_calls"], 0)
        event["item"]["status"] = "completed"
        self.assertEqual(summarize("codex", [event])["shopping_completed_calls"], 1)
        event["item"]["tool"] = "search_plugins"
        self.assertEqual(summarize("codex", [event])["shopping_tool_calls"], 0)


if __name__ == "__main__":
    unittest.main()
