SELECT
    merchant_id,
    name,
    category,
    location
FROM {{ source('aml', 'merchants') }}
