-- Dimension tables. Variables raw_dir, category and stores are set by build_db.py.

CREATE OR REPLACE TEMP TABLE sales_wide AS
SELECT * FROM read_csv(getvariable('raw_dir') || '/sales_train_evaluation.csv')
WHERE cat_id = getvariable('category') AND list_contains(getvariable('stores'), store_id);

-- One row per product
CREATE OR REPLACE TABLE dim_product AS
SELECT DISTINCT item_id, dept_id, cat_id FROM sales_wide;

-- One row per store
CREATE OR REPLACE TABLE dim_store AS
SELECT DISTINCT store_id, state_id FROM sales_wide;

-- One row per day. day_number matches the d_1, d_2 ... columns in the sales file.
CREATE OR REPLACE TABLE dim_date AS
SELECT
    date,
    CAST(substr(d, 3) AS INTEGER) AS day_number,
    wm_yr_wk,
    dense_rank() OVER (ORDER BY wm_yr_wk) AS week,
    event_name_1, event_type_1, event_name_2, event_type_2,
    snap_CA, snap_TX, snap_WI
FROM read_csv(getvariable('raw_dir') || '/calendar.csv');

-- One row per Walmart week, Saturday to Friday
CREATE OR REPLACE TABLE dim_week AS
SELECT
    week, wm_yr_wk,
    min(date) AS week_start,
    max(date) AS week_end,
    count(*) AS days_in_calendar,
    month(min(date)) AS month,
    string_agg(event_name_1, ', ' ORDER BY date) AS events,
    count(event_name_1) + count(event_name_2) AS event_count,
    sum(snap_CA) AS snap_days_CA, sum(snap_TX) AS snap_days_TX, sum(snap_WI) AS snap_days_WI
FROM dim_date
GROUP BY week, wm_yr_wk;
