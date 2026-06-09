# AML Detection Pipeline

[![Live Dashboard](https://img.shields.io/badge/Live%20Dashboard-Streamlit-FF4B4B?logo=streamlit)](https://mqkkwkqsoaetmpkebxbptq.streamlit.app)

A production-grade Anti-Money Laundering (AML) detection pipeline built with PostgreSQL, dbt, Apache Airflow, and Python. Ingests real credit card transaction data, runs SQL-based fraud detection rules, and surfaces alerts for review.

---

## Architecture

```text
Kaggle CSV
    ↓
Python (pandas chunking)
    ↓
PostgreSQL 16 (aml_db)
    ↓
dbt (staging views → fraud detection marts)
    ↓
fraud_alerts table
    ↓
Jupyter EDA notebook
```

All services run in Docker.

---

## Tech Stack

| Layer | Tool |
|---|---|
| Database | PostgreSQL 16 |
| Containerization | Docker + Docker Compose |
| Transformations | dbt (data build tool) |
| Orchestration | Apache Airflow 2.9.3 |
| Ingestion | Python + pandas |
| EDA | Jupyter / JupyterLab |

---

## Fraud Detection Rules

| Rule | Logic | Risk Score |
|---|---|---|
| `velocity_5_in_10min` | User makes 5+ transactions within any 10-minute window | 0.5 – 1.0 |
| `amount_3x_avg` | Transaction amount exceeds 3× the user's historical average | 0.3 – 1.0 |

---

## Database Schema

```text
users ──────────┐
                ├──► transactions ──► fraud_alerts
merchants ──────┘
```

- **users** — synthetic cardholders (1,000)
- **merchants** — synthetic merchants across 8 categories (200)
- **transactions** — 284,807 real transactions from the Kaggle Credit Card Fraud dataset
- **fraud_alerts** — pipeline output; one row per (transaction, rule) pair

---

## Quick Start

### Prerequisites
- Docker Desktop
- Python 3.10+

### 1. Clone and add data

```bash
git clone https://github.com/AhmedOmerK/aml-detection-pipeline-.git
cd aml-detection-pipeline-
```

Download the [Kaggle Credit Card Fraud dataset](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud) and place `creditcard.csv` in `data/`.

### 2. Start containers

```bash
docker compose up -d
```

### 3. Trigger the pipeline

Open Airflow at **http://localhost:8081** (admin / admin), find the `aml_pipeline` DAG, and click **Trigger**.

The DAG runs: `ingest_transactions → dbt_run → dbt_test → populate_fraud_alerts`

### 4. Explore results

```bash
pip install jupyterlab pandas matplotlib seaborn psycopg2-binary
jupyter lab
```

---

## Project Structure

```text
aml-pipeline/
├── docker-compose.yml        # Postgres + Airflow containers
├── init.sql                  # DDL — 4 tables created on first Postgres start
├── ingestion/
│   └── load_transactions.py  # Chunked CSV ingestion into PostgreSQL
├── dbt/
│   ├── dbt_project.yml
│   ├── profiles.yml
│   └── models/
│       ├── staging/          # Thin views over raw tables
│       └── marts/            # Velocity + amount anomaly detection models
├── airflow/
│   └── dags/
│       └── aml_pipeline.py   # Main orchestration DAG
└── notebooks/
    └── eda.ipynb             # Fraud pattern visualizations
```

---

## Dataset

[Credit Card Fraud Detection](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud) — 284,807 transactions, 492 fraud cases (0.17%). Features are PCA-transformed for anonymization.
