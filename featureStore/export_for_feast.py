"""Export SQLite features into Feast-friendly parquet files (with event_timestamp)."""
import sqlite3
from pathlib import Path

import pandas as pd

FEATURE_DIR = Path(__file__).resolve().parents[1] / "data" / "features"
DB_PATH = FEATURE_DIR / "recomart_features.db"
OUT_DIR = Path(__file__).resolve().parent / "feature_repo" / "data"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def main():
    conn = sqlite3.connect(DB_PATH)

    user_features = pd.read_sql("SELECT * FROM user_features", conn)
    user_features["event_timestamp"] = pd.to_datetime(user_features["computed_at"])
    user_features.to_parquet(OUT_DIR / "user_features.parquet", index=False)

    item_features = pd.read_sql("SELECT * FROM item_features", conn)
    item_features["event_timestamp"] = pd.to_datetime(item_features["computed_at"])
    item_features.to_parquet(OUT_DIR / "item_features.parquet", index=False)

    conn.close()
    print(f"Exported {len(user_features)} user rows, {len(item_features)} item rows to {OUT_DIR}")


if __name__ == "__main__":
    main()
