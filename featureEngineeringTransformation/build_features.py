"""
Feature engineering: derives user/item features and item-item co-occurrence
similarity from the prepared ratings dataset, and stores them in a SQLite
warehouse (data/features/recomart_features.db) per schema.sql.
"""
import sqlite3
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
FEATURES_DIR = PROJECT_ROOT / "data" / "features"
FEATURES_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = FEATURES_DIR / "recomart_features.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

# Cap co-occurrence computation to the most-active users so it stays fast on 100k rows
MAX_USERS_FOR_COOCCURRENCE = 200


def build_user_features(ratings: pd.DataFrame, now: str) -> pd.DataFrame:
    grouped = ratings.groupby("user_id")["rating"]
    df = grouped.agg(rating_count="count", avg_rating="mean", rating_stddev="std").reset_index()
    ts = ratings.groupby("user_id")["timestamp"].agg(first_rating_ts="min", last_rating_ts="max").reset_index()
    df = df.merge(ts, on="user_id")
    df["rating_stddev"] = df["rating_stddev"].fillna(0.0)
    df["computed_at"] = now
    return df


def build_item_features(ratings: pd.DataFrame, now: str) -> pd.DataFrame:
    grouped = ratings.groupby("item_id")["rating"]
    df = grouped.agg(rating_count="count", avg_rating="mean", rating_stddev="std").reset_index()
    df["rating_stddev"] = df["rating_stddev"].fillna(0.0)
    df["popularity_rank"] = df["rating_count"].rank(ascending=False, method="first").astype(int)
    df["computed_at"] = now
    return df


def build_item_cooccurrence(ratings: pd.DataFrame, now: str) -> pd.DataFrame:
    top_users = ratings["user_id"].value_counts().head(MAX_USERS_FOR_COOCCURRENCE).index
    subset = ratings[ratings["user_id"].isin(top_users)]

    user_to_items = subset.groupby("user_id")["item_id"].apply(set)
    item_to_raters = subset.groupby("item_id")["user_id"].apply(set)

    counts: dict[tuple[int, int], int] = {}
    for items in user_to_items:
        for a, b in combinations(sorted(items), 2):
            counts[(a, b)] = counts.get((a, b), 0) + 1

    rows = []
    for (a, b), cooccur in counts.items():
        union_size = len(item_to_raters[a] | item_to_raters[b])
        jaccard = cooccur / union_size if union_size else 0.0
        rows.append({
            "item_id_a": a, "item_id_b": b,
            "cooccurrence_count": cooccur, "jaccard_similarity": round(jaccard, 4),
            "computed_at": now,
        })
    return pd.DataFrame(rows)


def main():
    ratings = pd.read_parquet(PROCESSED_DIR / "ratings_prepared.parquet")
    now = datetime.now(timezone.utc).isoformat()

    user_features = build_user_features(ratings, now)
    item_features = build_item_features(ratings, now)
    cooccurrence = build_item_cooccurrence(ratings, now)

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA_PATH.read_text())
    user_features.to_sql("user_features", conn, if_exists="replace", index=False)
    item_features.to_sql("item_features", conn, if_exists="replace", index=False)
    cooccurrence.to_sql("item_cooccurrence", conn, if_exists="replace", index=False)
    conn.commit()
    conn.close()

    print(f"Wrote {len(user_features)} user_features, {len(item_features)} item_features, "
          f"{len(cooccurrence)} item_cooccurrence rows to {DB_PATH}")


if __name__ == "__main__":
    main()
