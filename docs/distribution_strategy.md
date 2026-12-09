# Distribution Strategy (Azure Synapse)

## Overview
Synapse splits every table across 60 distributions. The distribution
strategy decides how rows are spread, to reduce data movement during joins.

## Strategy per table

| Table | Layer | Rows | Distribution | Column | Reason |
|---|---|---|---|---|---|
| fct_orders | mart | ~99K | HASH | order_id | Main fact table, one row per order, joined on order_id |
| int_order_totals | intermediate | ~99K | HASH | order_id | One row per order, same key as fct_orders so joins stay local |
| raw.orders | raw | ~99K | HASH | order_id | Same join key as the order tables below |
| raw.order_items | raw | ~112K | HASH | order_id | Largest table, same join key as orders |
| raw.order_payments | raw | ~104K | HASH | order_id | Same join key as orders |
| raw.order_reviews | raw | ~99K | HASH | order_id | Same join key as orders |
| raw.geolocation | raw | ~1M | ROUND_ROBIN | - | No unique key, many duplicate points per zip prefix, loaded as-is |
| dim_customer | mart | ~99K | REPLICATE | - | Dimension, joined often |
| dim_product | mart | ~33K | REPLICATE | - | Small dimension |
| dim_seller | mart | ~3K | REPLICATE | - | Very small dimension |
| raw.product_category_name_translation | raw | 71 | REPLICATE | - | Tiny lookup table |
| Staging tables (stg_*) | staging | - | ROUND_ROBIN | - | Fast loading, no joins needed |

## Why HASH on order_id
order_id is the join key between orders, order_items, order_payments and
order_reviews, and it is the primary key of fct_orders and int_order_totals.
Hashing them all on the same column keeps related rows in the same
distribution, so joins need no data shuffling between nodes.
order_id also has many unique values, so rows spread evenly.

## Why not product_id or seller_id
- seller_id has only ~3K values and some sellers sell far more than
  others, so the data would be skewed.
- product_id joins only to a small table, so it does not help the big joins.

## Why REPLICATE for dimensions
A full copy of each small table sits on every node, so joins from the
fact table never move data.

## Why ROUND_ROBIN for staging and geolocation
Staging tables are loaded fast and then transformed. They are not
joined heavily, so even spreading is enough.
geolocation is the largest table (~1M rows) and has no unique key
(many points per zip prefix), so there is no good hash column.
After it is deduplicated in the staging layer it becomes a small
lookup table and could be switched to REPLICATE.

## Note on current data size
The Olist dataset is small (about 1M rows in the largest table, under
120K in the others), so Synapse would perform well even with simple
settings. This design shows the strategy that would be used at
production scale. It is a design document and was not executed on a
Synapse pool.

## Note on names
- Mart and intermediate names (fct_orders, dim_customer, dim_seller,
  dim_product, int_order_totals) match the dbt project.
- Raw table names (raw.order_payments, raw.order_reviews,
  raw.product_category_name_translation) match the ingestion scripts.
- Schema names for the marts (dbo) are an assumption and should be confirmed.

## Example DDL

```sql
CREATE TABLE dbo.fct_orders
WITH (
    DISTRIBUTION = HASH(order_id),
    CLUSTERED COLUMNSTORE INDEX
)
AS SELECT * FROM staging.stg_orders;

CREATE TABLE dbo.dim_seller
WITH (
    DISTRIBUTION = REPLICATE,
    CLUSTERED INDEX (seller_id)
)
AS SELECT * FROM staging.stg_sellers;

CREATE TABLE staging.stg_geolocation
WITH (
    DISTRIBUTION = ROUND_ROBIN,
    HEAP
)
AS SELECT * FROM raw.geolocation;
```