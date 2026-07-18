# RecoMart Feature Store — Metadata

Implemented with [Feast](https://feast.dev) (`feature_repo/`), backed by a
SQLite online store and Parquet offline sources. Source-of-truth for raw
feature values is the SQLite feature warehouse built by
[build_features.py](../featureEngineeringTransformation/build_features.py),
exported to Parquet by [export_for_feast.py](export_for_feast.py).

## Entities

| Entity | Join key | Description |
|---|---|---|
| `user_id` | `user_id` | RecoMart platform user |
| `item_id` | `item_id` | Product in the catalog |

## Feature View: `user_features`

Source: `data/user_features.parquet` (from `user_features` SQL table)

| Feature | Type | Description | Transformation |
|---|---|---|---|
| `rating_count` | Int64 | User activity frequency | `COUNT(rating)` grouped by user |
| `avg_rating` | Float32 | User's average rating given | `MEAN(rating)` grouped by user |
| `rating_stddev` | Float32 | Spread of the user's ratings | `STDDEV(rating)` grouped by user |

## Feature View: `item_features`

Source: `data/item_features.parquet` (from `item_features` SQL table)

| Feature | Type | Description | Transformation |
|---|---|---|---|
| `rating_count` | Int64 | Item popularity (# ratings received) | `COUNT(rating)` grouped by item |
| `avg_rating` | Float32 | Item's average rating received | `MEAN(rating)` grouped by item |
| `rating_stddev` | Float32 | Spread of ratings received | `STDDEV(rating)` grouped by item |
| `popularity_rank` | Int64 | Rank by rating_count, 1 = most rated | `RANK() OVER (ORDER BY rating_count DESC)` |

## Versioned retrieval

- **Online (inference-time)**: `store.get_online_features(...)` reads the latest
  materialized values from the SQLite online store — used at serving time when
  scoring a (user, item) pair for recommendation.
- **Historical (training-time)**: `store.get_historical_features(entity_df, ...)`
  performs a point-in-time correct join against the offline Parquet sources —
  used to build leakage-free training sets, since it only returns feature
  values whose `event_timestamp` is at or before each entity row's timestamp.

See [retrieval_demo.py](retrieval_demo.py) for a runnable example of both paths.

## Refresh workflow

1. `featureEngineeringTransformation/build_features.py` recomputes features into SQLite
2. `featureStore/export_for_feast.py` exports updated Parquet snapshots (new `event_timestamp`)
3. `feast apply` (re-registers schema if changed)
4. `feast materialize-incremental <now>` (pushes new values into the online store)

This refresh sequence is what the Airflow DAG (`pipelineOrchestration/dags/`) automates.
