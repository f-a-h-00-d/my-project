with items as (
    select
        order_id,
        count(*) as items_count,
        count(distinct product_id) as distinct_products,
        count(distinct seller_id) as distinct_sellers,
        sum(price) as items_total,
        sum(freight_value) as freight_total
    from {{ ref('stg_order_items') }}
    group by order_id
),

payments as (
    select
        order_id,
        count(*) as payments_count,
        max(payment_installments) as max_installments,
        sum(payment_value) as payment_total
    from {{ ref('stg_order_payments') }}
    group by order_id
),

main_payment as (
    select order_id, payment_type
    from (
        select
            order_id,
            payment_type,
            row_number() over (partition by order_id order by payment_value desc, payment_sequential) as rn
        from {{ ref('stg_order_payments') }}
    ) p
    where rn = 1
),

reviews as (
    select
        order_id,
        avg(cast(review_score as decimal(5,2))) as review_score
    from {{ ref('stg_order_reviews') }}
    group by order_id
)

select
    o.order_id,
    coalesce(i.items_count, 0) as items_count,
    coalesce(i.distinct_products, 0) as distinct_products,
    coalesce(i.distinct_sellers, 0) as distinct_sellers,
    coalesce(i.items_total, 0) as items_total,
    coalesce(i.freight_total, 0) as freight_total,
    coalesce(i.items_total, 0) + coalesce(i.freight_total, 0) as order_total,
    coalesce(p.payments_count, 0) as payments_count,
    p.max_installments,
    coalesce(p.payment_total, 0) as payment_total,
    mp.payment_type as main_payment_type,
    r.review_score
from {{ ref('stg_orders') }} o
left join items i on o.order_id = i.order_id
left join payments p on o.order_id = p.order_id
left join main_payment mp on o.order_id = mp.order_id
left join reviews r on o.order_id = r.order_id
