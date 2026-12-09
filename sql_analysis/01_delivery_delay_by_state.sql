SELECT
    c.customer_state,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(DATEDIFF(HOUR, o.order_purchase_timestamp,
                             o.order_delivered_customer_date) / 24.0), 1) AS avg_delivery_days,
    ROUND(AVG(DATEDIFF(HOUR, o.order_estimated_delivery_date,
                             o.order_delivered_customer_date) / 24.0), 1) AS avg_delay_days,
    ROUND(100.0 * SUM(CASE WHEN o.order_delivered_customer_date > o.order_estimated_delivery_date
                           THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_late_orders
FROM orders o
JOIN customers c
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
GROUP BY c.customer_state
ORDER BY avg_delay_days DESC;