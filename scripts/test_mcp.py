"""Run a small anonymous smoke test against the configured public MCP endpoint."""

import argparse
import json
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_TOOLS = {
    "search_products", "get_product", "get_products", "get_offers",
    "get_price_history", "browse_categories", "get_shop", "list_markets",
}


def check_search(result, word_only=False):
    if result.get("isError"):
        raise RuntimeError(f"Search failed: {result.get('content')}")
    data = result.get("structuredContent")
    if not isinstance(data, dict) or not isinstance(data.get("products"), list):
        raise RuntimeError("Search lacks structured products")
    if word_only and (type(data.get("total")) is not int or data["total"] < 0 or
                      type(data.get("word_matches")) is not int or data["word_matches"] != data["total"]):
        raise RuntimeError("Word-only counts are missing or disagree")
    prices = []
    for product in data["products"]:
        price = product.get("discount_price") or product.get("price") or {}
        if price.get("currency") != "ISK" or type(price.get("amount")) is not int:
            raise RuntimeError("Product lacks a whole-unit ISK price")
        if price["amount"] < 0 or not product.get("id") or not product.get("shop"):
            raise RuntimeError("Product identity, retailer or price is invalid")
        link = urlparse(product.get("url", ""))
        if link.scheme != "https" or link.netloc != "go.kaupakaupa.is":
            raise RuntimeError("Product lacks a supplied KaupaKaupa HTTPS link")
        prices.append(price["amount"])
    if word_only and prices != sorted(prices):
        raise RuntimeError("Ascending word-only search is not ordered by offer price")
    return data


def check_word_matching(connection):
    arguments = {"query": "iPhone 17 Pro 256GB", "match_words_only": True,
                 "in_stock_only": True, "sort": "price_asc", "page_size": 1}
    pages = []
    for page in (1, 2):
        result = connection.request("tools/call", {
            "name": "search_products", "arguments": {**arguments, "page": page},
        })
        pages.append(check_search(result, word_only=True))
        time.sleep(1)
    first, second = pages
    if first["total"] == second["total"] and first["total"] > 1:
        if not first["products"] or not second["products"]:
            raise RuntimeError("Word-only pagination omitted a page of results")
        if first["products"][0]["id"] == second["products"][0]["id"]:
            raise RuntimeError("Word-only pagination repeated the first product")
        check_search({"structuredContent": {**first, "products": first["products"] + second["products"]}},
                     word_only=True)
    if any(product.get("availability") != "in_stock" for page in pages for product in page["products"]):
        raise RuntimeError("In-stock-only search returned an unavailable product")
    empty = connection.request("tools/call", {
        "name": "search_products",
        "arguments": {**arguments, "query": "kksmoketest" + uuid.uuid4().hex},
    })
    data = check_search(empty, word_only=True)
    if data["products"] or data.get("total") != 0:
        raise RuntimeError("Unmatched word-only search returned related products")
    blank = connection.request("tools/call", {
        "name": "search_products", "arguments": {**arguments, "query": ""},
    })
    message = " ".join(block.get("text", "") for block in blank.get("content", []))
    if not blank.get("isError") or "nonempty query" not in message:
        raise RuntimeError("Blank word-only query did not return its validation error")
    print("Word-only pagination, empty results and blank-query rejection passed.")


class McpConnection:
    def __init__(self, endpoint):
        self.endpoint = endpoint
        self.headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        self.request_id = 0

    def request(self, method, params=None, notification=False):
        self.request_id += 1
        payload = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        if not notification:
            payload["id"] = self.request_id
        request = Request(self.endpoint, json.dumps(payload).encode(), self.headers)
        started = time.monotonic()
        with urlopen(request, timeout=20) as response:
            if method == "initialize" and response.headers.get("Mcp-Session-Id"):
                self.headers["Mcp-Session-Id"] = response.headers["Mcp-Session-Id"]
            if notification:
                if response.status != 202:
                    raise RuntimeError(f"Expected notification HTTP 202, got {response.status}")
                return None
            if response.headers.get_content_type() == "text/event-stream":
                message = self.read_event(response)
            else:
                message = json.load(response)
        if message.get("id") != self.request_id or "result" not in message:
            raise RuntimeError(f"{method}: unexpected JSON-RPC response")
        print(f"{method} {params.get('name', '') if params else ''} {(time.monotonic() - started) * 1000:.0f} ms")
        return message["result"]

    def read_event(self, response):
        data = []
        for line in response:
            line = line.decode().rstrip("\r\n")
            if line.startswith("data:"):
                data.append(line[5:].lstrip())
            if not line and data:
                message = json.loads("\n".join(data))
                if message.get("id") == self.request_id:
                    return message
                data.clear()
        raise RuntimeError("MCP event stream closed before the response")

    def close(self):
        if "Mcp-Session-Id" not in self.headers:
            return
        with urlopen(Request(self.endpoint, headers=self.headers, method="DELETE"), timeout=10) as response:
            if response.status not in (200, 202, 204):
                raise RuntimeError(f"Unexpected session close status: {response.status}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shopping", action="store_true", help="also run two small catalogue searches")
    parser.add_argument("--word-matching", action="store_true", help="run four word-only regression calls")
    args = parser.parse_args()
    config = json.loads((ROOT / "mcp.json").read_text(encoding="utf-8"))
    connection = McpConnection(config["mcpServers"]["kaupakaupa"]["url"])
    try:
        result = connection.request("initialize", {
            "protocolVersion": "2025-11-25", "capabilities": {},
            "clientInfo": {"name": "kaupakaupa-python-smoke", "version": "1.0.0"},
        })
        connection.headers["Mcp-Protocol-Version"] = result["protocolVersion"]
        connection.request("notifications/initialized", notification=True)
        tools = connection.request("tools/list")["tools"]
        if {tool["name"] for tool in tools} != EXPECTED_TOOLS:
            raise RuntimeError("Tool discovery does not match the documented catalogue")
        if not all(tool.get("inputSchema") and tool.get("outputSchema") for tool in tools):
            raise RuntimeError("Tool schema missing")
        result = connection.request("tools/call", {"name": "list_markets", "arguments": {}})
        markets = result.get("structuredContent", {}).get("markets", [])
        if result.get("isError") or not any(market.get("code") == "is" and market.get("currency") == "ISK"
                                            for market in markets):
            raise RuntimeError("The Icelandic market did not return an ISK result")
        if args.shopping:
            for query, locale in [("iPhone 17 Pro 256GB", "en"), ("kaffivél", "is")]:
                result = connection.request("tools/call", {
                    "name": "search_products",
                    "arguments": {"query": query, "locale": locale, "page_size": 5, "sort": "relevance"},
                })
                if not check_search(result)["products"]:
                    raise RuntimeError(f"No usable search results for {query!r}")
                print(f"{locale}: {len(result['structuredContent']['products'])} candidates")
                time.sleep(1)
        if args.word_matching:
            search = next(tool for tool in tools if tool["name"] == "search_products")
            if "match_words_only" not in search["inputSchema"].get("properties", {}):
                raise RuntimeError("Word-only search is missing from the live schema")
            check_word_matching(connection)
    finally:
        connection.close()
    print("Live MCP smoke test passed.")


if __name__ == "__main__":
    main()
