# AML Detection Pipeline

[![Live Dashboard](https://img.shields.io/badge/Live%20Dashboard-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://mqkkwkqsoaetmpkebxbptq.streamlit.app)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-1.7-FF694B?logo=dbt&logoColor=white)
![Airflow](https://img.shields.io/badge/Airflow-2.9-017CEE?logo=apacheairflow&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

A production-grade **Anti-Money Laundering (AML) detection pipeline** that ingests 284,807 real credit card transactions, applies SQL-based fraud detection rules via dbt, orchestrates the full workflow with Apache Airflow, and surfaces results in a live interactive dashboard.

> **[→ Open Live Dashboard](https://mqkkwkqsoaetmpkebxbptq.streamlit.app)**

---

## Pipeline Results

| Metric | Value |
|---|---|
| Transactions ingested | 284,807 |
| Fraud alerts generated | 303,328 |
| Unique flagged transactions | 269,732 |
| Detection rules | 3 |
| dbt models | 7 |

---

## Architecture

```text
Kaggle CSV (284,807 transactions)
        ↓
Python ingestion (pandas chunking)
        ↓
PostgreSQL — 4 tables: users, merchants, transactions, fraud_alerts
        ↓
dbt — staging views + fraud detection marts
        ↓
Apache Airflow — orchestrates full pipeline daily
        ↓
Streamlit dashboard — live fraud monitoring + alert review
```

---

## Fraud Detection Rules

| Rule | Logic | Alerts |
|---|---|---|
| `velocity_5_in_10min` | User makes 5+ transactions in any 10-minute window | ~268,000 |
| `amount_3x_avg` | Transaction exceeds 3× the user's historical average | ~22,000 |
| `high_risk_merchant` | High-value purchase at online retail / travel / entertainment | ~13,000 |

Each rule produces a risk score between 0–1. All alerts land in `fraud_alerts` with status `pending_review`, ready for analyst triage.

---

## Live Dashboard Features

- **4 real-time metrics** — total alerts, flagged transactions, confirmed fraud, false positives
- **Sidebar filters** — slice all charts by date range, rule, merchant category, and min risk score
- **6 interactive charts** — alerts by rule, by merchant category, daily volume, risk score distribution, alert status breakdown
- **Alert Review Panel** — update alert status (`pending_review` → `confirmed_fraud` / `false_positive`) with database write-back
- **User & Case Lookup** — search by user or alert ID to drill into individual cases

---

## Tech Stack

| Layer | Tool |
|---|---|
| Database | PostgreSQL 16 (local Docker) / Neon (cloud) |
| Containerization | Docker + Docker Compose |
| Transformations | dbt 1.7 |
| Orchestration | Apache Airflow 2.9.3 |
| Ingestion | Python + pandas (chunked) |
| Dashboard | Streamlit + Plotly |
| EDA | Jupyter / JupyterLab |

---

## Database Schema

```text
users ──────────┐
                ├──► transactions ──► fraud_alerts
merchants ──────┘
```

- **users** — 1,000 synthetic cardholders
- **merchants** — 200 synthetic merchants across 8 categories
- **transactions** — 284,807 real transactions from the Kaggle Credit Card Fraud dataset
- **fraud_alerts** — pipeline output; one row per (transaction, rule) pair with risk score and review status

---

## dbt Model Lineage

```text
stg_transactions ──────────────────────────────┐
       ↓                                        ↓
transaction_velocity          user_avg_amount   high_risk_merchant
       ↓                           ↓                  ↓
       └───────────────── fraud_signals ───────────────┘
```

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

### 4. Run the dashboard locally

```bash
pip install -r dashboard/requirements.txt
AML_DB_PASSWORD=aml_password streamlit run dashboard/app.py
```

---

## Project Structure

```text
aml-pipeline/
├── docker-compose.yml             # Postgres + Airflow containers
├── init.sql                       # DDL — 4 tables on first Postgres start
├── ingestion/
│   └── load_transactions.py       # Chunked CSV ingestion into PostgreSQL
├── dbt/
│   ├── dbt_project.yml
│   ├── profiles.yml
│   └── models/
│       ├── staging/               # Thin views over raw tables
│       └── marts/                 # Velocity, amount, merchant detection models
├── airflow/
│   └── dags/
│       └── aml_pipeline.py        # Main orchestration DAG
├── dashboard/
│   └── app.py                     # Streamlit dashboard (live at link above)
└── notebooks/
    └── eda.ipynb                  # Fraud pattern visualizations
```

---

## Dataset

[Credit Card Fraud Detection](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud) — 284,807 transactions, 492 labelled fraud cases (0.17%). Features V1–V28 are PCA-transformed for anonymization.
