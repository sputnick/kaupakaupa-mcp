# KaupaKaupa MCP

Connect an AI assistant to [KaupaKaupa](https://kaupakaupa.is), a product search engine over Icelandic online shops. The assistant can search products, compare prices across shops, read delivery costs and check whether a sale is real.

The server speaks the Model Context Protocol (MCP). Add this address to any client that supports remote MCP servers:

```
https://mcp.kaupakaupa.is/mcp
```

No sign-in, API key or OAuth is needed. The server is anonymous. Its tools search and describe products and never buy, reserve, or change the catalogue. When category-suggestion fields are advertised, the product-detail tools can also store an unverified suggestion for human review.

This repository holds the setup guide for each client and an agent skill that teaches an assistant how to shop well with the tools. The server itself is not in this repository.

## Install in ChatGPT

Public directory installation is **pending**. There is no published KaupaKaupa listing URL to use yet. Eligible accounts and workspaces can connect the remote server through ChatGPT's custom MCP setup; see the [ChatGPT guide](docs/clients.md#chatgpt). A custom server connection provides the tools; it does not install this repository's shopping skill or local taxonomy.

## Install in Codex

For the full plugin, add a local checkout or an extracted local package as a marketplace:

```bash
codex plugin marketplace add /absolute/path/to/kaupakaupa-mcp
codex plugin add kaupakaupa@kaupakaupa-mcp
```

This installs the shared shopping skill and connects the tools together. Installation of the 1.1.0 package was verified in Codex CLI 0.179.0. Fresh shopping conversations were tested with the earlier package in Codex CLI 0.177.4. GitHub marketplace installation of the pending changes and Codex desktop remain unverified. The package builds in this checkout; a build does not establish a public release.

For a developer who only wants the remote tools, use the direct connection:

```bash
codex mcp add kaupakaupa --url https://mcp.kaupakaupa.is/mcp
```

Choose the plugin or the direct connection in a session to avoid duplicate registrations.

## Install in Claude and other assistants

**Claude Code** can install the skill and server together; see [the skill](#the-skill) below. **Claude.ai and Claude Desktop** use a custom connector. See the [client guide](docs/clients.md) for setup and availability, including Cursor, Hermes, LM Studio and other MCP clients. Packaged shopping conversations have been tested in Claude Code 2.1.346; these CLI checks do not establish desktop or web compatibility.

## Flýtileið á íslensku

Tengdu aðstoðarmann við `https://mcp.kaupakaupa.is/mcp` til að leita að vörum og bera saman verð hjá íslenskum netverslunum. KaupaKaupa-tengingin krefst hvorki innskráningar né API-lykils. Sjá [leiðbeiningar fyrir ChatGPT, Codex, Claude og önnur forrit](docs/clients.md).

[Uppsetning og dæmi á íslensku](docs/is.md) útskýra muninn á viðbótinni og beinni tengingu. Opinber skráning viðbótarinnar er í undirbúningi.

Try one of these prompts.

- "Hvar er ódýrast að kaupa Nespresso kaffivél, og hver er sendingarkostnaðurinn?"
- "Find a waterproof men's winter jacket under 30,000 ISK, in stock, sorted by price."
- "Which shops sell the PlayStation 5 and how fresh are their prices?"

## Tools

| Tool | What it does |
|---|---|
| `search_products` | Keyword search with filters: category, price range, brand, shop, attributes, on sale, in stock, sort, and options to keep only products that match every word or to leave out accessories |
| `get_product` | One product: price, discount, delivery facts, when the price was checked, description, category trail |
| `get_products` | Up to 10 products at once, to compare candidates |
| `get_offers` | The shops whose listings were matched as the same product, cheapest first |
| `get_price_history` | How one product's price moved over 30 days, 90 days or all time, with its sale periods |
| `browse_categories` | The category tree, one level at a time |
| `get_shop` | A shop's profile by domain, or shops by name |
| `list_markets` | The markets served, with currency and default language |

Every amount is `{amount, currency}` in whole units. Every product and shop `url` in an answer is a `go.kaupakaupa.is` link that takes the shopper to the shop. KaupaKaupa records each click on such a link (which product or shop, when, from which assistant, and the browser's user agent). The click record holds no IP address; like any web server, ours logs the address of the browser that opens the link and keeps it for a few days, and the shop is told the visit came from KaupaKaupa. No shop pays for a place in the results: they are ranked by relevance or by the sort you ask for, and KaupaKaupa earns nothing from a click today. Answers never contain a shop's own web address: follow the link to reach the shop. The only market today is `is` (Iceland), with prices in ISK.

The server sends its own usage instructions to the client when it connects, and each tool carries a description. A client that only has the address still gets everything it needs.

When the tool schema includes category suggestions, an assistant can report a clearly incorrect category using `category_mismatch: true` and `expected_category` with a valid category code in `get_product`, or `category_feedback` entries for the products in `get_products`. The returned category is unchanged. Only `recorded` or `duplicate` in the feedback status confirms storage for review. `rejected` or `unavailable` means the suggestion was not stored.

## The skill

[`skills/kaupakaupa-shopping`](skills/kaupakaupa-shopping/SKILL.md) is an agent skill with worked recipes: cheapest delivered price, finding a gift, checking a sale, splitting a basket across shops. It also covers what to do when the data is imperfect, for example when a search for a phone returns mostly phone cases.

The installed skill includes a local category, attribute and value index in 32 locales. It can resolve filters missing from the live search preview, including individual shoe sizes. The remote MCP URL alone does not install this reference. Listings and availability still come from live searches.

To inspect the index from this checkout, use the optional Python 3 helper. The first command finds the category, the second lists its attributes, and the third looks up size 43.

```sh
python3 skills/kaupakaupa-shopping/scripts/taxonomy.py --locale is --query Íþróttaskór --limit 3
python3 skills/kaupakaupa-shopping/scripts/taxonomy.py --locale is --code aa-8-1
python3 skills/kaupakaupa-shopping/scripts/taxonomy.py --locale is --code aa-8-1 --attribute 87 --value 43
```

In Claude Code, one command connects the server and installs the skill together (Claude Code 2.1.275 or later):

```
/plugin install kaupakaupa --marketplace sputnick/kaupakaupa-mcp
```

On older versions run `/plugin marketplace add sputnick/kaupakaupa-mcp`, then `/plugin install kaupakaupa@kaupakaupa-mcp`. The skill then runs as `/kaupakaupa:kaupakaupa-shopping`, and Claude loads it by itself when you ask a shopping question.

For any other agent, point it at this repository, or copy the folder into the agent's skills directory. For Claude Code without the plugin that is `~/.claude/skills/` for all projects or `.claude/skills/` in one project:

```bash
git clone https://github.com/sputnick/kaupakaupa-mcp
cp -r kaupakaupa-mcp/skills/kaupakaupa-shopping ~/.claude/skills/
```

A copied skill does not connect the server for you. Add the address first (see the [client guide](docs/clients.md)).

## Pictures

Each product in `search_products`, `get_product` and `get_products` carries an `image_url` when the shop gave the product a picture:

```
https://go.kaupakaupa.is/i/<product id>/256.jpg
```

Replace `256.jpg` with `512.jpg` for the larger size. It is a small JPEG served by KaupaKaupa, so you can put it straight into a page, a table or a Markdown image. It carries only KaupaKaupa's own product id.

- A picture can be missing even when the link is there: the request then answers "not found". Have a fallback.
- When the server is busy fetching, the request answers 503 with a `Retry-After` header. Try again after that many seconds.
- Browsers may keep a copy but recheck with the server on each use, so a picture that is withdrawn stops showing.
- Limits per client address: 1,200 picture requests a minute, and 30 a minute and 500 a day for pictures the server has to fetch for the first time. Over a limit the answer is 429 with `Retry-After`.

### Pictures inside the reply (experimental)

`search_products` takes an optional `include_images: true`. The server then returns small JPEG pictures (at most 256 px) for up to the first four products, as image content after the text of the answer. The structured answer says which picture belongs to which product (`images`: `product_id` and `content_index`) and which products have no picture and why (`images_missing`).

- Each picture counts as one call against the rate limit.
- Every product on the page appears either in `images` or in `images_missing`. A picture can be missing because the shop refused (also when its robots.txt does not allow our reader), the file is too large or in a format the server cannot read, the product has none, or it was `not_requested`: pictures are tried for the first four products only.
- This is a test and may change or be withdrawn. Whether your client passes image content on to the model depends on the client.

## Limits and privacy

- Every answer says how much of the limit is left: a `rate_limit` object (`remaining_minute`, `remaining_day`) and a last text line such as "Rate limit: 19 calls left this minute, 1994 today". The figures are shared by every caller from the same address.
- 60 tool calls per minute and 2,000 per day per client address. Over the limit a tool answers "rate limit reached, try again in N s". In `get_products` each product counts as one call.
- Hosted assistants call from the vendor's servers, so their users share the limits of the vendor's addresses. Claude.ai calls from Anthropic's published address range, which has a higher limit of its own: 600 tool calls per minute and 50,000 per day for each of those addresses, shared by the Claude.ai users whose calls come from it. Other hosted assistants, such as ChatGPT, share the ordinary limits above.
- A search reaches at most 100 products (5 pages of 20). Narrow it with filters.
- Usage is counted per tool and client name, with the products returned, without the caller's address or the query text. Searches are logged like searches on the website.
- A click on a `go.kaupakaupa.is` link is recorded before the shop opens. The privacy policy says what the record holds and how long it is kept.
- Shops that KaupaKaupa has withdrawn from its results are never returned by any tool.

## Reading a search answer

- Each product carries a `snippet`, the start of the shop's own description, and its `availability` (`in_stock`, `out_of_stock`, or empty when the shop does not say).
- `total` is the size of the candidate set and includes loosely related products: a query with two real matches can report 200. `word_matches`, when present, is how many products match the words of the query. It is given on every page of a search with words, and left out when there is no query or the number is not known.
- With `match_words_only: true`, every product in the answer matches the words of the query: loosely related products are left out, and an empty answer stays empty instead of being retried with looser words. `word_matches` is then always present and equals `total`. Use it to rank one exact product by price; a listing can still match every word and be another variant.
- `result_categories` lists the categories of the products on the page, with codes you can filter by.
- With `leave_out_accessories: true`, cases, cables, chargers and other accessories are left out. It goes by category, which is assigned automatically, so a few can remain. When a search without it has many accessories among its word matches, the answer carries `accessories_note` with their share. A query that asks for a common accessory gets no note.

## Known limits of the data

The catalogue is built by crawling shops and classifying their products automatically. Expect these, and see the skill for how to work around each:

- Matching the same product across shops misses some products, so an empty `get_offers` answer does not prove that only one shop sells it.
- Categories are assigned automatically and are sometimes wrong.
- The `brand` field is the shop's own value. It can be missing or hold the shop's name.
- Not every product has a picture, and a picture link can answer "not found". Answers never carry a shop's own picture address.

## Feedback

Found a wrong price, a missed match or a tool that misbehaves? Contact [KaupaKaupa support](https://kaupakaupa.is/support/en/) or open an issue in this repository with the tool call and what you expected.

## Privacy

KaupaKaupa privacy policy: https://kaupakaupa.is/privacy/en/
