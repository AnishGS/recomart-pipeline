"""
Data preparation and exploratory analysis for RecoMart's ratings + product data.

Steps:
  1. Load latest raw partitions (ratings, products)
  2. Clean: drop duplicate interactions, fill missing product metadata
  3. Encode categorical attributes (product category), normalize numeric fields
  4. EDA: interaction distribution, item popularity, sparsity
  5. Save prepared dataset to dataPreparation/processed/ and plots to dataPreparation/eda/
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.preprocessing import LabelEncoder, MinMaxScaler

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EDA_DIR = PROJECT_ROOT / "data" / "reports" / "eda"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
EDA_DIR.mkdir(parents=True, exist_ok=True)


def latest_file(source: str, data_type: str) -> Path:
    base = RAW_DIR / source / data_type
    latest_partition = sorted(base.glob("dt=*"))[-1]
    return sorted(latest_partition.glob("*.parquet"))[-1]


def load_raw() -> tuple[pd.DataFrame, pd.DataFrame]:
    ratings = pd.read_parquet(latest_file("clickstream", "ratings"))
    products = pd.read_parquet(latest_file("catalog_api", "products"))
    return ratings, products


def clean(ratings: pd.DataFrame, products: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    ratings = ratings.drop_duplicates(subset=["user_id", "item_id"]).copy()
    ratings = ratings.dropna(subset=["user_id", "item_id", "rating"])

    products = products.copy()
    products["release_date"] = products["release_date"].fillna("unknown")
    products["category"] = products["category"].fillna("unknown")
    products = products.drop_duplicates(subset=["product_id"])
    return ratings, products


def encode_and_normalize(ratings: pd.DataFrame, products: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    category_encoder = LabelEncoder()
    products["category_encoded"] = category_encoder.fit_transform(products["category"])

    scaler = MinMaxScaler()
    ratings["rating_normalized"] = scaler.fit_transform(ratings[["rating"]])
    ratings["timestamp_normalized"] = scaler.fit_transform(ratings[["timestamp"]])
    return ratings, products


def run_eda(ratings: pd.DataFrame, products: pd.DataFrame) -> dict:
    stats = {}

    # Interaction distribution (ratings histogram)
    plt.figure(figsize=(6, 4))
    ratings["rating"].value_counts().sort_index().plot(kind="bar")
    plt.title("Rating Value Distribution")
    plt.xlabel("Rating")
    plt.ylabel("Count")
    plt.tight_layout()
    plt.savefig(EDA_DIR / "rating_distribution.png")
    plt.close()

    # Item popularity (top-20 most-rated items)
    item_counts = ratings["item_id"].value_counts()
    plt.figure(figsize=(8, 4))
    item_counts.head(20).plot(kind="bar")
    plt.title("Top 20 Most-Rated Items")
    plt.xlabel("Item ID")
    plt.ylabel("Number of Ratings")
    plt.tight_layout()
    plt.savefig(EDA_DIR / "item_popularity_top20.png")
    plt.close()

    # User activity distribution
    user_counts = ratings["user_id"].value_counts()
    plt.figure(figsize=(6, 4))
    user_counts.plot(kind="hist", bins=30)
    plt.title("User Activity Distribution (ratings per user)")
    plt.xlabel("Number of ratings")
    plt.ylabel("Number of users")
    plt.tight_layout()
    plt.savefig(EDA_DIR / "user_activity_distribution.png")
    plt.close()

    # Sparsity heatmap (sampled user x item matrix)
    sample_users = ratings["user_id"].drop_duplicates().sample(n=50, random_state=42)
    sample_items = ratings["item_id"].drop_duplicates().sample(n=50, random_state=42)
    subset = ratings[ratings["user_id"].isin(sample_users) & ratings["item_id"].isin(sample_items)]
    pivot = subset.pivot_table(index="user_id", columns="item_id", values="rating", fill_value=0)
    plt.figure(figsize=(8, 6))
    plt.imshow(pivot, aspect="auto", cmap="viridis")
    plt.colorbar(label="Rating")
    plt.title("Sampled User-Item Interaction Sparsity (50x50)")
    plt.xlabel("Items (sample)")
    plt.ylabel("Users (sample)")
    plt.tight_layout()
    plt.savefig(EDA_DIR / "sparsity_heatmap_sample.png")
    plt.close()

    n_users = ratings["user_id"].nunique()
    n_items = ratings["item_id"].nunique()
    n_interactions = len(ratings)
    sparsity = 1 - (n_interactions / (n_users * n_items))

    stats["n_users"] = int(n_users)
    stats["n_items"] = int(n_items)
    stats["n_interactions"] = int(n_interactions)
    stats["sparsity_pct"] = round(sparsity * 100, 4)
    stats["avg_ratings_per_user"] = round(n_interactions / n_users, 2)
    stats["avg_ratings_per_item"] = round(n_interactions / n_items, 2)
    return stats


def main():
    ratings, products = load_raw()
    ratings, products = clean(ratings, products)
    ratings, products = encode_and_normalize(ratings, products)
    stats = run_eda(ratings, products)

    ratings.to_parquet(PROCESSED_DIR / "ratings_prepared.parquet", index=False)
    products.to_parquet(PROCESSED_DIR / "products_prepared.parquet", index=False)

    summary_path = EDA_DIR / "eda_summary.md"
    lines = ["# EDA Summary", ""]
    lines += [f"- {k}: {v}" for k, v in stats.items()]
    summary_path.write_text("\n".join(lines))

    print("Prepared dataset saved to", PROCESSED_DIR)
    print("EDA plots + summary saved to", EDA_DIR)
    print(stats)


if __name__ == "__main__":
    main()
