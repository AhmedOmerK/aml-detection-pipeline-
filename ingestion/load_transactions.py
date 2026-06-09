#!/usr/bin/env python3
"""Load Kaggle Credit Card Fraud Detection CSV into PostgreSQL aml_db."""

import os
import logging
import argparse
import random
from pathlib import Path

import numpy as np
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger(__name__)

DB_CONFIG = {
    "host":     os.getenv("AML_DB_HOST",     "localhost"),
    "port":     int(os.getenv("AML_DB_PORT", "5432")),
    "dbname":   os.getenv("AML_DB_NAME",     "aml_db"),
    "user":     os.getenv("AML_DB_USER",     "aml_user"),
    "password": os.getenv("AML_DB_PASSWORD", "aml_password"),
}

CHUNK_SIZE      = 10_000
N_USERS         = 1_000
N_MERCHANTS     = 200
BASE_TIMESTAMP  = pd.Timestamp("2023-01-01 00:00:00", tz="UTC")

MERCHANT_CATEGORIES = [
    "grocery", "gas_station", "restaurant", "online_retail",
    "pharmacy", "travel", "entertainment", "utilities",
]
MERCHANT_LOCATIONS = [
    "New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX",
    "Phoenix, AZ", "Philadelphia, PA", "San Antonio, TX", "San Diego, CA",
    "Dallas, TX", "San Jose, CA",
]


def get_connection() -> psycopg2.extensions.connection:
    return psycopg2.connect(**DB_CONFIG)


def seed_users(conn: psycopg2.extensions.connection) -> list[int]:
    """Insert synthetic users if table is empty; return all user_ids."""
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM users")
        if cur.fetchone()[0] > 0:
            log.info("Users already seeded — skipping")
            cur.execute("SELECT user_id FROM users ORDER BY user_id")
            return [row[0] for row in cur.fetchall()]

        log.info("Seeding %d users...", N_USERS)
        rows = [(f"User {i}", f"user_{i}@example.com") for i in range(1, N_USERS + 1)]
        execute_values(
            cur,
            "INSERT INTO users (name, email) VALUES %s RETURNING user_id",
            rows,
        )
        user_ids = [row[0] for row in cur.fetchall()]
    conn.commit()
    log.info("Seeded %d users", len(user_ids))
    return user_ids


def seed_merchants(conn: psycopg2.extensions.connection) -> list[int]:
    """Insert synthetic merchants if table is empty; return all merchant_ids."""
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM merchants")
        if cur.fetchone()[0] > 0:
            log.info("Merchants already seeded — skipping")
            cur.execute("SELECT merchant_id FROM merchants ORDER BY merchant_id")
            return [row[0] for row in cur.fetchall()]

        log.info("Seeding %d merchants...", N_MERCHANTS)
        rng = random.Random(42)
        rows = [
            (
                f"Merchant {i}",
                rng.choice(MERCHANT_CATEGORIES),
                rng.choice(MERCHANT_LOCATIONS),
            )
            for i in range(1, N_MERCHANTS + 1)
        ]
        execute_values(
            cur,
            "INSERT INTO merchants (name, category, location) VALUES %s RETURNING merchant_id",
            rows,
        )
        merchant_ids = [row[0] for row in cur.fetchall()]
    conn.commit()
    log.info("Seeded %d merchants", len(merchant_ids))
    return merchant_ids


def load_transactions(
    conn: psycopg2.extensions.connection,
    csv_path: Path,
    user_ids: list[int],
    merchant_ids: list[int],
) -> None:
    """Load transactions from Kaggle CSV into PostgreSQL in chunks."""
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM transactions")
        if cur.fetchone()[0] > 0:
            log.warning("Transactions table is not empty. Pass --truncate to reload.")
            return

    rng = np.random.default_rng(42)
    total_rows = 0

    for chunk_num, chunk in enumerate(pd.read_csv(csv_path, chunksize=CHUNK_SIZE), start=1):
        n = len(chunk)
        timestamps = (BASE_TIMESTAMP + pd.to_timedelta(chunk["Time"], unit="s")).dt.to_pydatetime()
        sampled_users     = rng.choice(user_ids, size=n).tolist()
        sampled_merchants = rng.choice(merchant_ids, size=n).tolist()

        rows = list(zip(
            sampled_users,
            sampled_merchants,
            chunk["Amount"].round(2).tolist(),
            timestamps,
            chunk["Class"].astype(bool).tolist(),
        ))

        with conn.cursor() as cur:
            execute_values(
                cur,
                "INSERT INTO transactions (user_id, merchant_id, amount, timestamp, is_fraud) VALUES %s",
                rows,
            )
        conn.commit()
        total_rows += n
        log.info("Chunk %d — %d rows loaded (%d total)", chunk_num, n, total_rows)

    log.info("Ingestion complete. %d transactions loaded.", total_rows)


def truncate_tables(conn: psycopg2.extensions.connection) -> None:
    """Truncate all tables in dependency order for a clean reload."""
    with conn.cursor() as cur:
        cur.execute(
            "TRUNCATE TABLE fraud_alerts, transactions, merchants, users RESTART IDENTITY CASCADE"
        )
    conn.commit()
    log.info("All tables truncated.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Load Kaggle fraud CSV into aml_db")
    parser.add_argument("csv_path", type=Path, help="Path to creditcard.csv")
    parser.add_argument(
        "--truncate",
        action="store_true",
        help="Truncate all tables before loading (idempotent reload)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not args.csv_path.exists():
        raise FileNotFoundError(f"CSV not found: {args.csv_path}")

    conn = get_connection()
    try:
        if args.truncate:
            truncate_tables(conn)
        user_ids     = seed_users(conn)
        merchant_ids = seed_merchants(conn)
        load_transactions(conn, args.csv_path, user_ids, merchant_ids)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
