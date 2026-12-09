select
    o.order_id,
    o.customer_id,
    cast(o.order_purchase_timestamp as date) as purchase_date,
    o.order_status,
    o.order_purchase_timestamp,
    o.order_approved_at,
    o.order_delivered_carrier_date,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    t.items_count,
    t.distinct_products,
    t.distinct_sellers,
    t.items_total,
    t.freight_total,
    t.order_total,
    t.payments_count,
    t.max_installments,
    t.payment_total,
    t.main_payment_type,
    t.review_score,
    case
        when o.order_delivered_customer_date is not null
        then datediff(day, o.order_purchase_timestamp, o.order_delivered_customer_date)
    end as delivery_days,
    case
        when o.order_delivered_customer_date is not null
        then datediff(day, o.order_estimated_delivery_date, o.order_delivered_customer_date)
    end as delivery_delay_days,
    case
        when o.order_delivered_customer_date > o.order_estimated_delivery_date then 1
        when o.order_delivered_customer_date is not null then 0
    end as is_late
from {{ ref('stg_orders') }} o
left join {{ ref('int_order_totals') }} t on o.order_id = t.order_id
