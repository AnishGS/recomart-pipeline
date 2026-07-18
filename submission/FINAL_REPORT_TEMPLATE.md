# Data Management for Machine Learning — Assignment I

## End-to-End Data Management Pipeline for a Recommendation System

**Course:** AIMLCZG529 / DSECLZG529 (S2-25)
**Submission Date:** 22.07.2026

**Team Members:** _(fill in: name + BITS ID for each member)_
- ___________________________
- ___________________________
- ___________________________

---

## 1. Problem Statement

RecoMart, an e-commerce startup, needs a data-driven recommendation engine to
improve customer engagement and cross-selling. This project builds an
end-to-end pipeline that ingests user interaction and product data, validates
and prepares it, engineers features, serves them through a feature store,
trains a recommendation model, and orchestrates the whole flow automatically.

## 2. Objectives

- Ingest and store multi-source behavioral and catalog data reliably
- Guarantee data quality through automated validation
- Engineer and serve versioned features for both training and inference
- Train and evaluate a collaborative-filtering recommendation model
- Automate the pipeline end-to-end with monitoring and logging

## 3. Data Sources

| Source | Type | Description |
|---|---|---|
| Clickstream/ratings (Amazon Musical Instruments reviews, standing in for RecoMart interaction logs) | CSV | 10,261 user-product ratings (1-5 stars), 1,429 users, 900 products |
| Product catalog API (Amazon product metadata served via a mock REST API) | REST/JSON | Product metadata: title, category, category path, price |

This is a genuine e-commerce dataset (real Amazon reviews and product
catalog, McAuley et al.), not a proxy from another domain. See
[dataCollectionIngestion/DATASET.md](../dataCollectionIngestion/DATASET.md) for full details on the source and how
it's converted into RecoMart's expected data formats.

### Entity attributes

| Entity | Attributes |
|---|---|
| User | `user_id` |
| Product | `product_id`, `title`, `category`, `category path (genres)`, `release_date` (unavailable in this catalog, marked "unknown") |
| Rating/Transaction | `user_id`, `item_id`, `rating` (1-5), `timestamp` |

### Expected pipeline outputs

- **Clean datasets for EDA**: `data/processed/ratings_prepared.parquet`, `products_prepared.parquet`
- **Engineered features**: collaborative-filtering signals (user activity frequency, avg rating per user/item, item-item co-occurrence similarity) stored in the SQLite feature warehouse and served via Feast; category is available as a content-based signal on the product side
- **Deployable model + inference interface**: trained SVD model (`data/models/svd_model.pkl`) served live via [inference_api.py](../modelTrainingEvaluation/inference_api.py) — `GET /recommend/<user_id>` returns top-N product recommendations with predicted ratings, titles, and categories
- **Evaluation metrics**: RMSE, MAE, Precision@K, Recall@K, NDCG@K (see Section 6.3)

## 4. Methodology / Pipeline

```
Ingestion (CSV + REST API) -> Raw Storage (partitioned data lake)
   -> Validation (schema, completeness, range checks)
   -> Preparation & EDA (cleaning, encoding, normalization)
   -> Feature Engineering (SQL/SQLite warehouse)
   -> Feature Store (Feast: online + historical retrieval)
   -> Model Training (SVD collaborative filtering, tracked in MLflow)
   -> Orchestration (Airflow DAG, @daily schedule)
```

Data versioning: raw and processed datasets are tracked with **DVC**
(`data/raw.dvc`, `data/processed.dvc`); pipeline code and schema
files are tracked with **Git**. See
[data/README.md](../data/README.md).

## 5. Implementation Details

| Component | Location | Tooling |
|---|---|---|
| Dataset prep | `dataCollectionIngestion/scripts/build_source_files.py` | Converts raw Amazon review/metadata JSON into RecoMart's source formats |
| Ingestion | `dataCollectionIngestion/scripts/` | Python, requests, Flask (mock API), retry + logging + `--loop`/`--interval-seconds` self-scheduling (see 5.1) |
| Raw storage | `data/raw/` | Partitioned Parquet, `source/type/dt=YYYY-MM-DD/` |
| Validation | `dataProfilingValidation/validate.py` | pandas-based schema/completeness/range checks |
| Preparation & EDA | `dataPreparation/prepare_and_eda.py` | pandas, scikit-learn, matplotlib |
| Feature engineering | `featureEngineeringTransformation/` | SQLite (`schema.sql`, `build_features.py`) |
| Feature store | `featureStore/` | Feast (SQLite online store, Parquet offline source) |
| Model training | `modelTrainingEvaluation/train.py` | scikit-surprise (SVD), MLflow tracking |
| Inference interface | `modelTrainingEvaluation/inference_api.py` | Flask REST API serving live top-N recommendations from the trained model |
| Orchestration | `pipelineOrchestration/dags/recomart_pipeline_dag.py` | Apache Airflow |

### 5.1 Automated and Periodic Data Fetching

Both ingestion scripts support a `--loop` mode so they can self-schedule
independently of any external orchestrator:

```bash
python dataCollectionIngestion/scripts/ingest_ratings.py --loop --interval-seconds 3600
python dataCollectionIngestion/scripts/ingest_products.py --loop --interval-seconds 3600
```

Implemented in [ingestion_utils.py](../dataCollectionIngestion/scripts/ingestion_utils.py) (`run_periodically`
+ `add_scheduling_args`): the script fetches once, logs the result, sleeps for
the configured interval, then fetches again — indefinitely, with no manual
re-triggering. Without `--loop` it runs once and exits (used for one-off/manual
runs and for the Airflow DAG, which instead provides pipeline-level scheduling
via its own `@daily` schedule — see [pipelineOrchestration/README.md](../pipelineOrchestration/README.md)).

Verified with a short 10-second interval: the script fetched the product
catalog three times in 30 seconds, fully unattended, each logged separately
in `dataCollectionIngestion/logs/ingestion.log`.

## 6. Results

### 6.1 Data Quality
See [data_quality_report.md](../data/reports/quality/data_quality_report.md) /
[data_quality_report.pdf](../data/reports/quality/data_quality_report.pdf) — both datasets passed
schema validation with zero missing values, zero duplicates, and all ratings
within the 1-5 range.

### 6.2 EDA
- 1,429 users, 900 products, 10,261 interactions, **99.2% sparsity**
  (realistic for real-world e-commerce, where most shoppers interact with
  only a small fraction of the catalog)
- See plots in [data/reports/eda/](../data/reports/eda/): rating distribution, item popularity
  (top 20), user activity distribution, sampled sparsity heatmap

### 6.3 Model Performance
See [model_performance_report.md](../data/reports/model/model_performance_report.md):

| Metric | Value |
|---|---|
| RMSE | 0.8502 |
| MAE | 0.6340 |
| Precision@10 | 0.8717 |
| Recall@10 | 0.9187 |
| NDCG@10 | 0.9057 |

Tracked in MLflow (`data/models/mlflow.db`) with run ID, parameters, and metrics.

### 6.4 Inference Interface (Deployment)

The trained model is served live, not just saved as a file. Example call:

```
GET /recommend/1?n=5
```

Response:
```json
{
  "user_id": 1,
  "recommendations": [
    {"product_id": 41, "predicted_rating": 5.0, "title": "Danelectro DA-1 9.6V AC Adaptor", "category": "Amplifiers & Effects"},
    {"product_id": 78, "predicted_rating": 5.0, "title": "Samson MB1 Mini Boom Stand", "category": "Microphones & Accessories"},
    {"product_id": 110, "predicted_rating": 5.0, "title": "Elixir Strings Acoustic Guitar Strings, 6-String, Custom Light NANOWEB Coating", "category": "Instrument Accessories"}
  ]
}
```

An unknown user correctly returns `404 {"error": "unknown user_id ..."}`.
See [inference_api.py](../modelTrainingEvaluation/inference_api.py).

### 6.5 Pipeline Execution
Full Airflow DAG run (10/10 tasks) completed successfully. See
[pipelineOrchestration/logs/successful_dag_run.log](../pipelineOrchestration/logs/successful_dag_run.log)
and [pipelineOrchestration/README.md](../pipelineOrchestration/README.md) for the DAG graph
and execution details.

_(Insert screenshots here: EDA plots, Airflow UI/log excerpt, MLflow run,
Feast retrieval demo output)_

## 7. Conclusion and Future Scope

This pipeline demonstrates a modular, reproducible path from raw multi-source
e-commerce data to a served, versioned, monitored recommendation model.
Future work: add a content-based model using product category/text features
to handle cold-start items, incorporate a sentiment or popularity external
API signal as the brief suggests, move from local SQLite/filesystem stores to
a cloud data warehouse (e.g. Snowflake/S3) and a managed Airflow/Feast
deployment for production scale.

## 8. Submission Links

- **Demo video (5-10 min walkthrough):** _(Google Drive link — fill in)_
- **Project .zip (code, datasets, models, docs):** _(Google Drive link — fill in)_

_(Ensure both links are set to "Anyone with the link" / accessible to any BITS ID)_
