WITH customer_months AS (
    SELECT DISTINCT
        c.customer_unique_id,
        DATEFROMPARTS(YEAR(o.order_purchase_timestamp),
                      MONTH(o.order_purchase_timestamp), 1) AS order_month
    FROM orders o
    JOIN customers c
        ON o.customer_id = c.customer_id
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
),
first_purchase AS (
    
    SELECT customer_unique_id,
           MIN(order_month) AS cohort_month
    FROM customer_months
    GROUP BY customer_unique_id
),
cohort_activity AS (
    
    SELECT
        f.cohort_month,
        DATEDIFF(MONTH, f.cohort_month, m.order_month) AS month_number,
        COUNT(DISTINCT m.customer_unique_id) AS active_customers
    FROM customer_months m
    JOIN first_purchase f
        ON m.customer_unique_id = f.customer_unique_id
    GROUP BY f.cohort_month,
             DATEDIFF(MONTH, f.cohort_month, m.order_month)
),
cohort_size AS (
   
    SELECT cohort_month, active_customers AS cohort_customers
    FROM cohort_activity
    WHERE month_number = 0
)
SELECT
    a.cohort_month,
    s.cohort_customers,
    a.month_number,
    a.active_customers,
    ROUND(100.0 * a.active_customers / s.cohort_customers, 2) AS retention_pct
FROM cohort_activity a
JOIN cohort_size s
    ON a.cohort_month = s.cohort_month
WHERE a.month_number <= 12
  AND a.cohort_month >= '2017-01-01'
ORDER BY a.cohort_month, a.month_number;
