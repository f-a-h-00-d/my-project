# dbt Modeling Documentation & Data Lineage (`olist_pipeline`)

## 1. Project & Materialization Configuration (`dbt_project.yml`)
- **Project Name:** `jaffle_shop` | **Profile:** `churn_dbt_project`
- **Target Warehouse / Engine:** DuckDB (`churn.duckdb`) / SQL DWH
- **Layer Materializations:**
  - **`seeds` (`+schema: raw`):** Raw static/CSV source data loaded into the `raw` schema.
  - **`staging` (`+materialized: view`):** Lightweight views for column standardization, type casting, and initial cleaning without duplicating storage.
  - **`intermediate` (`view`):** Business logic aggregation layer (`int_order_totals`) joining normalized staging entities before final mart materialization.
  - **`marts` (`+materialized: table`):** Physical tables (`fct_orders`, `dim_customer`, `dim_seller`, `dim_product`) optimized for fast analytical queries, BI dashboards, and PySpark downstream processing.

---

## 2. End-to-End Data Lineage Graph

```mermaid
flowchart LR
    subgraph RAW["Raw Layer (Sources / Seeds)"]
        R_ORD["orders"]
        R_ITM["order_items"]
        R_PAY["order_payments"]
        R_REV["order_reviews"]
        R_CUST["customers"]
        R_SELL["sellers"]
        R_PROD["products"]
        R_CAT["product_category_name_translation"]
        R_LOC["locations"]
        R_SUP["supplies"]
    end

    subgraph STG["Staging Layer (Views)"]
        S_ORD["stg_orders"]
        S_ITM["stg_order_items"]
        S_PAY["stg_order_payments"]
        S_REV["stg_order_reviews"]
        S_CUST["stg_customers"]
        S_SELL["stg_sellers"]
        S_PROD["stg_products"]
        S_CAT["stg_category_translation"]
        S_LOC["stg_locations"]
        S_SUP["stg_supplies"]
    end

    subgraph INT["Intermediate Layer"]
        I_TOT["int_order_totals"]
    end

    subgraph MARTS["Marts Layer (Tables)"]
        F_ORD["fct_orders"]
        D_CUST["dim_customer"]
        D_SELL["dim_seller"]
        D_PROD["dim_product"]
    end

    subgraph DOWNSTREAM["Downstream Analytics (PySpark & SQL)"]
        SPK["PySpark: fct_orders Delivery Delay Summary"]
        SQL["SQL Queries: Delivery Delay, Cohort Retention, Seller Ranking"]
    end

    R_ORD --> S_ORD
    R_ITM --> S_ITM
    R_PAY --> S_PAY
    R_REV --> S_REV
    R_CUST --> S_CUST
    R_SELL --> S_SELL
    R_PROD --> S_PROD
    R_CAT --> S_CAT
    R_LOC --> S_LOC
    R_SUP --> S_SUP

    S_ORD --> I_TOT
    S_ITM --> I_TOT
    S_PAY --> I_TOT

    I_TOT --> F_ORD
    S_CUST --> D_CUST
    S_SELL --> D_SELL
    S_PROD --> D_PROD
    S_CAT --> D_PROD

    F_ORD --> SPK
    F_ORD --> SQL
    D_CUST --> SQL
    D_SELL --> SQL
3. Model-by-Model Lineage & Business Logic
A. Intermediate Layer
Model	Upstream Dependencies (ref)	Grain	Key Transformations & Metrics
int_order_totals	stg_orders, stg_order_items, stg_order_payments	1 row per order_id	Aggregates item counts, item price sum, freight total, payment counts, max installments, total paid, and calculates payment_vs_items_diff (payments_total - order_items_and_freight_total).
B. Marts Layer (Star Schema)
Model	Type	Upstream Dependencies (ref)	Grain	Key Columns & Business Logic
fct_orders	Fact Table	int_order_totals	1 row per order_id	Inherits order timestamps and financial totals; computes delivery_delay_days (datediff('day', estimated, delivered)) and boolean flag is_late_delivery.
dim_customer	Dimension Table	stg_customers	1 row per customer_id	Deduplicated customer attributes (customer_unique_id, customer_zip_code_prefix, customer_city) with standardized uppercase customer_state.
dim_seller	Dimension Table	stg_sellers	1 row per seller_id	Deduplicated seller location attributes with standardized uppercase seller_state.
dim_product	Dimension Table	stg_products, stg_category_translation	1 row per product_id	Left-joins English category names (coalesce(english_name, original_name, 'uncategorized')) alongside physical dimensions and weight.
4. Data Quality Tests (schema.yml)
Automated dbt test enforces primary-key integrity across all core intermediate and mart models before downstream consumption:
int_order_totals.order_id: unique, not_null
fct_orders.order_id: unique, not_null
dim_customer.customer_id: unique, not_null
dim_seller.seller_id: unique, not_null
dim_product.product_id: unique, not_null
5. Airflow Orchestration & Downstream Integration
Execution Order in olist_pipeline DAG:
ingestion: upload_csv_to_raw -> dbt_run_staging (builds staging views).
validation: pyspark_validation (blocks pipeline on ERROR before marts build).
dbt_modeling: dbt_run_marts (intermediate + marts) -> dbt_test -> dbt_docs_generate.
Downstream PySpark Consumption: Reads main.fct_orders from churn.duckdb to compute order volume, late order counts, average delay days, and total payments grouped by order_status.