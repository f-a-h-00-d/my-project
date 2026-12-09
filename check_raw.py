"""
Quick data-quality profile of the raw tables (run after load_raw.py).

Prints, for every raw table: row count, NULLs per column and duplicate keys.
Useful to document what the staging layer has to clean.

    python python/check_raw.py
"""

from __future__ import annotations

import sys

from sqlalchemy import text

from load_raw import RAW_SCHEMA, SOURCES, build_engine

# Natural key of each table (grain of the source file)
KEYS = {
    "customers": ["customer_id"],
    "geolocation": ["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng",
                    "geolocation_city", "geolocation_state"],
    "orders": ["order_id"],
    "order_items": ["order_id", "order_item_id"],
    "order_payments": ["order_id", "payment_sequential"],
    "order_reviews": ["review_id", "order_id"],
    "products": ["product_id"],
    "sellers": ["seller_id"],
    "product_category_name_translation": ["product_category_name"],
}


def main() -> int:
    engine = build_engine()
    with engine.connect() as conn:
        for table, src in SOURCES.items():
            fq = f"[{RAW_SCHEMA}].[{table}]"
            rows = conn.execute(text(f"SELECT COUNT(*) FROM {fq}")).scalar()

            null_sql = ", ".join(
                f"SUM(CASE WHEN [{c}] IS NULL THEN 1 ELSE 0 END) AS [{c}]" for c in src["columns"]
            )
            nulls = conn.execute(text(f"SELECT {null_sql} FROM {fq}")).mappings().one()

            key_cols = ", ".join(f"[{c}]" for c in KEYS[table])
            dupes = conn.execute(text(
                f"SELECT COUNT(*) FROM (SELECT {key_cols} FROM {fq} "
                f"GROUP BY {key_cols} HAVING COUNT(*) > 1) d"
            )).scalar()

            print(f"\n=== {RAW_SCHEMA}.{table}  ({rows:,} rows) ===")
            print(f"  duplicate keys on ({', '.join(KEYS[table])}): {dupes:,}")
            for col, n in nulls.items():
                if n:
                    print(f"  NULL {col:<35} {n:>9,}  ({n / rows:.1%})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
