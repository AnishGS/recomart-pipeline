"""
Demonstrates Feast feature retrieval for RecoMart:
  - online retrieval (low-latency, for inference at request time)
  - historical/point-in-time retrieval (for training set generation)
"""
from pathlib import Path

import pandas as pd
from feast import FeatureStore

REPO_PATH = Path(__file__).resolve().parent / "feature_repo"


def demo_online(store: FeatureStore):
    print("\n=== Online feature retrieval (inference-time) ===")
    features = store.get_online_features(
        features=[
            "user_features:rating_count",
            "user_features:avg_rating",
            "item_features:rating_count",
            "item_features:popularity_rank",
        ],
        entity_rows=[{"user_id": 1, "item_id": 50}, {"user_id": 2, "item_id": 100}],
        full_feature_names=True,
    ).to_df()
    print(features)


def demo_historical(store: FeatureStore):
    print("\n=== Historical (point-in-time) feature retrieval (training-time) ===")
    entity_df = pd.DataFrame({
        "user_id": [1, 2, 3],
        "item_id": [50, 100, 258],
        "event_timestamp": pd.Timestamp.now(tz="UTC") + pd.Timedelta(hours=1),
    })
    training_df = store.get_historical_features(
        entity_df=entity_df,
        features=[
            "user_features:rating_count",
            "user_features:avg_rating",
            "item_features:avg_rating",
            "item_features:popularity_rank",
        ],
        full_feature_names=True,
    ).to_df()
    print(training_df)


if __name__ == "__main__":
    store = FeatureStore(repo_path=str(REPO_PATH))
    demo_online(store)
    demo_historical(store)
