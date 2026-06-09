-- Transactions at high-fraud-risk merchant categories (online_retail, travel,
-- entertainment) where the amount exceeds 2x the average for that category.
WITH category_avg AS (
    SELECT
        m.category,
        AVG(t.amount) AS avg_amount
    FROM   {{ ref('stg_transactions') }}    t
    JOIN   {{ source('aml', 'merchants') }} m ON m.merchant_id = t.merchant_id
    GROUP  BY m.category
)

SELECT
    t.transaction_id,
    t.user_id,
    t.amount,
    m.category,
    ca.avg_amount AS avg_cat_amount
FROM   {{ ref('stg_transactions') }}    t
JOIN   {{ source('aml', 'merchants') }} m  ON m.merchant_id  = t.merchant_id
JOIN   category_avg                    ca ON ca.category     = m.category
WHERE  m.category IN ('online_retail', 'travel', 'entertainment')
  AND  t.amount > 2 * ca.avg_amount
