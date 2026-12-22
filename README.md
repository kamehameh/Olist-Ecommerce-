# Olist E-Commerce Business Intelligence & Predictive Analytics

An end-to-end portfolio project using the Brazilian Olist public e-commerce dataset.
The project answers business questions with SQL and Python, produces Power BI-ready
tables, and trains a model to identify orders at risk of late delivery.

## Business brief

You are a junior data analyst at an e-commerce marketplace. Operations and commercial
leaders want to understand sales performance, customer behaviour, product performance,
and delivery reliability. They also want an early-warning model that estimates whether
an order will arrive after its estimated delivery date.

### Questions this project answers

**Commercial**
- How much revenue and how many orders are recorded over time?
- Which product categories and states contribute the most sales?
- What is the average order value?
- What share of customers place more than one order?

**Operations**
- What percentage of delivered orders arrive late?
- Which states, sellers, and product categories have higher late-delivery rates?
- How do freight costs and delivery lead times vary?

**Predictive**
- Can order information available around purchase time help flag orders likely to be late?
- Which features are most useful to the model?

## Dataset

Download the [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
from Kaggle. Extract the CSV files into `data/raw/`.

Expected files:
- `olist_customers_dataset.csv`
- `olist_orders_dataset.csv`
- `olist_order_items_dataset.csv`
- `olist_order_payments_dataset.csv`
- `olist_order_reviews_dataset.csv`
- `olist_products_dataset.csv`
- `olist_sellers_dataset.csv`
- `olist_geolocation_dataset.csv`
- `product_category_name_translation.csv`

Some analyses can run if optional files are absent, but the main workflow expects the
customers, orders, order items, products, and sellers files.

## Project structure

```text
olist_ecommerce_intelligence/
├── data/
│   ├── raw/                 # Put original Olist CSVs here
│   └── processed/           # Created by scripts
├── outputs/
│   ├── figures/             # Created charts
│   ├── tables/              # Created CSV summaries
│   └── model/               # Saved model and evaluation
├── reports/
│   └── business_report_template.md
├── sql/
│   ├── 01_schema_and_checks.sql
│   └── 02_business_questions.sql
├── src/
│   ├── 01_profile_data.py
│   ├── 02_build_database.py
│   ├── 03_business_analysis.py
│   └── 04_late_delivery_model.py
├── requirements.txt
└── README.md
```

## Run the project

Use Python 3.10+.

1. Install packages:

   ```bash
   pip install -r requirements.txt
   ```

2. Put the extracted Olist CSVs in `data/raw/`.

3. Run the scripts from the project root, in order:

   ```bash
   python src/01_profile_data.py
   python src/02_build_database.py
   python src/03_business_analysis.py
   python src/04_late_delivery_model.py
   ```

4. Open `outputs/tables/` and `outputs/figures/` to inspect the results.
5. Open `sql/02_business_questions.sql` in DB Browser for SQLite and run the queries
   against `olist_ecommerce.db`.

## Power BI

Power BI Desktop can import the CSV outputs in `outputs/tables/` using **Get Data >
Text/CSV**. Start with:
- `monthly_sales.csv`
- `category_performance.csv`
- `state_performance.csv`
- `delivery_by_state.csv`
- `customer_repeat_summary.csv`

Suggested report pages:
1. Executive Overview: revenue, orders, AOV, late-delivery rate, monthly sales.
2. Product & Geography: category revenue and state revenue.
3. Customer Behaviour: repeat-customer share and customer order frequency.
4. Delivery Operations: late-delivery rate by state/category and average delivery days.

Use `order_purchase_timestamp` for monthly trends. Revenue here is defined as
`price + freight_value` at order-item level, matching the project calculation. This is
a transparent analytical definition, not a claim about accounting-recognized revenue.

## Important analytical limitations

- The Olist dataset is historical and covers a limited period. It is not live market data.
- The dataset is observational. Patterns do not prove causation.
- The late-delivery model is an educational baseline, not a production system.
- The model only uses fields intended to be available near purchase time. Actual
  delivery timestamps are used to create the target and are excluded from predictors.
- Orders without both actual and estimated delivery timestamps are excluded from the
  late-delivery target.
- Customer repeat purchase is measured within the dataset's observation window, so
  a customer with one recorded order is not necessarily a permanently one-time buyer.

## What to add before publishing

- Replace generic observations with your actual results and business interpretation.
- Add screenshots of your Power BI report.
- Explain why you chose each metric and model evaluation measure.
- Add a short section on limitations and next steps.
