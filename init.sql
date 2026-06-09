-- DDL for AML Detection Pipeline
-- Runs automatically on first PostgreSQL container start

CREATE TABLE IF NOT EXISTS users (
    user_id    SERIAL PRIMARY KEY,
    name       VARCHAR(255)        NOT NULL,
    email      VARCHAR(255) UNIQUE NOT NULL,
    created_at TIMESTAMPTZ         NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS merchants (
    merchant_id SERIAL PRIMARY KEY,
    name        VARCHAR(255) NOT NULL,
    category    VARCHAR(100),
    location    VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS transactions (
    transaction_id SERIAL PRIMARY KEY,
    user_id        INTEGER        NOT NULL REFERENCES users(user_id),
    merchant_id    INTEGER        NOT NULL REFERENCES merchants(merchant_id),
    amount         NUMERIC(12, 2) NOT NULL,
    timestamp      TIMESTAMPTZ    NOT NULL,
    is_fraud       BOOLEAN        NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_transactions_user_id   ON transactions(user_id);
CREATE INDEX IF NOT EXISTS idx_transactions_timestamp ON transactions(timestamp);
CREATE INDEX IF NOT EXISTS idx_transactions_is_fraud  ON transactions(is_fraud);

CREATE TYPE alert_status AS ENUM ('pending_review', 'confirmed_fraud', 'false_positive');

CREATE TABLE IF NOT EXISTS fraud_alerts (
    alert_id       SERIAL PRIMARY KEY,
    transaction_id INTEGER      NOT NULL REFERENCES transactions(transaction_id),
    rule_triggered VARCHAR(100) NOT NULL,
    risk_score     FLOAT        NOT NULL,
    status         alert_status NOT NULL DEFAULT 'pending_review',
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
