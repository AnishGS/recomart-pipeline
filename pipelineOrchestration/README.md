# Pipeline Orchestration (Airflow)

DAG: [`recomart_pipeline_dag.py`](dags/recomart_pipeline_dag.py) — `recomart_pipeline`, scheduled `@daily`.

## DAG structure

```
start_mock_product_api
        |
        +--> ingest_ratings   --+
        +--> ingest_products  --+--> validate_data --> prepare_and_eda --> build_features
                                                                                  |
                                                                                  v
                                                                        export_for_feast
                                                                                  |
                                                                                  v
                                                                            feast_apply
                                                                                  |
                                                                                  v
                                                                        feast_materialize
                                                                                  |
                                                                                  v
                                                                            train_model
```

Each node wraps one of the standalone scripts already used elsewhere in this
project (ingestion, validation, EDA/prep, feature engineering, feature store
sync, model training) via `BashOperator`, so the DAG is just the automation
layer over pipeline steps that also work independently.

Note: the two ingestion scripts (`ingest_ratings.py`, `ingest_products.py`)
also support their own standalone `--loop`/`--interval-seconds` periodic mode
(see [ingestion_utils.py](../dataCollectionIngestion/scripts/ingestion_utils.py)), so they
can self-schedule even without Airflow. This DAG instead schedules the
*entire* pipeline (ingestion through training) together via Airflow's
`@daily` schedule, which is the production-appropriate choice since it also
gives retries, dependency ordering, and centralized monitoring across every
stage — not just ingestion.

## Running it

```bash
export AIRFLOW_HOME="$(pwd)/pipelineOrchestration/airflow_home"
export AIRFLOW__CORE__DAGS_FOLDER="$(pwd)/pipelineOrchestration/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
source .venv/bin/activate

airflow db migrate                 # one-time setup
airflow dags test recomart_pipeline 2026-07-15   # run once and exit (used for this project's demo)

# OR for a persistent scheduler + UI:
airflow scheduler &
airflow webserver --port 8080 &
```

## Verified execution

A full `airflow dags test` run completed successfully end-to-end — all 10
tasks (`start_mock_product_api`, `ingest_ratings`, `ingest_products`,
`validate_data`, `prepare_and_eda`, `build_features`, `export_for_feast`,
`feast_apply`, `feast_materialize`, `train_model`) reported `Marking task as
SUCCESS`, and the DAG run itself was `Marking run ... successful`.

Full log: [logs/successful_dag_run.log](logs/successful_dag_run.log)

## Failure handling / monitoring

- `default_args` sets `retries=1` with a 2-minute `retry_delay` — transient
  failures (e.g. mock API not yet up) get one automatic retry
- Airflow's per-task logs capture stdout/stderr from each script, including
  the ingestion scripts' own retry/logging behavior (see
  [ingestion.log](../dataCollectionIngestion/logs/ingestion.log))
- A failed task blocks its downstream tasks (see the dependency graph above),
  preventing the pipeline from training on invalid/unvalidated data
