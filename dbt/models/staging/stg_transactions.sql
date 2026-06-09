SELECT
    transaction_id,
    user_id,
    merchant_id,
    amount,
    timestamp,
    is_fraud
FROM {{ source('aml', 'transactions') }}
