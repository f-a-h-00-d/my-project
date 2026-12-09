# Olist E-commerce Data Model: Member 1, Data Ingestion (Python)

Loads the 9 CSV files of the [Olist Brazilian E-commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
into the `raw` schema of a **SQL Server** database. The staging layer (dbt) is built on top of these raw tables.

```
CSV files (data/) ──► python/load_raw.py ──► SQL Server: olist.raw.*  ──► dbt staging
```

## Project structure

```
olist_ingestion/
├── data/                       # put the 9 Olist CSV files here
├── python/
│   ├── load_raw.py             # loads the 9 CSVs into raw.* and validates row counts
│   └── check_raw.py            # data-quality profile of raw (NULLs, duplicate keys)
├── sql/
│   └── 00_setup_database.sql   # creates the olist database + raw / staging schemas
├── .env.example                # connection settings template
├── requirements.txt
└── README.md
```

## Raw tables

| CSV file | Raw table | Grain (key) |
|---|---|---|
| olist_customers_dataset.csv | `raw.customers` | customer_id |
| olist_geolocation_dataset.csv | `raw.geolocation` | none (many points per zip prefix) |
| olist_orders_dataset.csv | `raw.orders` | order_id |
| olist_order_items_dataset.csv | `raw.order_items` | order_id + order_item_id |
| olist_order_payments_dataset.csv | `raw.order_payments` | order_id + payment_sequential |
| olist_order_reviews_dataset.csv | `raw.order_reviews` | review_id + order_id |
| olist_products_dataset.csv | `raw.products` | product_id |
| olist_sellers_dataset.csv | `raw.sellers` | seller_id |
| product_category_name_translation.csv | `raw.product_category_name_translation` | product_category_name |

## Design decisions

- **Everything is loaded as text (NVARCHAR).** Raw is an exact copy of the source: zip codes keep their
  leading zeros, and a badly formatted date or number can't break the load. Casting and cleaning are done in staging.
- **Empty cells become NULL.** Nothing else is changed.
- **Audit columns:** each table gets `_source_file` and `_loaded_at` (UTC load time).
- **Idempotent:** each run drops and reloads the raw tables, so it's safe to re-run.
- **Validation:** after each table loads, the row count in SQL Server is compared with the CSV row count.
  The script exits with code 1 if a file is missing, a header is wrong, or the counts don't match.
- **Header check:** every file's columns are checked against the expected Olist columns before loading.
- **Encoding:** files are read as UTF-8 with BOM handling (the translation file starts with a BOM), so
  Portuguese characters (ã, ç, é…) load correctly into NVARCHAR columns.

## How to run

1. **Install prerequisites**
   - SQL Server (Express/Developer edition is free) + SSMS or Azure Data Studio
   - [ODBC Driver 18 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server)
   - Python 3.10+

2. **Create the database and schemas**: run `sql/00_setup_database.sql` in SSMS.

3. **Download the data** from Kaggle and put the 9 CSV files in `data/`.

4. **Install Python packages**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
   pip install -r requirements.txt
   ```

5. **Configure the connection**: copy `.env.example` to `.env` and set `SQL_SERVER`
   (e.g. `localhost\SQLEXPRESS`). Leave `SQL_USER` / `SQL_PASSWORD` empty to use Windows authentication.

6. **Load the data**
   ```bash
   python python/load_raw.py
   ```
   Load only some tables: `python python/load_raw.py --only orders order_items`

7. **(Optional) Profile the raw data**
   ```bash
   python python/check_raw.py
   ```

Expected result (approximate row counts of the public dataset):

| table | rows |
|---|---|
| raw.customers | 99,441 |
| raw.geolocation | 1,000,163 |
| raw.orders | 99,441 |
| raw.order_items | 112,650 |
| raw.order_payments | 103,886 |
| raw.order_reviews | 99,224 |
| raw.products | 32,951 |
| raw.sellers | 3,095 |
| raw.product_category_name_translation | 71 |

## Known data issues for the staging layer

These are handed over to the staging step (not fixed in raw on purpose):

- `products`: column names are misspelled in the source (`product_name_lenght`, `product_description_lenght`),
  numeric columns are stored like `40.0`, and ~610 products have no category.
- `geolocation`: ~1M rows with many duplicates and several points per zip prefix; some coordinates fall outside
  Brazil; city names are mixed with and without accents (`são paulo` / `sao paulo`).
- `order_reviews`: `review_id` is not unique on its own (the key is `review_id + order_id`); comments contain line breaks.
- `order_payments`: a few rows have `payment_type = 'not_defined'` and `payment_installments = 0`.
- `product_category_name_translation`: 2 categories used in `products` are missing
  (`pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos`).
- `orders`: delivery timestamps are NULL for orders that weren't delivered (canceled, shipped, etc.).
- All timestamps are text in `YYYY-MM-DD HH:MM:SS` format and need casting to `datetime2`.

## Troubleshooting

- **`Data source name not found`**: ODBC Driver 18 isn't installed, or set `SQL_DRIVER=ODBC Driver 17 for SQL Server`.
- **`Login failed`**: with Windows auth leave `SQL_USER` empty; with SQL auth make sure mixed mode is enabled.
- **Can't connect to `localhost\SQLEXPRESS`**: check that the SQL Server (SQLEXPRESS) and SQL Server Browser services are running.
