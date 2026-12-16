-- Analytical dataset: one row per product, store and week from the first week on sale.
-- Variable complete_weeks is set by prepare.py.

CREATE OR REPLACE TABLE weekly_all AS
SELECT s.item_id, s.store_id, s.week, sum(s.units) AS units_sold, count(*) AS days
FROM fact_sales_daily s
GROUP BY ALL;

CREATE OR REPLACE TABLE weekly_sales AS
WITH first_week AS (
    SELECT item_id, store_id, min(week) AS launch_week
    FROM fact_price_weekly GROUP BY ALL
),
joined AS (
    SELECT
        a.item_id, p.dept_id, a.store_id, st.state_id, a.week, w.week_start,
        a.units_sold, f.launch_week, a.week - f.launch_week AS weeks_since_launch,
        pr.sell_price, pr.sell_price IS NULL AS price_was_missing,
        w.event_count, w.events,
        CASE st.state_id WHEN 'CA' THEN w.snap_days_CA
                         WHEN 'TX' THEN w.snap_days_TX ELSE w.snap_days_WI END AS snap_days
    FROM weekly_all a
    JOIN first_week f USING (item_id, store_id)
    JOIN dim_product p USING (item_id)
    JOIN dim_store st USING (store_id)
    JOIN dim_week w USING (week)
    LEFT JOIN fact_price_weekly pr USING (item_id, store_id, week)
    WHERE a.week <= getvariable('complete_weeks') AND a.week >= f.launch_week
),
priced AS (
    SELECT *,
        max(sell_price) OVER (PARTITION BY item_id, store_id ORDER BY week
                              ROWS BETWEEN 12 PRECEDING AND CURRENT ROW) AS price_high_13w,
        lag(sell_price) OVER (PARTITION BY item_id, store_id ORDER BY week) AS previous_price
    FROM joined
)
SELECT *,
    1 - sell_price / price_high_13w AS gap_to_price_high,
    sell_price / previous_price - 1 AS price_change
FROM priced
ORDER BY item_id, store_id, week;

-- One row per unbroken run of zero-sales weeks. These are possible stockouts, not confirmed ones.
CREATE OR REPLACE TABLE zero_runs AS
WITH zeros AS (
    SELECT item_id, store_id, week,
           week - row_number() OVER (PARTITION BY item_id, store_id ORDER BY week) AS run_id
    FROM weekly_sales WHERE units_sold = 0
),
runs AS (
    SELECT item_id, store_id, min(week) AS start_week, max(week) AS end_week, count(*) AS weeks
    FROM zeros GROUP BY item_id, store_id, run_id
)
SELECT r.*,
    r.end_week < getvariable('complete_weeks') AS sales_came_back,
    count(*) OVER (PARTITION BY item_id, store_id) AS runs_for_series,
    (SELECT avg(units_sold) FROM weekly_sales w
     WHERE w.item_id = r.item_id AND w.store_id = r.store_id
       AND w.week BETWEEN r.start_week - 8 AND r.start_week - 1) AS avg_units_8w_before
FROM runs r
ORDER BY item_id, store_id, start_week;
