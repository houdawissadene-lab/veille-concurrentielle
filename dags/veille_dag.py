from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator

with DAG("veille_concurrentielle", start_date=datetime(2026, 12, 1),
         schedule="@daily", catchup=False,
         default_args={"retries": 2, "retry_delay": timedelta(minutes=5)}):
    BashOperator(task_id="pipeline",
                 bash_command="cd /opt/veille && python -m src.pipeline")