"""AML pipeline DAG: ingest → dbt run → dbt test → populate fraud_alerts."""

import os
import logging
from datetime import datetime, timedelta

import psycopg2
from psycopg2.extras import execute_values

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator

log = logging.getLogger(__name__)

DB_CONFIG = {
    "host":     os.getenv("AML_DB_HOST",     "localhost"),
    "port":     int(os.getenv("AML_DB_PORT", "5432")),
    "dbname":   os.getenv("AML_DB_NAME",     "aml_db"),
    "user":     os.getenv("AML_DB_USER",     "aml_user"),
    "password": os.getenv("AML_DB_PASSWORD", "aml_password"),
}

DBT_DIR  = "/opt/airflow/dbt"
DATA_DIR = "/opt/airflow/data/creditcard.csv"

DEFAULT_ARGS = {
    "owner":          "aml",
    "retries":        1,
    "retry_delay":    timedelta(minutes=5),
    "email_on_retry": False,
}


def populate_fraud_alerts() -> None:
    """Read new rows from fraud_signals mart and insert into fraud_alerts."""
    conn = psycopg2.connect(**DB_CONFIG)
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT fs.transaction_id, fs.rule_triggered, fs.risk_score
                FROM   fraud_signals fs
                LEFT JOIN fraud_alerts fa
                       ON fa.transaction_id  = fs.transaction_id
                      AND fa.rule_triggered  = fs.rule_triggered
                WHERE  fa.alert_id IS NULL
            """)
            new_signals = cur.fetchall()

        if not new_signals:
            log.info("No new fraud signals — fraud_alerts is up to date.")
            return

        with conn.cursor() as cur:
            execute_values(
                cur,
                """
                INSERT INTO fraud_alerts (transaction_id, rule_triggered, risk_score, status)
                VALUES %s
                """,
                [(row[0], row[1], row[2], "pending_review") for row in new_signals],
            )
        conn.commit()
        log.info("Inserted %d new fraud alerts.", len(new_signals))
    finally:
        conn.close()


with DAG(
    dag_id="aml_pipeline",
    default_args=DEFAULT_ARGS,
    description="AML detection: ingest transactions → dbt transforms → fraud_alerts",
    schedule_interval="@daily",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["aml", "fraud"],
) as dag:

    ingest = BashOperator(
        task_id="ingest_transactions",
        bash_command=f"python /opt/airflow/ingestion/load_transactions.py {DATA_DIR}",
    )

    dbt_run = BashOperator(
        task_id="dbt_run",
        bash_command=(
            f"dbt run "
            f"--project-dir {DBT_DIR} "
            f"--profiles-dir {DBT_DIR}"
        ),
    )

    dbt_test = BashOperator(
        task_id="dbt_test",
        bash_command=(
            f"dbt test "
            f"--project-dir {DBT_DIR} "
            f"--profiles-dir {DBT_DIR}"
        ),
    )

    populate_alerts = PythonOperator(
        task_id="populate_fraud_alerts",
        python_callable=populate_fraud_alerts,
    )

    ingest >> dbt_run >> dbt_test >> populate_alerts
