"""Train an educational baseline model to flag late-delivery risk."""
from pathlib import Path
import sqlite3
import json
import joblib
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    classification_report, confusion_matrix, roc_auc_score,
    ConfusionMatrixDisplay
)

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "olist_ecommerce.db"
OUT = ROOT / "outputs" / "model"
FIG = ROOT / "outputs" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)

if not DB.exists():
    raise FileNotFoundError("Database not found. Run src/02_build_database.py first.")

with sqlite3.connect(DB) as conn:
    # Aggregate items and payments separately before joining. This avoids multiplying
    # payment_value when an order contains multiple items (a common join-grain issue).
    df = pd.read_sql_query("""
        WITH item_features AS (
            SELECT
                order_id,
                SUM(price) AS price,
                SUM(freight_value) AS freight_value,
                MIN(shipping_limit_date) AS shipping_limit_date,
                MIN(product_id) AS product_id,
                MIN(seller_id) AS seller_id
            FROM order_items
            GROUP BY order_id
        ),
        payment_features AS (
            SELECT
                order_id,
                SUM(payment_value) AS payment_value,
                MAX(payment_installments) AS payment_installments,
                MAX(payment_type) AS payment_type
            FROM order_payments
            GROUP BY order_id
        )
        SELECT
            o.order_id,
            o.order_status,
            o.order_purchase_timestamp,
            o.order_estimated_delivery_date,
            o.order_delivered_customer_date,
            c.customer_state,
            s.seller_state,
            p.product_category_name,
            i.price,
            i.freight_value,
            i.shipping_limit_date,
            pay.payment_type,
            pay.payment_installments,
            pay.payment_value
        FROM orders o
        JOIN item_features i ON o.order_id = i.order_id
        LEFT JOIN payment_features pay ON o.order_id = pay.order_id
        LEFT JOIN customers c ON o.customer_id = c.customer_id
        LEFT JOIN sellers s ON i.seller_id = s.seller_id
        LEFT JOIN products p ON i.product_id = p.product_id
        WHERE o.order_status = 'delivered'
          AND o.order_delivered_customer_date IS NOT NULL
          AND o.order_estimated_delivery_date IS NOT NULL
    """, conn)

# Multiple items and/or payment rows can create multiple rows per order.
# Aggregate to one row per order to prevent duplicate-order weighting.
df["purchase_dt"] = pd.to_datetime(df["order_purchase_timestamp"], errors="coerce")
df["estimated_dt"] = pd.to_datetime(df["order_estimated_delivery_date"], errors="coerce")
df["delivered_dt"] = pd.to_datetime(df["order_delivered_customer_date"], errors="coerce")
df["shipping_limit_dt"] = pd.to_datetime(df["shipping_limit_date"], errors="coerce")
df = df.dropna(subset=["purchase_dt", "estimated_dt", "delivered_dt"])

df["late"] = (df["delivered_dt"] > df["estimated_dt"]).astype(int)
df["purchase_month"] = df["purchase_dt"].dt.month.astype(str)
df["purchase_weekday"] = df["purchase_dt"].dt.dayofweek.astype(str)
df["purchase_hour"] = df["purchase_dt"].dt.hour
df["estimated_days_from_purchase"] = (
    df["estimated_dt"] - df["purchase_dt"]
).dt.total_seconds() / 86400
df["shipping_limit_days_from_purchase"] = (
    df["shipping_limit_dt"] - df["purchase_dt"]
).dt.total_seconds() / 86400

# Aggregate order-item and payment rows into one order-level modelling row.
numeric_agg = {
    "price": "sum",
    "freight_value": "sum",
    "payment_value": "sum",
    "payment_installments": "max",
    "estimated_days_from_purchase": "first",
    "shipping_limit_days_from_purchase": "min",
    "purchase_hour": "first",
}
categorical_agg = {
    "customer_state": "first",
    "seller_state": "first",
    "product_category_name": "first",
    "payment_type": "first",
    "purchase_month": "first",
    "purchase_weekday": "first",
    "late": "max",
}
agg = {**numeric_agg, **categorical_agg}
orders = df.groupby("order_id", as_index=False).agg(agg)
orders = orders.dropna(subset=["late"])

target = "late"
features = [
    "price", "freight_value", "payment_value", "payment_installments",
    "estimated_days_from_purchase", "shipping_limit_days_from_purchase",
    "purchase_hour", "customer_state", "seller_state",
    "product_category_name", "payment_type", "purchase_month", "purchase_weekday"
]
X = orders[features]
y = orders[target]

if y.nunique() < 2:
    raise ValueError("The target has only one class. Cannot train a classifier.")

numeric_features = X.select_dtypes(include=["number"]).columns.tolist()
categorical_features = [c for c in X.columns if c not in numeric_features]

numeric_pipe = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler())
])
categorical_pipe = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore"))
])
preprocess = ColumnTransformer([
    ("num", numeric_pipe, numeric_features),
    ("cat", categorical_pipe, categorical_features)
])

model = Pipeline([
    ("preprocess", preprocess),
    ("classifier", RandomForestClassifier(
        n_estimators=250,
        min_samples_leaf=3,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1
    ))
])

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)
model.fit(X_train, y_train)

pred = model.predict(X_test)
proba = model.predict_proba(X_test)[:, 1]

report = classification_report(y_test, pred, output_dict=True, zero_division=0)
metrics = {
    "test_orders": int(len(y_test)),
    "late_delivery_rate_test": round(float(y_test.mean()), 4),
    "roc_auc": round(float(roc_auc_score(y_test, proba)), 4),
    "classification_report": report,
    "confusion_matrix": confusion_matrix(y_test, pred).tolist()
}
with open(OUT / "model_metrics.json", "w") as f:
    json.dump(metrics, f, indent=2)

joblib.dump(model, OUT / "late_delivery_model.joblib")

disp = ConfusionMatrixDisplay.from_predictions(y_test, pred)
disp.ax_.set_title("Late-Delivery Model: Confusion Matrix")
plt.tight_layout()
plt.savefig(FIG / "late_delivery_confusion_matrix.png", dpi=160)
plt.close()

predictions = X_test.copy()
predictions["actual_late"] = y_test.values
predictions["predicted_late"] = pred
predictions["late_probability"] = proba
predictions.to_csv(OUT / "test_predictions.csv", index=False)

print("MODEL EVALUATION")
print(f"Test orders: {len(y_test):,}")
print(f"ROC-AUC: {metrics['roc_auc']}")
print(classification_report(y_test, pred, zero_division=0))
print("\nSaved model and evaluation to", OUT)
