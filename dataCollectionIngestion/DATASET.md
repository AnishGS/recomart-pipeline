# Dataset Note

RecoMart is a fictional client from the assignment brief, so this project
uses a real public dataset to stand in for its production data.

## Source: Amazon "Musical Instruments" reviews (McAuley et al.)

- **Reviews** (`data/source/amazonRaw/reviews_MI_5.json`): 10,261 verified
  purchase reviews, 5-core (every user and item has ≥5 interactions), each with
  a `reviewerID`, `asin` (product ID), a 1–5 star `overall` rating, and a
  Unix timestamp — this is genuine e-commerce review/purchase behavior data,
  standing in for RecoMart's clickstream/purchase logs.
- **Metadata** (`data/source/amazonRaw/meta_MI.json`): product titles,
  category paths, and pricing for the same catalog — standing in for
  RecoMart's product catalog.

Downloaded directly from `https://snap.stanford.edu/data/amazon/productGraph/`
(Stanford SNAP mirror of the McAuley Amazon product data), no authentication
required. The dataset is real Amazon.com review and catalog data, so the
"e-commerce" framing is literal — real physical products (instruments, cables,
accessories, etc.) sold on a real e-commerce platform, with real category
taxonomies and real customer ratings.

## Conversion into RecoMart's pipeline format

[build_source_files.py](../dataCollectionIngestion/scripts/build_source_files.py) is a
one-time step (run before the ingestion pipeline) that:
1. Factorizes the string `reviewerID`/`asin` IDs into small integer
   `user_id`/`product_id` IDs (the rest of the pipeline expects integers)
2. Writes `data/source/_src_u.data` — tab-separated `user_id, item_id, rating,
   timestamp`, the same flat format the CSV ingestion source has always used
3. Writes `data/source/_src_products.jsonl` — one JSON object per product,
   consumed by [mock_api_server.py](../dataCollectionIngestion/scripts/mock_api_server.py)
   to serve as RecoMart's product-catalog REST API

## Known limitation

The Amazon dataset has no product "release date" equivalent, so
`release_date` is populated as `"unknown"` for all products (this is called
out explicitly rather than fabricated). Everything else (ratings, titles,
categories) is real catalog data.

## Dataset scale

| Metric | Value |
|---|---|
| Interactions (ratings) | 10,261 |
| Users | 1,429 |
| Products | 900 |
| Sparsity | 99.2% |

This sparsity level is realistic for e-commerce: most shoppers interact with
only a small fraction of the overall catalog, unlike a curated ratings
dataset where interactions are denser.
