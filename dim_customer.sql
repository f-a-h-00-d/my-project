with geo as (
    select
        geolocation_zip_code_prefix,
        avg(geolocation_lat) as lat,
        avg(geolocation_lng) as lng
    from {{ ref('stg_geolocation') }}
    group by geolocation_zip_code_prefix
)

select
    c.customer_id,
    c.customer_unique_id,
    c.customer_zip_code_prefix,
    c.customer_city,
    c.customer_state,
    g.lat as customer_lat,
    g.lng as customer_lng
from {{ ref('stg_customers') }} c
left join geo g on c.customer_zip_code_prefix = g.geolocation_zip_code_prefix
