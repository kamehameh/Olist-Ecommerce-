-- Run these checks in DB Browser for SQLite after creating olist_ecommerce.db.

-- 1. List available tables
SELECT name
FROM sqlite_master
WHERE type = 'table'
ORDER BY name;

-- 2. Check order count and status distribution
SELECT order_status, COUNT(*) AS orders
FROM orders
GROUP BY order_status
ORDER BY orders DESC;

-- 3. Check uniqueness of primary identifiers
SELECT
    COUNT(*) AS rows,
    COUNT(DISTINCT order_id) AS unique_order_ids
FROM orders;

SELECT
    COUNT(*) AS rows,
    COUNT(DISTINCT customer_id) AS unique_customer_ids,
    COUNT(DISTINCT customer_unique_id) AS unique_people
FROM customers;

-- 4. Inspect nulls in important order dates
SELECT
    SUM(order_purchase_timestamp IS NULL) AS missing_purchase_date,
    SUM(order_delivered_customer_date IS NULL) AS missing_delivery_date,
    SUM(order_estimated_delivery_date IS NULL) AS missing_estimated_date
FROM orders;

-- 5. Check referential coverage: order items with no matching order
SELECT COUNT(*) AS unmatched_order_items
FROM order_items oi
LEFT JOIN orders o ON oi.order_id = o.order_id
WHERE o.order_id IS NULL;
