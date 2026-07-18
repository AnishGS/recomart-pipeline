"""
One-time preparation step: converts the raw Amazon "Musical Instruments"
review + metadata dump (data/source/amazonRaw/) into the simple flat
source files the ingestion scripts read from:

  - data/source/_src_u.data      -> tab-separated user_id, item_id, rating, timestamp
  - data/source/_src_products.jsonl -> one product JSON object per line

This is the realistic upstream data source that ingest_ratings.py /
mock_api_server.py pull from. Run this once before running the ingestion
pipeline.

Source: Amazon product review dataset (McAuley et al.), "Musical Instruments"
5-core subset - a genuine e-commerce catalog + review dataset, standing in
for RecoMart's own clickstream/purchase and product-catalog data.
"""
import ast
import json
from pathlib import Path

import pandas as pd

RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "source" / "amazonRaw"
OUT_DIR = Path(__file__).resolve().parents[2] / "data" / "source"

REVIEWS_FILE = RAW_DIR / "reviews_MI_5.json"
META_FILE = RAW_DIR / "meta_MI.json"


def load_reviews() -> pd.DataFrame:
    rows = []
    with open(REVIEWS_FILE) as f:
        for line in f:
            d = json.loads(line)
            rows.append({
                "reviewer_id": d["reviewerID"],
                "asin": d["asin"],
                "rating": int(d["overall"]),
                "timestamp": int(d["unixReviewTime"]),
            })
    return pd.DataFrame(rows)


def load_meta(relevant_asins: set) -> dict:
    """Meta file uses Python-repr dicts (single quotes), not strict JSON."""
    meta_by_asin = {}
    with open(META_FILE) as f:
        for line in f:
            d = ast.literal_eval(line)
            asin = d.get("asin")
            if asin not in relevant_asins:
                continue
            categories = d.get("categories", [[]])[0] if d.get("categories") else []
            meta_by_asin[asin] = {
                "title": d.get("title", "Unknown Product").strip(),
                "category": categories[1] if len(categories) > 1 else (categories[0] if categories else "unknown"),
                "genres": categories,  # full category path, kept under the existing "genres" field name
            }
    return meta_by_asin


def main():
    reviews = load_reviews()

    # Factorize string IDs into the small integer IDs the rest of the pipeline expects
    user_ids, user_uniques = pd.factorize(reviews["reviewer_id"])
    item_ids, item_uniques = pd.factorize(reviews["asin"])
    reviews["user_id"] = user_ids + 1
    reviews["item_id"] = item_ids + 1

    ratings_out = reviews[["user_id", "item_id", "rating", "timestamp"]]
    ratings_path = OUT_DIR / "_src_u.data"
    ratings_out.to_csv(ratings_path, sep="\t", header=False, index=False)
    print(f"Wrote {len(ratings_out)} ratings -> {ratings_path}")

    asin_to_item_id = {asin: idx + 1 for idx, asin in enumerate(item_uniques)}
    meta_by_asin = load_meta(set(asin_to_item_id))

    products_path = OUT_DIR / "_src_products.jsonl"
    n_products = 0
    with open(products_path, "w") as f:
        for asin, item_id in asin_to_item_id.items():
            meta = meta_by_asin.get(asin, {
                "title": f"Product {asin}", "category": "unknown", "genres": [],
            })
            record = {
                "product_id": item_id,
                "title": meta["title"],
                "release_date": "unknown",  # not available in this e-commerce catalog
                "category": meta["category"],
                "genres": meta["genres"],
            }
            f.write(json.dumps(record) + "\n")
            n_products += 1
    print(f"Wrote {n_products} products -> {products_path}")


if __name__ == "__main__":
    main()
