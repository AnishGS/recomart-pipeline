"""
Quick data-viewer for the RecoMart project. Run this any time you want to
eyeball what's actually in the pipeline's data files, without writing your
own pandas snippet each time.

Usage:
  python data_reader.py                 -> shows everything (raw, processed, features, quality report)
  python data_reader.py raw             -> only latest raw ratings + products
  python data_reader.py processed       -> only cleaned/prepared datasets
  python data_reader.py features        -> only the SQLite feature warehouse
  python data_reader.py quality         -> only the data quality report summary
"""
import sqlite3
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
FEATURES_DB = PROJECT_ROOT / "data" / "features" / "recomart_features.db"
QUALITY_REPORT = PROJECT_ROOT / "data" / "reports" / "quality" / "data_quality_report.md"

pd.set_option("display.max_columns", None)
pd.set_option("display.width", 160)


def section(title: str):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def latest_partition_file(source: str, data_type: str) -> Path | None:
    base = RAW_DIR / source / data_type
    if not base.exists():
        return None
    partitions = sorted(base.glob("dt=*"))
    if not partitions:
        return None
    files = sorted(partitions[-1].glob("*.parquet"))
    return files[-1] if files else None


def show_raw():
    section("RAW: latest ratings partition")
    f = latest_partition_file("clickstream", "ratings")
    if f:
        df = pd.read_parquet(f)
        print(f"File: {f}")
        print(f"Shape: {df.shape}")
        print(df.head(10))
    else:
        print('No raw ratings found. Run dataCollectionIngestion/scripts/ingest_ratings.py first.')

    section("RAW: latest products partition")
    f = latest_partition_file("catalog_api", "products")
    if f:
        df = pd.read_parquet(f)
        print(f"File: {f}")
        print(f"Shape: {df.shape}")
        print(df.head(10))
    else:
        print('No raw products found. Run dataCollectionIngestion/scripts/ingest_products.py first.')


def show_processed():
    section("PROCESSED: ratings_prepared.parquet")
    f = PROCESSED_DIR / "ratings_prepared.parquet"
    if f.exists():
        df = pd.read_parquet(f)
        print(f"Shape: {df.shape}")
        print(df.head(10))
    else:
        print('Not found. Run dataPreparation/prepare_and_eda.py first.')

    section("PROCESSED: products_prepared.parquet")
    f = PROCESSED_DIR / "products_prepared.parquet"
    if f.exists():
        df = pd.read_parquet(f)
        print(f"Shape: {df.shape}")
        print(df.head(10))
    else:
        print('Not found. Run dataPreparation/prepare_and_eda.py first.')


def show_features():
    section("FEATURES: user_features (from SQLite)")
    if not FEATURES_DB.exists():
        print('Not found. Run featureEngineeringTransformation/build_features.py first.')
        return
    conn = sqlite3.connect(FEATURES_DB)
    print(pd.read_sql("SELECT * FROM user_features LIMIT 10", conn))

    section("FEATURES: item_features (from SQLite)")
    print(pd.read_sql("SELECT * FROM item_features ORDER BY popularity_rank LIMIT 10", conn))

    section("FEATURES: item_cooccurrence (top pairs)")
    print(pd.read_sql(
        "SELECT * FROM item_cooccurrence ORDER BY cooccurrence_count DESC LIMIT 10", conn
    ))
    conn.close()


def show_quality():
    section("DATA QUALITY REPORT")
    if QUALITY_REPORT.exists():
        print(QUALITY_REPORT.read_text())
    else:
        print('Not found. Run dataProfilingValidation/validate.py first.')


SECTIONS = {
    "raw": show_raw,
    "processed": show_processed,
    "features": show_features,
    "quality": show_quality,
}


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    if arg == "all":
        for fn in SECTIONS.values():
            fn()
    elif arg in SECTIONS:
        SECTIONS[arg]()
    else:
        print(f"Unknown option '{arg}'. Choose from: all, {', '.join(SECTIONS)}")
        sys.exit(1)
