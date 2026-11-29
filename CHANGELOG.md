# Changelog

Changes to the server's tools and to this guide, newest first.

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
