SELECT
    user_id,
    AVG(amount)    AS avg_amount,
    STDDEV(amount) AS stddev_amount,
    COUNT(*)       AS total_transactions
FROM {{ ref('stg_transactions') }}
GROUP BY user_id
