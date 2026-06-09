SELECT
    user_id,
    name,
    email,
    created_at
FROM {{ source('aml', 'users') }}
