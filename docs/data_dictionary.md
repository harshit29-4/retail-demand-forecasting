# Data dictionary

## Database tables (`data/interim/retail.duckdb`)

| Table | One row per | Unique key |
|---|---|---|
| `dim_product` | product | `item_id` |
| `dim_store` | store | `store_id` |
| `dim_date` | day | `date` |
| `dim_week` | Walmart week, Saturday to Friday | `week` (also `wm_yr_wk`) |
| `fact_sales_daily` | product, store and day | `item_id, store_id, date` |
| `fact_price_weekly` | product, store and week with a price | `item_id, store_id, week` |
| `weekly_all` | product, store and week, before any filtering | `item_id, store_id, week` |
| `weekly_sales` | product, store and week, from the first week on sale | `item_id, store_id, week` |
| `zero_runs` | unbroken run of zero-sales weeks | `item_id, store_id, start_week` |

**Relationships:** each product, store and date matches many sales rows, and each week matches 7 dates. Weeks 278 to 282 in the calendar tables are not used: sales data covers only 2 days of week 278 and nothing after it.

## Weekly dataset (`data/processed/weekly_sales.parquet`)

| Column | Meaning |
|---|---|
| `item_id`, `dept_id` | Product and its department (FOODS_1, FOODS_2 or FOODS_3) |
| `store_id`, `state_id` | Store and its state |
| `week` | Week number. 1 starts on 29 January 2011 and 277 ends on 20 May 2016 |
| `week_start` | The Saturday on which the week starts |
| `units_sold` | **Target.** Units sold in the week. Never filled, capped or smoothed |
| `launch_week` | First week in which the product had a price in that store |
| `weeks_since_launch` | Weeks since then. 0 in the launch week |
| `sell_price` | Price that week, in US dollars |
| `price_was_missing` | True if no price was recorded |
| `price_high_13w` | Highest price in this week and the 12 before it |
| `gap_to_price_high` | How far the price is below that high. 0.1 means 10% below. Not a promotion flag |
| `previous_price` | Last week's price. Blank in the first week |
| `price_change` | Change from last week's price. 0.05 means up 5%. Blank in the first week |
| `event_count`, `events` | Number of calendar events in the week, and the names of the main ones |
| `snap_days` | Days in the week on which SNAP food assistance could be used in that state |

## Zero-sales runs (`data/processed/zero_runs.parquet`)

| Column | Meaning |
|---|---|
| `start_week`, `end_week`, `weeks` | When the run started and ended, and its length |
| `sales_came_back` | True if the run ended before the data did |
| `runs_for_series` | Number of runs for that product and store |
| `avg_units_8w_before` | Average weekly units in the 8 weeks before the run |

These are possible stockouts. M5 cannot confirm them.

## Result files (`outputs/metrics/`)

| File | Contents |
|---|---|
| `baselines_*.csv` | Scores for each method, overall and by segment. WAPE and bias are shares, so 0.42 means 42% |
| `inventory_*.csv` | Simulation results by policy, setting and lead time |
| `inventory_segments_*.csv` | The same, split by type of product |
| `fresh_*.csv` | Promotion and stockout tables from `fresh.py`, companion data only. Effects are shares. Lost and sold units are in the publisher's scaled units |
| `patterns_*.csv` | Sales pattern tables from `patterns.py`, training weeks only. Effects are shares, so 0.05 means 5% higher. `low` and `high` are 95% ranges |
