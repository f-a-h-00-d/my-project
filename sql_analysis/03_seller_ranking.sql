WITH order_review AS (
    SELECT order_id,
           AVG(CAST(review_score AS FLOAT)) AS review_score
    FROM reviews
    GROUP BY order_id
),
seller_orders AS (
    
    SELECT DISTINCT seller_id, order_id
    FROM order_items
)
SELECT
    RANK() OVER (ORDER BY AVG(r.review_score) DESC, COUNT(*) DESC) AS seller_rank,
    so.seller_id,
    s.seller_state,
    COUNT(*) AS reviewed_orders,
    ROUND(AVG(r.review_score), 2) AS avg_review_score
FROM seller_orders so
JOIN order_review r
    ON so.order_id = r.order_id
JOIN sellers s
    ON so.seller_id = s.seller_id
GROUP BY so.seller_id, s.seller_state
HAVING COUNT(*) >= 30
ORDER BY seller_rank;