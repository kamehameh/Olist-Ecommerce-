"""Load Olist CSVs into a local SQLite database."""
from pathlib import Path
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DB = ROOT / "olist_ecommerce.db"

TABLES = {
    "olist_customers_dataset.csv": "customers",
    "olist_orders_dataset.csv": "orders",
    "olist_order_items_dataset.csv": "order_items",
    "olist_order_payments_dataset.csv": "order_payments",
    "olist_order_reviews_dataset.csv": "order_reviews",
    "olist_products_dataset.csv": "products",
    "olist_sellers_dataset.csv": "sellers",
    "olist_geolocation_dataset.csv": "geolocation",
    "product_category_name_translation.csv": "category_translation",
}

available = {p.name for p in RAW.glob("*.csv")}
if not available:
    raise FileNotFoundError(f"No CSV files found in {RAW}")

with sqlite3.connect(DB) as conn:
    for filename, table in TABLES.items():
        if filename not in available:
            print(f"SKIP (not found): {filename}")
            continue
        df = pd.read_csv(RAW / filename)
        df.to_sql(table, conn, if_exists="replace", index=False)
        print(f"Loaded {table:22s} {len(df):>9,} rows, {len(df.columns):>2} columns")

    # Verify loaded table names and row counts.
    tables = pd.read_sql_query(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name", conn
    )
    print("\nDATABASE TABLES")
    for table in tables["name"]:
        count = pd.read_sql_query(f'SELECT COUNT(*) AS n FROM "{table}"', conn)["n"][0]
        print(f"{table:22s} {count:>9,} rows")

print(f"\nDatabase created: {DB}")
