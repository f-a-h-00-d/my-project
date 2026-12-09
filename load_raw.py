"""
Olist E-commerce Data Model - Data Ingestion (Raw layer)

Loads the 9 Olist CSV files into the `raw` schema of a SQL Server database.

Design choices
--------------
* Raw = untouched copy of the source. Every column is loaded as NVARCHAR so
  nothing is lost or silently converted (e.g. zip codes keep leading zeros,
  bad dates don't crash the load). Type casting and cleaning happen in the
  staging layer.
* Each table gets two audit columns: _source_file and _loaded_at (UTC).
* Each run fully replaces the raw tables (idempotent: safe to re-run).
* After loading, row counts in SQL Server are compared with the CSV row counts.

Usage
-----
    python python/load_raw.py                      # load all 9 files
    python python/load_raw.py --only orders sellers
    python python/load_raw.py --data-dir D:/olist_csvs
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.types import DateTime, NVARCHAR

try:  # optional: read connection settings from a .env file
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
except ImportError:
    pass

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
RAW_SCHEMA = os.getenv("RAW_SCHEMA", "raw")
CHUNK_SIZE = 10_000

# csv file -> raw table name + expected header (used to validate the files)
SOURCES: dict[str, dict] = {
    "customers": {
        "file": "olist_customers_dataset.csv",
        "columns": ["customer_id", "customer_unique_id", "customer_zip_code_prefix",
                    "customer_city", "customer_state"],
    },
    "geolocation": {
        "file": "olist_geolocation_dataset.csv",
        "columns": ["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng",
                    "geolocation_city", "geolocation_state"],
    },
    "orders": {
        "file": "olist_orders_dataset.csv",
        "columns": ["order_id", "customer_id", "order_status", "order_purchase_timestamp",
                    "order_approved_at", "order_delivered_carrier_date",
                    "order_delivered_customer_date", "order_estimated_delivery_date"],
    },
    "order_items": {
        "file": "olist_order_items_dataset.csv",
        "columns": ["order_id", "order_item_id", "product_id", "seller_id",
                    "shipping_limit_date", "price", "freight_value"],
    },
    "order_payments": {
        "file": "olist_order_payments_dataset.csv",
        "columns": ["order_id", "payment_sequential", "payment_type",
                    "payment_installments", "payment_value"],
    },
    "order_reviews": {
        "file": "olist_order_reviews_dataset.csv",
        "columns": ["review_id", "order_id", "review_score", "review_comment_title",
                    "review_comment_message", "review_creation_date",
                    "review_answer_timestamp"],
    },
    "products": {
        "file": "olist_products_dataset.csv",
        "columns": ["product_id", "product_category_name", "product_name_lenght",
                    "product_description_lenght", "product_photos_qty", "product_weight_g",
                    "product_length_cm", "product_height_cm", "product_width_cm"],
    },
    "sellers": {
        "file": "olist_sellers_dataset.csv",
        "columns": ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
    },
    "product_category_name_translation": {
        "file": "product_category_name_translation.csv",
        "columns": ["product_category_name", "product_category_name_english"],
    },
}

# Free-text columns that can be longer than a normal id/name
LONG_TEXT_COLUMNS = {"review_comment_title": 500, "review_comment_message": 2000}
DEFAULT_TEXT_LENGTH = 255

log = logging.getLogger("olist_ingestion")


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def build_engine() -> Engine:
    """Create a SQLAlchemy engine for SQL Server from environment variables.

    SQL_SERVER    e.g. localhost  |  localhost\\SQLEXPRESS  |  myserver.database.windows.net
    SQL_DATABASE  default: olist
    SQL_USER / SQL_PASSWORD   leave empty to use Windows authentication
    SQL_DRIVER    default: ODBC Driver 18 for SQL Server
    """
    driver = os.getenv("SQL_DRIVER", "ODBC Driver 18 for SQL Server")
    server = os.getenv("SQL_SERVER", "localhost")
    database = os.getenv("SQL_DATABASE", "olist")
    user = os.getenv("SQL_USER", "").strip()
    password = os.getenv("SQL_PASSWORD", "")

    parts = [
        f"DRIVER={{{driver}}}",
        f"SERVER={server}",
        f"DATABASE={database}",
        "TrustServerCertificate=yes",
    ]
    if user:
        parts += [f"UID={user}", f"PWD={password}"]
    else:
        parts.append("Trusted_Connection=yes")

    odbc_str = urllib.parse.quote_plus(";".join(parts))
    return create_engine(
        f"mssql+pyodbc:///?odbc_connect={odbc_str}",
        fast_executemany=True,  # much faster bulk inserts with pyodbc
    )


def ensure_schema(engine: Engine, schema: str) -> None:
    with engine.begin() as conn:
        conn.execute(text(
            f"IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = '{schema}') "
            f"EXEC('CREATE SCHEMA [{schema}]')"
        ))


def read_csv(path: Path, expected_columns: list[str]) -> pd.DataFrame:
    """Read a CSV as text only. Empty cells become NULL, everything else is kept as-is."""
    df = pd.read_csv(
        path,
        dtype=str,                # keep raw values exactly as in the file
        keep_default_na=False,    # don't turn strings like "NA" into NULL...
        na_values=[""],           # ...only real empty cells
        encoding="utf-8-sig",     # translation file starts with a BOM
    )
    df.columns = [c.strip() for c in df.columns]

    missing = set(expected_columns) - set(df.columns)
    extra = set(df.columns) - set(expected_columns)
    if missing:
        raise ValueError(f"{path.name}: missing columns {sorted(missing)}")
    if extra:
        log.warning("%s: unexpected extra columns %s (loaded anyway)", path.name, sorted(extra))

    # real Python None for NULLs (pandas may keep NaN in string columns)
    df = df.astype(object).where(df.notna(), None)
    return df


def sql_types(df: pd.DataFrame) -> dict:
    types = {
        col: NVARCHAR(LONG_TEXT_COLUMNS.get(col, DEFAULT_TEXT_LENGTH))
        for col in df.columns
        if not col.startswith("_")
    }
    types["_source_file"] = NVARCHAR(255)
    types["_loaded_at"] = DateTime()
    return types


def load_table(engine: Engine, table: str, path: Path, expected_columns: list[str],
               loaded_at: datetime) -> tuple[int, int]:
    df = read_csv(path, expected_columns)
    df["_source_file"] = path.name
    df["_loaded_at"] = loaded_at

    df.to_sql(
        name=table,
        con=engine,
        schema=RAW_SCHEMA,
        if_exists="replace",
        index=False,
        chunksize=CHUNK_SIZE,
        dtype=sql_types(df),
    )

    with engine.connect() as conn:
        db_rows = conn.execute(text(f"SELECT COUNT(*) FROM [{RAW_SCHEMA}].[{table}]")).scalar()
    return len(df), int(db_rows)


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Load Olist CSV files into the raw schema.")
    p.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR,
                   help="folder that contains the 9 Olist CSV files (default: ./data)")
    p.add_argument("--only", nargs="+", choices=sorted(SOURCES),
                   help="load only these tables")
    return p.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(message)s",
                        datefmt="%H:%M:%S")
    args = parse_args()
    tables = args.only or list(SOURCES)

    # 1) check all files exist before touching the database
    missing_files = [SOURCES[t]["file"] for t in tables
                     if not (args.data_dir / SOURCES[t]["file"]).exists()]
    if missing_files:
        log.error("Missing files in %s: %s", args.data_dir.resolve(), ", ".join(missing_files))
        return 1

    engine = build_engine()
    ensure_schema(engine, RAW_SCHEMA)
    loaded_at = datetime.now(timezone.utc).replace(tzinfo=None)

    # 2) load each file and validate row counts
    summary, failed = [], False
    for table in tables:
        src = SOURCES[table]
        start = time.perf_counter()
        try:
            csv_rows, db_rows = load_table(engine, table, args.data_dir / src["file"],
                                           src["columns"], loaded_at)
        except Exception as exc:  # keep going so we see every problem in one run
            log.error("%-35s FAILED: %s", f"{RAW_SCHEMA}.{table}", exc)
            summary.append((table, "-", "-", "FAILED"))
            failed = True
            continue

        status = "OK" if csv_rows == db_rows else "COUNT MISMATCH"
        failed |= status != "OK"
        log.info("%-35s %9s rows  (%.1fs)  %s", f"{RAW_SCHEMA}.{table}", f"{db_rows:,}",
                 time.perf_counter() - start, status)
        summary.append((table, csv_rows, db_rows, status))

    # 3) summary
    print("\n" + "-" * 72)
    print(f"{'table':<36}{'csv rows':>11}{'db rows':>11}  status")
    print("-" * 72)
    for table, csv_rows, db_rows, status in summary:
        fmt = lambda n: f"{n:,}" if isinstance(n, int) else n
        print(f"{RAW_SCHEMA + '.' + table:<36}{fmt(csv_rows):>11}{fmt(db_rows):>11}  {status}")
    print("-" * 72)

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
