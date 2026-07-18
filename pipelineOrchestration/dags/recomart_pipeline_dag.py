"""
RecoMart end-to-end pipeline DAG.

ingestion -> validation -> preparation/EDA -> feature engineering
          -> feature store (export + apply + materialize) -> model training

Each step is a script already used standalone elsewhere in this project;
the DAG just chains them with BashOperator so failures/logs are captured
by Airflow per-task, and re-running the DAG re-runs the whole pipeline
on a schedule.
"""
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator

PROJECT_ROOT = "/Users/anish/Desktop/DM4ML-Assignment-RecoMart"
PYTHON = f"{PROJECT_ROOT}/.venv/bin/python"
FEAST_BIN = f"{PROJECT_ROOT}/.venv/bin/feast"

INGESTION_DIR = f"{PROJECT_ROOT}/dataCollectionIngestion/scripts"
VALIDATION_DIR = f"{PROJECT_ROOT}/dataProfilingValidation"
PREPARATION_DIR = f"{PROJECT_ROOT}/dataPreparation"
FEATURE_ENG_DIR = f"{PROJECT_ROOT}/featureEngineeringTransformation"
FEATURE_STORE_DIR = f"{PROJECT_ROOT}/featureStore"
MODELS_DIR = f"{PROJECT_ROOT}/modelTrainingEvaluation"

default_args = {
    "owner": "recomart-data-platform",
    "retries": 1,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="recomart_pipeline",
    description="End-to-end RecoMart recommendation data pipeline",
    default_args=default_args,
    schedule="@daily",
    start_date=datetime(2026, 7, 1),
    catchup=False,
    tags=["recomart", "dm4ml"],
) as dag:

    start_mock_api = BashOperator(
        task_id="start_mock_product_api",
        bash_command=(
            f"pgrep -f mock_api_server.py || "
            f"(nohup {PYTHON} {INGESTION_DIR}/mock_api_server.py "
            f"> /tmp/recomart_mock_api.log 2>&1 &) ; sleep 3"
        ),
    )

    ingest_ratings = BashOperator(
        task_id="ingest_ratings",
        bash_command=f"{PYTHON} {INGESTION_DIR}/ingest_ratings.py",
    )

    ingest_products = BashOperator(
        task_id="ingest_products",
        bash_command=f"{PYTHON} {INGESTION_DIR}/ingest_products.py",
    )

    validate_data = BashOperator(
        task_id="validate_data",
        bash_command=f"{PYTHON} {VALIDATION_DIR}/validate.py",
    )

    prepare_and_eda = BashOperator(
        task_id="prepare_and_eda",
        bash_command=f"{PYTHON} {PREPARATION_DIR}/prepare_and_eda.py",
    )

    build_features = BashOperator(
        task_id="build_features",
        bash_command=f"{PYTHON} {FEATURE_ENG_DIR}/build_features.py",
    )

    export_for_feast = BashOperator(
        task_id="export_for_feast",
        bash_command=f"{PYTHON} {FEATURE_STORE_DIR}/export_for_feast.py",
    )

    feast_apply = BashOperator(
        task_id="feast_apply",
        bash_command=f"cd {FEATURE_STORE_DIR}/feature_repo && {FEAST_BIN} apply",
    )

    feast_materialize = BashOperator(
        task_id="feast_materialize",
        bash_command=(
            f"cd {FEATURE_STORE_DIR}/feature_repo && "
            f"{FEAST_BIN} materialize-incremental $(date -u +%Y-%m-%dT%H:%M:%S)"
        ),
    )

    train_model = BashOperator(
        task_id="train_model",
        bash_command=f"{PYTHON} {MODELS_DIR}/train.py",
    )

    start_mock_api >> [ingest_ratings, ingest_products] >> validate_data
    validate_data >> prepare_and_eda >> build_features >> export_for_feast
    export_for_feast >> feast_apply >> feast_materialize >> train_model
