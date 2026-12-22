"""Create business-analysis tables and charts from the Olist SQLite database."""
from pathlib import Path
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "olist_ecommerce.db"
OUT = ROOT / "outputs" / "tables"
FIG = ROOT / "outputs" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)

if not DB.exists():
    raise FileNotFoundError("Database not found. Run src/02_build_database.py first.")

with sqlite3.connect(DB) as conn:
    # Order-level view: one row per order. Revenue is summed from item price + freight.
    order_summary = pd.read_sql_query("""
        SELECT
            o.order_id,
            o.customer_id,
            o.order_status,
            o.order_purchase_timestamp,
            o.order_delivered_customer_date,
            o.order_estimated_delivery_date,
            c.customer_state,
            SUM(oi.price) AS item_revenue,
            SUM(oi.freight_value) AS freight_revenue,
            SUM(oi.price + oi.freight_value) AS order_value,
            COUNT(oi.order_item_id) AS item_count
        FROM orders o
        LEFT JOIN customers c ON o.customer_id = c.customer_id
        LEFT JOIN order_items oi ON o.order_id = oi.order_id
        GROUP BY
            o.order_id, o.customer_id, o.order_status,
            o.order_purchase_timestamp, o.order_delivered_customer_date,
            o.order_estimated_delivery_date, c.customer_state
    """, conn)

    category_query = """
        SELECT
            COALESCE(t.product_category_name_english, p.product_category_name, 'Unknown') AS category,
            COUNT(DISTINCT oi.order_id) AS orders,
            SUM(oi.price) AS item_revenue,
            SUM(oi.freight_value) AS freight_value,
            SUM(oi.price + oi.freight_value) AS total_order_item_value,
            AVG(oi.price) AS avg_item_price
        FROM order_items oi
        LEFT JOIN products p ON oi.product_id = p.product_id
        LEFT JOIN category_translation t
            ON p.product_category_name = t.product_category_name
        GROUP BY category
        ORDER BY total_order_item_value DESC
    """
    try:
        category = pd.read_sql_query(category_query, conn)
    except Exception:
        # Fallback if category translation table was not loaded.
        category = pd.read_sql_query("""
            SELECT COALESCE(p.product_category_name, 'Unknown') AS category,
                   COUNT(DISTINCT oi.order_id) AS orders,
                   SUM(oi.price) AS item_revenue,
                   SUM(oi.freight_value) AS freight_value,
                   SUM(oi.price + oi.freight_value) AS total_order_item_value,
                   AVG(oi.price) AS avg_item_price
            FROM order_items oi
            LEFT JOIN products p ON oi.product_id = p.product_id
            GROUP BY category
            ORDER BY total_order_item_value DESC
        """, conn)

    state = pd.read_sql_query("""
        SELECT c.customer_state AS state,
               COUNT(DISTINCT o.order_id) AS orders,
               COUNT(DISTINCT c.customer_unique_id) AS customers,
               SUM(oi.price + oi.freight_value) AS total_order_item_value,
               AVG(oi.price + oi.freight_value) AS avg_item_plus_freight
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        LEFT JOIN order_items oi ON o.order_id = oi.order_id
        GROUP BY c.customer_state
        ORDER BY total_order_item_value DESC
    """, conn)

    monthly = pd.read_sql_query("""
        SELECT substr(o.order_purchase_timestamp, 1, 7) AS month,
               COUNT(DISTINCT o.order_id) AS orders,
               SUM(oi.price) AS item_revenue,
               SUM(oi.price + oi.freight_value) AS item_plus_freight
        FROM orders o
        LEFT JOIN order_items oi ON o.order_id = oi.order_id
        WHERE o.order_purchase_timestamp IS NOT NULL
        GROUP BY month
        ORDER BY month
    """, conn)

    customer_frequency = pd.read_sql_query("""
        SELECT c.customer_unique_id,
               COUNT(DISTINCT o.order_id) AS order_count
        FROM customers c
        JOIN orders o ON c.customer_id = o.customer_id
        GROUP BY c.customer_unique_id
    """, conn)

    delivery = pd.read_sql_query("""
        SELECT c.customer_state AS state,
               COUNT(*) AS delivered_orders,
               SUM(CASE
                   WHEN julianday(o.order_delivered_customer_date) >
                        julianday(o.order_estimated_delivery_date)
                   THEN 1 ELSE 0 END) AS late_orders,
               ROUND(100.0 * SUM(CASE
                   WHEN julianday(o.order_delivered_customer_date) >
                        julianday(o.order_estimated_delivery_date)
                   THEN 1 ELSE 0 END) / COUNT(*), 2) AS late_delivery_pct,
               ROUND(AVG(
                   julianday(o.order_delivered_customer_date) -
                   julianday(o.order_purchase_timestamp)
               ), 2) AS avg_delivery_days
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.order_status = 'delivered'
          AND o.order_delivered_customer_date IS NOT NULL
          AND o.order_estimated_delivery_date IS NOT NULL
        GROUP BY c.customer_state
        ORDER BY late_delivery_pct DESC
    """, conn)

# Save Power BI-ready outputs.
order_summary.to_csv(OUT / "order_summary.csv", index=False)
category.to_csv(OUT / "category_performance.csv", index=False)
state.to_csv(OUT / "state_performance.csv", index=False)
monthly.to_csv(OUT / "monthly_sales.csv", index=False)
delivery.to_csv(OUT / "delivery_by_state.csv", index=False)

repeat_customers = int((customer_frequency["order_count"] > 1).sum())
total_customers = int(len(customer_frequency))
customer_repeat_summary = pd.DataFrame([{
    "unique_customers": total_customers,
    "repeat_customers": repeat_customers,
    "repeat_customer_pct": round(100 * repeat_customers / total_customers, 2)
        if total_customers else 0,
    "avg_orders_per_customer": round(customer_frequency["order_count"].mean(), 3)
        if total_customers else 0
}])
customer_repeat_summary.to_csv(OUT / "customer_repeat_summary.csv", index=False)
customer_frequency.to_csv(OUT / "customer_order_frequency.csv", index=False)

# KPI calculations use delivered and non-cancelled orders with available item value.
valid_orders = order_summary[order_summary["order_value"].notna()].copy()
delivered = order_summary[order_summary["order_status"] == "delivered"]
kpis = {
    "orders_with_item_data": int(valid_orders["order_id"].nunique()),
    "delivered_orders": int(delivered["order_id"].nunique()),
    "total_item_plus_freight_value": round(float(valid_orders["order_value"].sum()), 2),
    "average_order_value": round(float(valid_orders["order_value"].mean()), 2),
    "repeat_customer_pct": float(customer_repeat_summary["repeat_customer_pct"].iloc[0]),
    "late_delivery_pct_over_delivered": round(
        float(delivery["late_orders"].sum() / delivery["delivered_orders"].sum() * 100), 2
    ) if delivery["delivered_orders"].sum() else 0
}
pd.DataFrame([kpis]).to_csv(OUT / "executive_kpis.csv", index=False)

# Charts.
sns.set_theme()
if not monthly.empty:
    plt.figure(figsize=(12, 5))
    plt.plot(monthly["month"], monthly["item_plus_freight"], marker="o")
    plt.xticks(rotation=60, ha="right")
    plt.title("Monthly Order Item Value (Price + Freight)")
    plt.xlabel("Purchase month")
    plt.ylabel("Value")
    plt.tight_layout()
    plt.savefig(FIG / "monthly_sales_trend.png", dpi=160)
    plt.close()

if not category.empty:
    top = category.head(12).sort_values("total_order_item_value")
    plt.figure(figsize=(10, 7))
    plt.barh(top["category"], top["total_order_item_value"])
    plt.title("Top 12 Product Categories by Order Item Value")
    plt.xlabel("Price + freight value")
    plt.tight_layout()
    plt.savefig(FIG / "top_categories.png", dpi=160)
    plt.close()

if not delivery.empty:
    top_late = delivery.sort_values("late_delivery_pct", ascending=False).head(12)
    plt.figure(figsize=(10, 6))
    plt.bar(top_late["state"], top_late["late_delivery_pct"])
    plt.title("States with Highest Late-Delivery Percentage")
    plt.xlabel("Customer state")
    plt.ylabel("Late deliveries (%)")
    plt.tight_layout()
    plt.savefig(FIG / "late_delivery_by_state.png", dpi=160)
    plt.close()

print("EXECUTIVE KPIs")
print(pd.DataFrame([kpis]).T.to_string(header=False))
print("\nTop categories")
print(category.head(10).to_string(index=False))
print("\nSaved CSV tables to", OUT)
print("Saved charts to", FIG)
