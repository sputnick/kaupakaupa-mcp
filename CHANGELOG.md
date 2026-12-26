# Changelog

Changes to the server's tools and to this guide, newest first.

## 2026-12-26

- The server is listed in the official MCP Registry as `is.kaupakaupa/product-search`, version 1.0.0. `server.json` is that entry. Tools, answers and limits are unchanged.

## 2026-12-24

- Server: each tool call now also records which products were returned and at what price, as the privacy policy says. Tools, answers and limits are unchanged.
- Server: `word_matches` is now given on later pages, with a shops filter, and for queries with search operators (`or`, a leading minus, quotes).
- Server: pictures are read from a shop only when its robots.txt allows it; otherwise the product is listed as `refused` in `images_missing`, and its picture link may answer "not found".
- Server: `lowest_30d` is no longer above the current price right after a price cut, and `is_lowest_price_30d` now marks such a product when the history is long enough.
- Skill: drop the warning that `lowest_30d` can lag a price change by a day.

## 2026-12-23

- Server: common alternative field names are accepted, for example `limit` for `page_size`, `in_stock` for `in_stock_only` and `id` for `product_id`. The names in the tool schemas are unchanged and remain the ones to use. The same field sent under two names with different values is refused.
- Server: a `page_size` above 20 returns 20 products and is no longer refused.
- Server: a call with any other unknown field is still refused, and the message lists the fields the tool takes.
- Server: product searches and shop lookups can take up to 9 seconds before the server answers that it is busy (5 before).
- Server: `search_products` accepts `leave_out_accessories`, and an answer where accessories are common carries `accessories_note`.
- Skill and recipes: leave accessories out when the user wants the device; a price floor comes second.
- Server: a product on sale now shows the shop's normal price as `price` and what the shopper pays as `discount_price`, in `search_products`, `get_product` and `get_products`. More sales are reported this way than before, and `on_sale` returns only products with a real price cut.

## 2026-12-20

- Server: support the sessionless MCP protocol `2026-07-28` alongside existing session-based clients. Both versions were verified on the public endpoint.
- Plugin 1.1.0 combines the latest shopping skill, multilingual taxonomy reference, portable packaging for Codex and Claude, and the published client-limit and link guidance. The previous public Claude plugin version was 1.0.1.
- Documentation: explain optional category suggestions when the server advertises them, including the returned recording status.
- Evaluation: a failed or unfinished allowed tool, denied permission, or failed local command fails the execution gate even if a shopping call succeeded.

## 2026-12-14

- Skill: describe observed search limits without inventing retailer coverage; verify an exact variant before using it as an offers anchor, and name the `product_ids` batch parameter explicitly.
- Taxonomy: support regional locale selection and give an explicit English fallback when a label is missing. Tests now exercise lookup and TSV fallback in both extracted ZIP formats, with opt-in live filters derived from those files.
- Evaluation: compare direct MCP with installed natural or explicit invocation. Review prompts are maintained in the portable manifest; unsupported requests may complete without tool calls.
- Documentation: expand Icelandic onboarding, distinguish local installation from pending public listing, and refresh ChatGPT custom-connection guidance.
- Server: calls from Claude.ai's address range have a higher limit of their own, 600 tool calls per minute and 50,000 per day for each address in the range, because all Claude.ai users call from a few of Anthropic's addresses. Every other address keeps 60 a minute and 2,000 a day.
- Plugin: version `1.0.1`.

## 2026-12-13

- Prepared a multilingual category and attribute reference for the shopping skill. It includes localized values and an optional offline lookup helper. The remote tools are unchanged.
- Skill: conflicting model details and missing variant attributes stay outside the ranked comparison. Exact-model searches now have an initial four-search budget and reuse candidate details.
- Testing: added fresh packaged-plugin shopping conversations for Codex and Claude, plus regression checks for live word-only search, pagination, offer-price ordering and invalid input.
- Packaging: enforce archive size and entry limits. CI validates main-branch changes and creates a draft GitHub release with validated ZIPs and checksums on matching version tags.
- Server: the tool descriptions and the server's instructions say why to show the `url` as the link: it opens the product in its shop through `go.kaupakaupa.is`, which records the click. They no longer say "in place of the shop's own address".
- Server: every tool states `openWorldHint: false`: the tools read only KaupaKaupa's own catalogue.
- Plugin: `plugin.json` carries a version, `1.0.0`, raised with each release.
- Guide: the README says what a click on a link records, that no shop pays for a place in the results, and that no click earns KaupaKaupa money today.

## 2026-12-11

- Server: `search_products` takes `match_words_only`. With it set, an answer holds only products that match every word of the query, so a price sort no longer puts cheaper, merely related products ahead of the product asked for. `word_matches` is then always present. The skill uses it to compare prices for an exact model.
- Server: the `get_shop` free-shipping threshold is described as the shop's own figure, which can depend on delivery method and destination; product delivery figures cover home delivery. The fallback after an empty `get_offers` searches by model in relevance order and widens a price band before ruling out cheaper offers.
- Skill: compare verified variants, keep gift suggestions varied, treat delivery figures as conditional, and limit searches for a basket.

## 2026-12-10

- Added the local Agent Plugins package and Codex marketplace, reproducible ZIP builds, and separate validation and live smoke tests.
- Updated the shared shopping skill and recipes to compare verified variants, diversify gifts, distinguish delivery estimates from quotes, and describe indexed price history accurately.
- Replayed the shopping pilot and added a search limit for baskets of up to five items. Open-ended gift searches now start with physical products.

## 2026-12-01

- Server: products carry `image_url` again, now a small JPEG served by KaupaKaupa at `https://go.kaupakaupa.is/i/<product id>/256.jpg` (`512.jpg` for the larger size). It never contains a shop's address. A picture can be missing; a busy server answers 503 with `Retry-After`.

## 2026-11-30

- Server: each search result carries a `snippet`, the start of the shop's description.
- Server: `word_matches` says how many products match the words of the query; `total` is described as including loosely related products. The text of a search answer now opens with both numbers.
- Server: every answer carries `rate_limit` (`remaining_minute`, `remaining_day`, `resets_in_seconds`) and ends with a "Rate limit:" text line.
- Server: the text lines of products say "out of stock" or "stock unknown".
- Server: removed `categories` and `categories_note` from `search_products` (the list had no codes and could not be used to refine; use `result_categories`), and `serving_status` from `get_product` and `get_products` (it repeated `availability`).
- Server: shop-written text is cleaned more strictly: web addresses written in unusual forms and all control characters are removed.
- Server: the instructions tell assistants to search in the market's language as well as the user's.

## 2026-11-29

- Server (experimental pictures): large photos are no longer refused, `images_missing` now lists every product on the page without a picture, and products beyond the first four read `not_requested`.
- Server (experimental): `search_products` takes `include_images: true` and returns small JPEG pictures for up to the first four products as image content, with `images` and `images_missing` in the answer. Each picture counts as one call.
- Server: answers no longer contain any shop's own web address. Product and shop links carry only KaupaKaupa's own ids and are resolved when followed. Links handed out earlier keep working.
- Server: the `image_url` field is removed from `search_products`, `get_product` and `get_products`. Pictures will return in a later version, delivered by KaupaKaupa.
- Server: web addresses inside shop-written text (descriptions, a shop's about text) are removed.
- Server: matching the same product across shops finds more products, so `get_offers` lists other sellers more often. The search-by-name fallback stays for when it is empty.

## 2026-11-27 (evening)

- Server: searches sorted by price (`price_asc`, `price_desc`) or by `discount` now come back in that order on every page. The skill no longer asks you to re-sort a price-sorted page yourself.

## 2026-11-27 (afternoon)

- Skill: set a price floor on any price sort, read `get_shop` for the free-delivery threshold, and do not read a missing `sale_spans` as "no price drop". From a test of the README examples with two assistants.

## 2026-11-27

- First version of this repository: setup guide per client, the `kaupakaupa-shopping` skill and its recipes.
- Server: `get_offers` now says an empty list means no other listing can be shown, and gives a `reason`.
- Server: `search_products` answers list the categories of the returned products (`result_categories`).
- Server: three new tools, `get_products`, `get_price_history` and `list_markets`.
- Server: the instructions and tool descriptions warn about accessories in device searches, wrong categories, missed matches, shop-supplied brands and pictures that may not load.
