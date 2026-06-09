-- Rule 1: velocity_5_in_10min
-- Risk score scales from 0.5 (5 txns) → 1.0 (10+ txns) in the window.
WITH velocity_flags AS (
    SELECT
        transaction_id,
        user_id,
        'velocity_5_in_10min'                                               AS rule_triggered,
        LEAST(1.0, ROUND(txn_count_10min::NUMERIC / 10, 2))::FLOAT         AS risk_score
    FROM {{ ref('transaction_velocity') }}
),

-- Rule 2: amount_3x_avg
-- Risk score scales from 0.3 (3x avg) → 1.0 (10x+ avg).
amount_flags AS (
    SELECT
        t.transaction_id,
        t.user_id,
        'amount_3x_avg'                                                                  AS rule_triggered,
        LEAST(1.0, ROUND((t.amount / NULLIF(u.avg_amount, 0))::NUMERIC / 10, 2))::FLOAT AS risk_score
    FROM {{ ref('stg_transactions') }} t
    JOIN {{ ref('user_avg_amount') }}  u USING (user_id)
    WHERE t.amount > 3 * u.avg_amount
      AND u.avg_amount > 0
),

-- Rule 3: high_risk_merchant
-- Transactions at online_retail / travel / entertainment exceeding 2x category avg.
-- Risk score scales from 0.5 (2x avg) → 1.0 (4x+ avg).
merchant_flags AS (
    SELECT
        transaction_id,
        user_id,
        'high_risk_merchant'                                                                       AS rule_triggered,
        LEAST(1.0, ROUND((amount / NULLIF(avg_cat_amount, 0))::NUMERIC / 4, 2))::FLOAT            AS risk_score
    FROM {{ ref('high_risk_merchant') }}
)

SELECT transaction_id, user_id, rule_triggered, risk_score FROM velocity_flags
UNION ALL
SELECT transaction_id, user_id, rule_triggered, risk_score FROM amount_flags
UNION ALL
SELECT transaction_id, user_id, rule_triggered, risk_score FROM merchant_flags
