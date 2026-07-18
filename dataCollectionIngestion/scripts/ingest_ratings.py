"""
Ingest user-interaction data (ratings/clickstream) from a CSV source.

Simulates RecoMart's "web/mobile clickstream + transactional purchase history"
feed. In production this CSV would be dropped periodically (e.g. hourly) by an
upstream service; here we read a prepared source file (converted from the
Amazon review dataset, see build_source_files.py) as a stand-in.

Usage:
  python ingest_ratings.py [--source-file PATH]                       (single fetch, exits after)
  python ingest_ratings.py --loop --interval-seconds 3600              (keeps running, refetches hourly)
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

from ingestion_utils import add_scheduling_args, get_logger, partitioned_dir, retry, run_periodically, run_timestamp

logger = get_logger(__name__)

COLUMNS = ["user_id", "item_id", "rating", "timestamp"]
DEFAULT_SOURCE = Path(__file__).resolve().parents[2] / "data" / "source" / "_src_u.data"


@retry(max_attempts=3, delay_seconds=2)
def read_source(source_file: Path) -> pd.DataFrame:
    if not source_file.exists():
        raise FileNotFoundError(f"Ratings source file not found: {source_file}")
    df = pd.read_csv(source_file, sep="\t", names=COLUMNS, engine="python")
    if df.empty:
        raise ValueError("Ratings source file loaded but is empty")
    return df


def validate_schema(df: pd.DataFrame) -> None:
    missing = set(COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"Ratings ingestion schema mismatch, missing columns: {missing}")


def main(source_file: Path) -> int:
    logger.info("Starting ratings ingestion from %s", source_file)
    try:
        df = read_source(source_file)
        validate_schema(df)
    except Exception:
        logger.exception("Ratings ingestion FAILED")
        return 1

    out_dir = partitioned_dir(source="clickstream", data_type="ratings")
    out_file = out_dir / f"ratings_{run_timestamp()}.parquet"
    df.to_parquet(out_file, index=False)

    logger.info("Ratings ingestion SUCCESS: %d rows -> %s", len(df), out_file)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-file", type=Path, default=DEFAULT_SOURCE)
    add_scheduling_args(parser)
    args = parser.parse_args()
    sys.exit(run_periodically(lambda: main(args.source_file), args.loop, args.interval_seconds))
