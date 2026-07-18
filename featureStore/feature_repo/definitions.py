"""
Feast feature definitions for RecoMart.

Two feature views:
  - user_features: activity frequency, avg rating, rating spread per user
  - item_features: popularity, avg rating, rating spread per item

Sources are the parquet exports produced by export_for_feast.py (which in turn
comes from the SQLite feature warehouse built by
featureEngineeringTransformation/build_features.py).
"""
from datetime import timedelta

from feast import Entity, FeatureView, Field, FileSource
from feast.types import Float32, Int64

user = Entity(name="user_id", join_keys=["user_id"])
item = Entity(name="item_id", join_keys=["item_id"])

user_features_source = FileSource(
    name="user_features_source",
    path="data/user_features.parquet",
    timestamp_field="event_timestamp",
)

item_features_source = FileSource(
    name="item_features_source",
    path="data/item_features.parquet",
    timestamp_field="event_timestamp",
)

user_features_view = FeatureView(
    name="user_features",
    entities=[user],
    ttl=timedelta(days=365),
    schema=[
        Field(name="rating_count", dtype=Int64),
        Field(name="avg_rating", dtype=Float32),
        Field(name="rating_stddev", dtype=Float32),
    ],
    online=True,
    source=user_features_source,
)

item_features_view = FeatureView(
    name="item_features",
    entities=[item],
    ttl=timedelta(days=365),
    schema=[
        Field(name="rating_count", dtype=Int64),
        Field(name="avg_rating", dtype=Float32),
        Field(name="rating_stddev", dtype=Float32),
        Field(name="popularity_rank", dtype=Int64),
    ],
    online=True,
    source=item_features_source,
)
