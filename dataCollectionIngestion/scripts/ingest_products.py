"""
Ingest product catalog metadata from RecoMart's external REST API.

Simulates the "external APIs (e.g. sentiment or popularity scores)" /
product-catalog source. Paginates through the mock API in mock_api_server.py,
with retries on transient failures.

Usage:
  1. In one terminal: python mock_api_server.py
  2. In another:      python ingest_products.py [--base-url http://localhost:5050]
                       python ingest_products.py --loop --interval-seconds 3600   (periodic refetch)
"""
import argparse
import sys

import pandas as pd
import requests

from ingestion_utils import add_scheduling_args, get_logger, partitioned_dir, retry, run_periodically, run_timestamp

logger = get_logger(__name__)

PAGE_SIZE = 50


@retry(max_attempts=4, delay_seconds=1.5)
def fetch_page(base_url: str, offset: int, limit: int) -> dict:
    resp = requests.get(
        f"{base_url}/api/products", params={"offset": offset, "limit": limit}, timeout=5
    )
    resp.raise_for_status()
    return resp.json()


def fetch_all_products(base_url: str) -> list[dict]:
    all_items: list[dict] = []
    offset = 0
    while True:
        page = fetch_page(base_url, offset, PAGE_SIZE)
        items = page.get("items", [])
        if not items:
            break
        all_items.extend(items)
        offset += PAGE_SIZE
        if offset >= page.get("total", 0):
            break
    return all_items


def main(base_url: str) -> int:
    logger.info("Starting product catalog ingestion from %s", base_url)
    try:
        items = fetch_all_products(base_url)
        if not items:
            raise ValueError("Product API returned zero items")
        df = pd.DataFrame(items)
    except Exception:
        logger.exception("Product ingestion FAILED")
        return 1

    out_dir = partitioned_dir(source="catalog_api", data_type="products")
    out_file = out_dir / f"products_{run_timestamp()}.parquet"
    df["genres"] = df["genres"].apply(lambda g: ",".join(g) if isinstance(g, list) else g)
    df.to_parquet(out_file, index=False)

    logger.info("Product ingestion SUCCESS: %d rows -> %s", len(df), out_file)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:5050")
    add_scheduling_args(parser)
    args = parser.parse_args()
    sys.exit(run_periodically(lambda: main(args.base_url), args.loop, args.interval_seconds))
