# Recipes

Each recipe lists the calls in order. Amounts are examples in ISK for the `is` market. Product ids are whatever the previous call returned.

## Best price for a named device

Example request: "Where can I find the best price for an iPhone 17 Pro 256GB?"

1. Search by model and storage in relevance order, leaving out accessories. A price floor can help remove placeholders and what is left.

   ```json
   {"query": "iPhone 17 Pro 256GB", "leave_out_accessories": true, "price_min": {"amount": 100000, "currency": "ISK"}, "sort": "relevance", "page_size": 12}
   ```

   To list only the listings that contain every word, cheapest first, search again with `match_words_only`:

   ```json
   {"query": "iPhone 17 Pro 256GB", "leave_out_accessories": true, "match_words_only": true, "sort": "price_asc", "in_stock_only": true, "page_size": 10}
   ```

2. Check `word_matches`, `result_categories`, names and snippets. Separate the exact Pro 256GB from Pro Max, other capacities, accessories, and listings with unconfirmed storage.
3. Pick a verified listing and call `get_offers` with its ID.
4. If the offers list is empty or short, use the verified search hits and broaden a narrow price band if needed. Look up details for any candidates needed to confirm the variant, freshness or delivery.
5. Present shop, item price, delivery status and price-check date. Rank confirmed delivered totals where available and label minimums or unknowns. Say which rows you matched by name.

## A gift within a budget

Example request: "A Christmas gift for a woman who likes outdoor sports and fitness, 10,000 to 30,000 ISK."

1. Run two or three searches with different keywords, each with the price range and `in_stock_only`. Use Icelandic and English words ("hlaupajakki", "running jacket", "jógadýna").

   ```json
   {"query": "hlaupajakki", "price_min": {"amount": 10000, "currency": "ISK"}, "price_max": {"amount": 30000, "currency": "ISK"}, "in_stock_only": true, "page_size": 20}
   ```

2. Use the `facets` in the answer to narrow: target gender, size and colour come back with ids you can pass in `attributes`.
3. When the user gives few preferences, explore distinct gift ideas and keep a short list of real choices across price points. Check details that affect recipient fit, such as adult sizing and whether an item requires another purchase.
4. Deduplicate equivalent variants and offers. Explain each item's fit. Call `get_products` only for shortlisted items whose information needs verification.
5. Say when a price is stale. To show the products, use each one's `image_url` (a small picture on KaupaKaupa's address; it may be missing). If your client cannot show linked pictures, repeat the search for the shortlist with `include_images: true` (experimental: up to four small pictures, one call each).

## Is this sale real?

Example request: "Is this Black Friday price actually a discount?"

1. `get_product` for the product. Note `price`, `discount_price`, `lowest_30d` and `is_lowest_price_30d`.
2. `get_price_history` with `range` `90d`.

   ```json
   {"product_id": "<id>", "range": "90d"}
   ```

3. Read the indexed retailer prices in `points` oldest first. Describe the duration of the preceding price and any increase just before the advertised drop. Compare the current price with earlier observations.
4. Read `sale_spans`. A span with no `to` is a sale still on. A span whose `to` is in the past is a sale that ended, so a low `lowest_30d` from it is not today's price. A span's `from` is the start of the range you asked for when the sale began before it; ask for `all` to see the real start. `lowest` and `highest` give the extremes of the range with their dates.
5. If the answer's `state` is `too_new`, there are fewer than 14 days of history. If it is `unavailable`, there is no history to show. If the user asked about this listing, report that limitation. If any suitable listing would answer the question, check one alternative before reporting what the available data supports.
6. `get_offers` (or the name-search fallback) to see whether another shop is cheaper anyway.

## Splitting a shopping list across shops

Example request: "I need these five things. How do I pay the least including delivery?"

1. Run one initial `search_products` per item with any required specifications and budget. Keep the eligible low-price options and note which shops cover several items.
2. For the split basket, start with the lowest eligible item prices you found. For the single-shop option, pick the shop that covers the most items at plausible prices. Make one or two targeted searches for missing items there. If several items still lack a match, explain that you could only verify a split basket.
3. Use `get_products` to verify finalists, up to 10 IDs per call. Check a shop's shipping profile only where it could change the comparison.
4. Add item subtotals by shop. Apply a delivery charge or threshold only when it applies to the basket, method, and destination. Show calculations based on a listed floor as conditional and mark missing or conflicting charges as unconfirmed.
5. Show the best supported single-shop and split options with product links. State which prices and charges you verified, and compare item subtotals where an all-in total is unavailable.

## Shopping locally with pickup

Example request: "Where can I pick this up today in Reykjavík?"

1. Find the candidates as above and keep those with `delivery.pickup_available` true. False means unknown, so do not rule a shop out on it; say you could not confirm pickup.
2. Call `get_shop` with each shop's `domain` to read its `city`.
3. Stock on the day and opening hours are not in the data. Tell the user to confirm with the shop through the link.

## Exploring a category

1. `browse_categories` with no `parent_code` lists the top level. Pass a returned `code` as `parent_code` to go deeper.
2. `product_count` is the size of the catalogue under that category, not the number of products currently on sale there. A small count can open an empty list.
3. Use a `code` in `category_codes` with `search_products`. Remember that a product can be filed under the wrong category.
