-- Business Question 1: Monthly order count and order-item value
SELECT
    substr(o.order_purchase_timestamp, 1, 7) AS purchase_month,
    COUNT(DISTINCT o.order_id) AS orders,
    ROUND(SUM(oi.price), 2) AS item_revenue,
    ROUND(SUM(oi.price + oi.freight_value), 2) AS item_plus_freight_value
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
GROUP BY purchase_month
ORDER BY purchase_month;

-- Business Question 2: Top product categories
SELECT
    COALESCE(t.product_category_name_english, p.product_category_name, 'Unknown') AS category,
    COUNT(DISTINCT oi.order_id) AS orders,
    ROUND(SUM(oi.price), 2) AS item_revenue,
    ROUND(SUM(oi.price + oi.freight_value), 2) AS item_plus_freight_value
FROM order_items oi
LEFT JOIN products p ON oi.product_id = p.product_id
LEFT JOIN category_translation t
    ON p.product_category_name = t.product_category_name
GROUP BY category
ORDER BY item_plus_freight_value DESC
LIMIT 15;

-- Business Question 3: Customer repeat purchase
-- customer_unique_id represents the same real-world customer across order-specific customer IDs.
WITH customer_orders AS (
    SELECT c.customer_unique_id, COUNT(DISTINCT o.order_id) AS order_count
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
    GROUP BY c.customer_unique_id
)
SELECT
    COUNT(*) AS unique_customers,
    SUM(CASE WHEN order_count > 1 THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(100.0 * SUM(CASE WHEN order_count > 1 THEN 1 ELSE 0 END) / COUNT(*), 2)
        AS repeat_customer_pct
FROM customer_orders;

-- Business Question 4: Late-delivery percentage by customer state
SELECT
    c.customer_state,
    COUNT(*) AS delivered_orders,
    SUM(CASE
        WHEN julianday(o.order_delivered_customer_date) >
             julianday(o.order_estimated_delivery_date)
        THEN 1 ELSE 0 END) AS late_orders,
    ROUND(100.0 * SUM(CASE
        WHEN julianday(o.order_delivered_customer_date) >
             julianday(o.order_estimated_delivery_date)
        THEN 1 ELSE 0 END) / COUNT(*), 2) AS late_delivery_pct
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
  AND o.order_estimated_delivery_date IS NOT NULL
GROUP BY c.customer_state
ORDER BY late_delivery_pct DESC;

-- Business Question 5: Average order value by customer state
WITH order_values AS (
    SELECT o.order_id, c.customer_state,
           SUM(oi.price + oi.freight_value) AS order_value
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN order_items oi ON o.order_id = oi.order_id
    GROUP BY o.order_id, c.customer_state
)
SELECT customer_state,
       COUNT(*) AS orders,
       ROUND(AVG(order_value), 2) AS average_order_value,
       ROUND(SUM(order_value), 2) AS total_order_item_value
FROM order_values
GROUP BY customer_state
ORDER BY total_order_item_value DESC;
