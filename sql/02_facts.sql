-- Fact tables.

-- One row per product, store and day
CREATE OR REPLACE TABLE fact_sales_daily AS
WITH long AS (
    UNPIVOT (SELECT * EXCLUDE (id, dept_id, cat_id, state_id) FROM sales_wide)
    ON COLUMNS('^d_[0-9]+$') INTO NAME d VALUE units
)
SELECT l.item_id, l.store_id, dd.date, dd.week, CAST(l.units AS INTEGER) AS units
FROM long l
JOIN dim_date dd ON dd.day_number = CAST(substr(l.d, 3) AS INTEGER);

-- One row per product, store and week in which the product had a price
CREATE OR REPLACE TABLE fact_price_weekly AS
SELECT p.item_id, p.store_id, w.week, p.sell_price
FROM read_csv(getvariable('raw_dir') || '/sell_prices.csv') p
JOIN dim_week w USING (wm_yr_wk)
JOIN dim_product USING (item_id)
JOIN dim_store USING (store_id);
