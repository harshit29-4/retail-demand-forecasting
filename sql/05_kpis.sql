-- Phase 13: business KPIs. Definitions and owners are in docs/kpi_definitions.md.
-- Inputs: the star schema (attached as `db`, read only), `scored` (locked forecasts with what was sold, weeks 242 to 277),
--         `stock_lines`, `stock_runs`, `stock_keys` (the Phase 12 simulation) and `rates` (cost assumptions).
-- Variables: last_week, high_units, speed_from, speed_to, test_from.
-- Saved as outputs/metrics/kpi_<name>.csv by kpis.py, which also checks the totals against the raw daily sales.
-- "This year" is the last 52 full weeks and "last year" the 52 before. Stock figures are simulated.

-- setup: how fast each product sells in each store, fixed over weeks 216 to 241 as in the forecast work
CREATE OR REPLACE TABLE speeds AS
SELECT item_id, store_id,
       CASE WHEN COALESCE(AVG(units_sold) FILTER (week BETWEEN getvariable('speed_from') AND getvariable('speed_to')), 0) >= getvariable('high_units')
            THEN 'high' ELSE 'low' END AS speed
FROM db.weekly_sales GROUP BY ALL;

-- setup: one row per product, store and week, built from the fact and dimension tables
CREATE OR REPLACE TABLE sales AS
SELECT f.item_id, f.store_id, s.state_id, p.dept_id, v.speed, f.week, w.week_start, f.units_sold AS units, f.units_sold * pr.sell_price AS value, pr.sell_price AS price,
       f.launch_week, ABS(f.price_change) > 0.005 AS price_moved,
       CASE WHEN f.week > getvariable('last_week') - 52 THEN 'this' WHEN f.week > getvariable('last_week') - 104 THEN 'last' END AS year
FROM db.weekly_sales f
JOIN db.dim_product p USING (item_id)
JOIN db.dim_store s USING (store_id)
JOIN db.dim_week w USING (week)
JOIN db.fact_price_weekly pr USING (item_id, store_id, week)
JOIN speeds v USING (item_id, store_id);

-- name: weekly
-- Sales by week, store, department and speed. The smallest pieces of the dashboard: everything else there adds these up
SELECT week, week_start, state_id, store_id, dept_id, speed, SUM(units)::BIGINT AS units, SUM(value)::DOUBLE AS value, COUNT(*) AS lines_on_sale,
       COUNT(*) FILTER (units = 0) AS lines_without_sales, COUNT(*) FILTER (price_moved) AS price_changes
FROM sales GROUP BY ALL ORDER BY week, store_id, dept_id, speed;

-- name: growth
-- This year against last year, for all food and by state, store, department, and store with department
WITH totals AS (
    SELECT CASE WHEN GROUPING(state_id, store_id, dept_id) = 7 THEN 'All food' WHEN GROUPING(store_id, dept_id) = 3 THEN 'State'
                WHEN GROUPING(dept_id) = 1 THEN 'Store' WHEN GROUPING(store_id) = 1 THEN 'Department' ELSE 'Store and department' END AS level,
           state_id, store_id, dept_id,
           SUM(units) FILTER (year = 'this') AS units, SUM(units) FILTER (year = 'last') AS units_last_year,
           SUM(value) FILTER (year = 'this') AS value, SUM(value) FILTER (year = 'last') AS value_last_year,
           COUNT(*) FILTER (year = 'this' AND units = 0) / COUNT(*) FILTER (year = 'this') AS weeks_without_sales,
           COUNT(*) FILTER (year = 'last' AND units = 0) / COUNT(*) FILTER (year = 'last') AS weeks_without_sales_last_year,
           COUNT(*) FILTER (year = 'this') / 52 AS lines_on_sale, COUNT(*) FILTER (year = 'last') / 52 AS lines_on_sale_last_year,
           COUNT(*) FILTER (year = 'this' AND price_moved) / COUNT(*) FILTER (year = 'this') AS weeks_with_price_change
    FROM sales WHERE year IS NOT NULL
    GROUP BY GROUPING SETS ((), (state_id), (state_id, store_id), (dept_id), (state_id, store_id, dept_id))
)
SELECT *, units / units_last_year - 1 AS units_growth, value / value_last_year - 1 AS value_growth,
       value / SUM(value) OVER (PARTITION BY level) AS share_of_value, units / SUM(units) OVER (PARTITION BY level) AS share_of_units,
       (units - units_last_year) / SUM(units_last_year) OVER (PARTITION BY level) AS points_of_growth,
       RANK() OVER (PARTITION BY level ORDER BY value DESC) AS place
FROM totals ORDER BY level, state_id, store_id, dept_id;

-- name: years
-- Full 52-week years counted back from the last week, with growth on the year before
WITH y AS (
    SELECT FLOOR((getvariable('last_week') - week) / 52)::INT AS years_back, store_id, units, value FROM sales
), t AS (
    SELECT years_back, COALESCE(store_id, 'All stores') AS store_id, SUM(units) AS units, SUM(value) AS value FROM y
    WHERE years_back < FLOOR(getvariable('last_week') / 52) GROUP BY GROUPING SETS ((years_back), (years_back, store_id))
)
SELECT *, units / LAG(units) OVER w - 1 AS units_growth, value / LAG(value) OVER w - 1 AS value_growth
FROM t WINDOW w AS (PARTITION BY store_id ORDER BY years_back DESC) ORDER BY store_id, years_back DESC;

-- name: growth_sources
-- Where the change in units came from. Each product-store line sits in exactly one group. A long gap is 13 or more weeks without a sale.
-- Lines with a gap in either year are kept together: looking only at those that came back would always show growth
WITH line AS (
    SELECT store_id, dept_id, speed, item_id, launch_week, COALESCE(SUM(units) FILTER (year = 'this'), 0) AS now,
           COALESCE(SUM(units) FILTER (year = 'last'), 0) AS before, COUNT(*) FILTER (year = 'this' AND units = 0) AS empty_now, COUNT(*) FILTER (year = 'last' AND units = 0) AS empty_before
    FROM sales WHERE year IS NOT NULL GROUP BY ALL
), grouped AS (
    SELECT *, CASE WHEN launch_week > getvariable('last_week') - 52 THEN '1. New this year'
                   WHEN launch_week > getvariable('last_week') - 104 THEN '2. Launched during last year'
                   WHEN empty_now >= 13 OR empty_before >= 13 THEN '3. Long gap in either year' ELSE '4. Sold steadily in both years' END AS source
    FROM line
)
SELECT COALESCE(store_id, 'All stores') AS store_id, COALESCE(dept_id, 'All departments') AS dept_id, COALESCE(speed, 'all') AS speed, source, COUNT(*) AS lines, SUM(now) AS units,
       SUM(before) AS units_last_year, SUM(now) - SUM(before) AS change,
       (SUM(now) - SUM(before)) / SUM(SUM(before)) OVER (PARTITION BY GROUPING(store_id), GROUPING(dept_id), GROUPING(speed), store_id, dept_id, speed) AS points_of_growth
FROM grouped GROUP BY source, CUBE (store_id, dept_id, speed) ORDER BY store_id, dept_id, speed, source;

-- name: price_and_volume
-- The change in sales value split in two: different prices, and different quantities
WITH line AS (
    SELECT store_id, item_id, COALESCE(SUM(units) FILTER (year = 'this'), 0) AS q1, COALESCE(SUM(units) FILTER (year = 'last'), 0) AS q0,
           COALESCE(SUM(value) FILTER (year = 'this'), 0) AS v1, COALESCE(SUM(value) FILTER (year = 'last'), 0) AS v0
    FROM sales WHERE year IS NOT NULL GROUP BY ALL
)
SELECT COALESCE(store_id, 'All stores') AS store_id, SUM(v0) AS value_last_year, SUM(v1) AS value,
       SUM(CASE WHEN q1 > 0 AND q0 > 0 THEN q1 * (v1 / q1 - v0 / q0) ELSE 0 END)                  AS from_prices,
       SUM(CASE WHEN q1 > 0 AND q0 > 0 THEN (q1 - q0) * (v0 / q0) ELSE v1 - v0 END)               AS from_quantities
FROM line GROUP BY ROLLUP (store_id) ORDER BY store_id;

-- name: forecast
-- Forecast against sales by week, store, department and speed. Misses of single products are added up before any netting
SELECT week, store_id, dept_id, speed, CASE WHEN week >= getvariable('test_from') THEN 'test' ELSE 'validation' END AS period, COUNT(*) AS forecasts,
       SUM(actual) AS sold, SUM(model) AS model, SUM(average) AS average, SUM(ABS(model - actual)) AS model_miss, SUM(ABS(average - actual)) AS average_miss,
       COUNT(*) FILTER (actual BETWEEN low AND high) AS inside_range
FROM scored JOIN speeds USING (item_id, store_id) GROUP BY ALL ORDER BY week, store_id, dept_id, speed;

-- name: forecast_levels
-- Error (WAPE) and bias at each planning level, for the final test weeks
WITH base AS (SELECT * FROM scored JOIN speeds USING (item_id, store_id) WHERE week >= getvariable('test_from')),
added AS (
    SELECT '1. One product in one store' AS level, actual, model, average FROM base
    UNION ALL SELECT '2. One department in one store', SUM(actual), SUM(model), SUM(average) FROM base GROUP BY week, store_id, dept_id
    UNION ALL SELECT '3. One store', SUM(actual), SUM(model), SUM(average) FROM base GROUP BY week, store_id
    UNION ALL SELECT '4. All food sales', SUM(actual), SUM(model), SUM(average) FROM base GROUP BY week
)
SELECT level, SUM(ABS(model - actual)) / SUM(actual) AS model_error, SUM(ABS(average - actual)) / SUM(actual) AS average_error, SUM(model) / SUM(actual) - 1 AS model_bias,
       SUM(average) / SUM(actual) - 1 AS average_bias
FROM added GROUP BY level ORDER BY level;

-- name: stock
-- Simulated stock by store, department and speed, for every service target of the two forecast-based rules. Sums only, so any filter can add them up
SELECT r.rule, r.service_target, l.period, k.store_id, k.dept_id, k.velocity AS speed, MAX(l.weeks) AS weeks, COUNT(*) AS lines, SUM(l.demand::DOUBLE) AS units_wanted,
       SUM(l.lost::DOUBLE) AS units_short, SUM(l.stock::DOUBLE) AS stock_weeks, SUM(l.short_weeks) AS short_weeks, SUM(l.stock_value::DOUBLE) AS stock_value,
       SUM(l.lost_value::DOUBLE) AS lost_value
FROM stock_lines l JOIN stock_runs r USING (run) JOIN stock_keys k USING (line)
WHERE r.scenario = 'Base' AND r.rule IN ('Locked model', '4-week average') GROUP BY ALL ORDER BY ALL;

-- name: attention
-- Which store and department need attention? Four checks with fixed limits. See docs/kpi_definitions.md for where the limits come from
WITH sold AS (
    SELECT store_id, dept_id, SUM(value) FILTER (year = 'this') AS value, SUM(units) FILTER (year = 'this') / SUM(units) FILTER (year = 'last') - 1 AS units_growth
    FROM sales GROUP BY ALL
), week_totals AS (
    SELECT week, store_id, dept_id, SUM(actual) AS actual, SUM(model) AS model, SUM(average) AS average
    FROM scored WHERE week >= getvariable('test_from') GROUP BY ALL
), forecast AS (
    SELECT store_id, dept_id, SUM(ABS(model - actual)) / SUM(actual) AS forecast_error, SUM(ABS(average - actual)) / SUM(actual) AS average_error,
           SUM(model) / SUM(actual) - 1 AS bias
    FROM week_totals GROUP BY ALL
), stock AS (
    SELECT k.store_id, k.dept_id, 1 - SUM(l.lost::DOUBLE) / SUM(l.demand::DOUBLE) AS demand_met, SUM(l.lost::DOUBLE) AS units_short,
           SUM(l.lost_value::DOUBLE) / 32 * 52 * MAX(b.margin) AS margin_lost_per_year
    FROM stock_lines l JOIN stock_runs r USING (run) JOIN stock_keys k USING (line) CROSS JOIN (SELECT * FROM rates WHERE costs = 'base') b
    WHERE r.scenario = 'Base' AND r.rule = 'Locked model' AND r.service_target = 0.95 GROUP BY ALL
), everything AS (SELECT 1 - SUM(units_short) / SUM(units_short / (1 - demand_met)) AS demand_met FROM stock),
flagged AS (
    SELECT s.*, f.* EXCLUDE (store_id, dept_id), t.* EXCLUDE (store_id, dept_id), e.demand_met AS demand_met_all_food,
           units_growth < -0.05 AS sales_falling, forecast_error > 0.10 AS error_high, ABS(bias) > 0.05 AS bias_high, t.demand_met < e.demand_met - 0.005 AS often_short
    FROM sold s JOIN forecast f USING (store_id, dept_id) JOIN stock t USING (store_id, dept_id) CROSS JOIN everything e
)
SELECT *, sales_falling::INT + error_high::INT + bias_high::INT + often_short::INT AS flags, RANK() OVER (ORDER BY flags DESC, margin_lost_per_year DESC) AS place
FROM flagged ORDER BY place;

-- name: watch_lines
-- Week by week for the 50 lines on the risk list of Phase 12: sold, forecast, likely range, simulated stock and units short
SELECT k.place, s.item_id, s.store_id, s.week, s.units AS sold, s.price, s.price_moved, f.model, f.average, f.low, f.high, d.on_hand AS stock, d.lost AS short
FROM risk k JOIN sales s USING (item_id, store_id) LEFT JOIN scored f USING (item_id, store_id, week)
LEFT JOIN (SELECT x.*, y.item_id, y.store_id FROM detail x JOIN stock_keys y USING (line)) d USING (item_id, store_id, week)
WHERE s.week > getvariable('last_week') - 52 ORDER BY k.place, s.week;

-- name: forecast_examples
-- A good, a typical and a poor forecast, picked by rule: the fast sellers at the 10th, 50th and 90th percentile of error in the final test
WITH scores AS (
    SELECT item_id, store_id, SUM(ABS(model - actual)) / SUM(actual) AS error
    FROM scored JOIN speeds USING (item_id, store_id) WHERE week >= getvariable('test_from') AND speed = 'high' GROUP BY item_id, store_id HAVING SUM(actual) > 0
), ranked AS (
    SELECT *, ROW_NUMBER() OVER (ORDER BY error, item_id, store_id) AS n, COUNT(*) OVER () AS lines FROM scores
), picked AS (
    SELECT r.*, p.example FROM ranked r JOIN (VALUES ('Good', 0.1), ('Typical', 0.5), ('Poor', 0.9)) p(example, place) ON r.n = CEIL(p.place * r.lines)
)
SELECT p.example, p.item_id, p.store_id, p.error, s.week, s.week_start, s.units AS sold, s.price_moved, f.model, f.low, f.high
FROM picked p JOIN sales s USING (item_id, store_id) LEFT JOIN scored f USING (item_id, store_id, week)
WHERE s.week > getvariable('last_week') - 52 ORDER BY p.error, s.week;

-- name: events
-- The main holidays of the last 52 weeks, for marking on charts
SELECT week, week_start, events FROM db.dim_week
WHERE week BETWEEN getvariable('last_week') - 51 AND getvariable('last_week') AND regexp_matches(events, 'Thanksgiving|Christmas|Easter|SuperBowl|IndependenceDay') ORDER BY week;
