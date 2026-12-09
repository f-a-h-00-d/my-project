"""
Olist Data Warehouse pipeline
Ingestion (Member 1) -> Validation (Member 2) -> dbt (Member 3)
Orchestrated by Member 4.

Every command below is a PLACEHOLDER (echo). Replace each one with the
real command once your teammates send it.
"""
from datetime import datetime, timedelta

# Imports work on both Airflow 3.x and 2.x
try:
    from airflow.sdk import DAG, TaskGroup
    from airflow.providers.standard.operators.bash import BashOperator
except ImportError:
    from airflow import DAG
    from airflow.utils.task_group import TaskGroup
    from airflow.operators.bash import BashOperator

# ---------------------------------------------------------------
# Settings you will change later (one place, easy to edit)
# ---------------------------------------------------------------
DBT_DIR = "/opt/airflow/dbt_project"        # TODO: Member 3 - dbt project path
UPLOAD_CMD = "echo 'TODO: python upload_to_raw.py'"       # TODO: Member 1
VALIDATION_CMD = "echo 'TODO: spark-submit validation.py'"  # TODO: Member 2

default_args = {
    "owner": "member4",
    "retries": 1,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="olist_pipeline",
    description="Olist DWH: ingestion -> validation -> dbt",
    default_args=default_args,
    start_date=datetime(2026, 1, 1),
    schedule=None,          # manual trigger for now
    catchup=False,
    tags=["olist", "dwh"],
) as dag:

    # -----------------------------------------------------------
    # Group 1: Ingestion & Staging (Member 1)
    # -----------------------------------------------------------
    with TaskGroup(group_id="ingestion") as ingestion:
        upload_raw = BashOperator(
            task_id="upload_csv_to_raw",
            bash_command=UPLOAD_CMD,
        )
        dbt_staging = BashOperator(
            task_id="dbt_run_staging",
            bash_command=f"echo 'TODO: cd {DBT_DIR} && dbt run --select staging'",
        )
        upload_raw >> dbt_staging

    # -----------------------------------------------------------
    # Group 2: Data Quality & Validation (Member 2)
    # -----------------------------------------------------------
    with TaskGroup(group_id="validation") as validation:
        run_validation = BashOperator(
            task_id="pyspark_validation",
            bash_command=VALIDATION_CMD,
        )

    # -----------------------------------------------------------
    # Group 3: dbt Modeling (Member 3)
    # -----------------------------------------------------------
    with TaskGroup(group_id="dbt_modeling") as dbt_modeling:
        dbt_run = BashOperator(
            task_id="dbt_run_marts",
            bash_command=f"echo 'TODO: cd {DBT_DIR} && dbt run --select intermediate marts'",
        )
        dbt_test = BashOperator(
            task_id="dbt_test",
            bash_command=f"echo 'TODO: cd {DBT_DIR} && dbt test'",
        )
        dbt_docs = BashOperator(
            task_id="dbt_docs_generate",
            bash_command=f"echo 'TODO: cd {DBT_DIR} && dbt docs generate'",
        )
        dbt_run >> dbt_test >> dbt_docs

    # -----------------------------------------------------------
    # Order of the whole pipeline
    # -----------------------------------------------------------
    ingestion >> validation >> dbt_modeling