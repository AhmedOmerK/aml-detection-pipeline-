# AML Detection Pipeline — Project Context for Claude Code

## Project Overview
A production-grade Financial Fraud & Anti-Money Laundering (AML) Detection Pipeline.

The pipeline ingests real credit card transaction data, stores it in a normalized PostgreSQL database, runs SQL-based fraud detection logic via dbt, and orchestrates the full ETL workflow with Apache Airflow.

---

## Tech Stack
| Layer | Tool | Notes |
|---|---|---|
| Data Source | Kaggle Credit Card Fraud Detection Dataset | Loaded via pandas chunking for memory efficiency |
| Database | PostgreSQL 16 | Running in Docker container |
| Containerization | Docker + Docker Compose | Postgres and Airflow both containerized |
| Transformations | dbt (data build tool) | SQL models for window functions, risk metrics |
| Orchestration | Apache Airflow | Schedules and monitors the full ETL pipeline |
| Ingestion | Python + pandas | Chunked CSV loading into PostgreSQL |
| EDA & Visualization | Jupyter Notebook | Fraud pattern analysis, charts from fraud_alerts table |

---

## Folder Structure
```
aml-pipeline/
├── CLAUDE.md                  # This file
├── docker-compose.yml         # Postgres + Airflow containers
├── init.sql                   # DDL — runs automatically on first Postgres start
├── ingestion/
│   └── load_transactions.py   # Pandas chunking script to load Kaggle CSV
├── dbt/
│   ├── dbt_project.yml
│   ├── profiles.yml
│   └── models/
│       ├── staging/           # Raw table refs
│       └── marts/             # Transformed fraud metrics, velocity models
├── airflow/
│   └── dags/
│       └── aml_pipeline.py    # Main DAG orchestrating ingestion → dbt → alerts
└── notebooks/
    └── eda.ipynb              # Exploratory data analysis on fraud_alerts
```

---

## Database Schema (4 Tables)
All tables live in the `aml_db` database, `public` schema.

### `users`
Represents cardholders. Primary source of identity for transaction ownership.
- `user_id` (PK)
- `name`, `email`, `created_at`

### `merchants`
Represents businesses where transactions occur.
- `merchant_id` (PK)
- `name`, `category`, `location`

### `transactions`
Core fact table. Every row is one credit card transaction.
- `transaction_id` (PK)
- `user_id` (FK → users)
- `merchant_id` (FK → merchants)
- `amount`, `timestamp`, `is_fraud` (raw label from Kaggle dataset)
- Indexed on `user_id`, `timestamp`, `is_fraud`

### `fraud_alerts`
Pipeline output table. Written to after detection logic runs.
- `alert_id` (PK)
- `transaction_id` (FK → transactions)
- `rule_triggered` (e.g. "velocity_5_in_10min", "amount_3x_avg")
- `risk_score` (float)
- `status` (enum: pending_review / confirmed_fraud / false_positive)
- `created_at`

---

## Build Order
We are building this step by step in this order:

- [ ] **Step 1:** `docker-compose.yml` + `init.sql` DDL (4 tables)
- [ ] **Step 2:** Python ingestion script — pandas chunking to load Kaggle CSV into PostgreSQL
- [ ] **Step 3:** dbt models — staging + marts with window functions for velocity/risk scoring
- [ ] **Step 4:** Airflow DAG — orchestrate ingestion → dbt → fraud_alerts end to end
- [ ] **Step 5:** Jupyter EDA notebook — visualize fraud patterns from fraud_alerts table

---

## Key Design Decisions
- **dbt over raw SQL scripts** — transformations are version-controlled, modular, and testable
- **fraud_alerts table** — pipeline produces output, not just ingestion; closes the loop from ETL to detection
- **Airflow in Docker** — avoids local install pain, keeps environment reproducible
- **pandas chunking** — Kaggle dataset can be large; chunking prevents memory overflow
- **Jupyter for EDA only** — not the main editor; VS Code + Claude Code is primary environment

---

## Conventions
- SQL: uppercase keywords (`SELECT`, `FROM`, `WHERE`), snake_case table and column names
- Python: snake_case, type hints where practical, docstrings on functions
- dbt models: `stg_` prefix for staging, no prefix for marts
- Airflow DAG IDs: `aml_pipeline`
- Always use environment variables for DB credentials (never hardcode)

---

## Database Credentials (local dev only)
```
Host:     localhost
Port:     5432
Database: aml_db
User:     aml_user
Password: aml_password
```

---

## Current Status
Brainstorming complete. Ready to begin Step 1.