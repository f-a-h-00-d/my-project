# SQL Analysis Report (Member 4)

Three analyses on the Olist e-commerce data. Each query is saved in this
folder and the raw result of each query is in `results/`.

| # | Question | Query file |
|---|---|---|
| 1 | Where do deliveries arrive late? | `01_delivery_delay_by_state.sql` |
| 2 | Do customers come back to buy again? | `02_cohort_retention.sql` |
| 3 | Which sellers get the best reviews? | `03_seller_ranking.sql` |

**How the queries were run:** T-SQL on SQL Server, database `olist`, on the
tables loaded from the Olist files. When the dbt marts (`fct_orders`,
`dim_customer`, `dim_seller`) are final, the same logic can be moved onto them.

---

## Analysis 1: Average delivery delay by state

**Question:** In each Brazilian state, do orders arrive before or after the
date promised to the customer?

**Method:** Join `orders` with `customers` to get the state. Keep only
delivered orders that have a delivery date. For each state we compute the
average delivery time, the average delay (actual date minus estimated date),
and the percentage of orders that arrived late.

**Key results**

| State | Orders | Avg delivery (days) | Avg delay (days) | Late orders |
|---|---|---|---|---|
| AL | 397 | 24.5 | -8.1 | 23.9% |
| PI | 476 | 19.5 | -10.7 | 16.0% |
| CE | 1,279 | 21.3 | -10.1 | 15.3% |
| SE | 335 | 21.5 | -9.3 | 15.2% |
| BA | 3,256 | 19.3 | -10.1 | 14.0% |
| RJ | 12,350 | 15.3 | -11.1 | 13.5% |
| SP | 40,494 | 8.8 | -10.4 | 5.9% |
| MG | 11,354 | 12.0 | -12.6 | 5.6% |
| PR | 4,923 | 12.0 | -12.6 | 5.0% |
| RO | 243 | 19.4 | -19.4 | 2.9% |

**Interpretation**

- The average delay is negative in every state, which means orders usually
  arrive **before** the estimated date. The company gives cautious estimates.
- The average alone can hide late orders, because early orders cancel out
  late ones. That is why we also report the **percentage of late orders**.
- AL has the highest share of late orders (23.9%): about one order in four.
- RJ is the most important case. It is a large state (12,350 orders) and 13.5%
  of its orders are late, more than twice the rate of SP (5.9%).
- Best performance is in SP, MG and PR (5.0% to 5.9% late).
- Remote states such as AM, AP, RO and AC deliver slowly (about 19 to 27 days)
  but rarely late (about 3% to 4.5%), because their estimated dates are long.
- Small states (RR with 41 orders, AP with 67, AC with 80) have few orders, so
  their numbers should not be over-interpreted.

---

## Analysis 2: Monthly cohort retention

**Question:** Of the customers who bought for the first time in a given
month, what share bought again in the following months?

**Method:** Customers are identified with `customer_unique_id`, because
`customer_id` changes with every order and would make every customer look new.
Each customer is assigned to a cohort (the month of the first purchase). We
count how many customers of each cohort bought in month 0, 1, 2, ... 12 and
divide by the cohort size. Canceled and unavailable orders are excluded, and
cohorts start in January 2017 (2016 has very few customers).

**Key results**

| Cohort | Customers | Retention after 1 month |
|---|---|---|
| Jan 2017 | 752 | 0.40% |
| Oct 2017 | 4,392 | 0.71% (highest) |
| Nov 2017 | 7,190 | 0.56% |
| Dec 2017 | 5,439 | 0.22% |
| Jan 2018 | 6,951 | 0.33% |
| Apr 2018 | 6,698 | 0.58% |

Across the cohorts from Jan 2017 to Jul 2018, about 427 of roughly 88,000
customers (about 0.5%) bought again in the following month.

**Interpretation**

- Retention is below 1% in every cohort and every month. Most Olist
  customers buy **only once**.
- There is no clear downward curve. Values go up and down (for example Jan 2017:
  0.40%, 0.27%, 0.13%, 0.40%) because only 1 to 5 customers return each month.
  The right reading is a low and flat level, not a gradual decline.
- The company is growing: cohorts grew from 752 customers (Jan 2017) to more
  than 6,000 per month in 2018. New customers are acquired quickly but are not
  retained after the first order.
- November 2017 is the largest cohort (7,190), probably because of Black
  Friday promotions. It did not retain better than the other cohorts (0.56%).
- The last cohort (Aug 2018) shows 0.02% after one month. This is not a real
  result: the data ends in 2018, so that month is incomplete.

---

## Analysis 3: Seller ranking by review score

**Question:** Which sellers get the best reviews from customers?

**Method:** A review belongs to an order, not to a seller, so we link
review, order and seller. Orders with several reviews use the average review.
An order with several items from one seller counts once for that seller. We
keep only sellers with **at least 30 reviewed orders**, so one lucky 5-star
order cannot put a seller first. Sellers are ranked with `RANK()`.

**Key results:** 628 sellers pass the filter (out of 3,095 sellers).

| Rank | State | Reviewed orders | Avg score |
|---|---|---|---|
| 1 | PR | 33 | 5.00 |
| 2 | PR | 30 | 4.83 |
| 3 | SP | 67 | 4.82 |
| 626 | PR | 74 | 3.00 |
| 627 | SP | 198 | 2.69 |
| 628 | SP | 114 | 2.33 |

**Interpretation**

- The worst sellers are reliable findings. The last seller has 114 reviewed
  orders with an average of 2.33, and the second to last has 198 orders at
  2.69. These are large samples, not luck.
- Most top sellers are in SP, but SP also has the two worst sellers. Review
  quality depends on the seller, not on the state.
- The biggest sellers have medium scores. For example, a seller with 1,838
  reviewed orders scores 3.94, and one with 1,785 orders scores 3.83. As volume
  grows the average moves toward the overall average.
- Rank 1 has only 33 orders, close to the filter limit, so small and large
  sellers are not directly comparable. The 30-order filter removes the
  misleading cases but does not remove this difference.
- Tied sellers share the same rank (for example two sellers at rank 20), which
  is the normal behavior of `RANK()`.

---

## Limitations

- The queries ran on the loaded Olist tables, not yet on the final dbt marts.
- The Olist data covers 2016 to 2018 only, so the latest cohorts are incomplete.
- Review scores are customer opinions and may be affected by delivery problems
  that are not the seller's fault.
