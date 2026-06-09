-- Counts transactions per user in a rolling 10-minute window.
-- Rows where the count reaches 5+ are flagged as velocity violations.
WITH windowed AS (
    SELECT
        transaction_id,
        user_id,
        timestamp,
        amount,
        COUNT(*) OVER (
            PARTITION BY user_id
            ORDER BY timestamp
            RANGE BETWEEN INTERVAL '10 minutes' PRECEDING AND CURRENT ROW
        ) AS txn_count_10min
    FROM {{ ref('stg_transactions') }}
)

SELECT
    transaction_id,
    user_id,
    timestamp,
    amount,
    txn_count_10min
FROM windowed
WHERE txn_count_10min >= 5
