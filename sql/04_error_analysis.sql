-- Error analysis: which products, places and weeks the forecast misses, and why.
-- Inputs: `forecasts` (validation forecasts, weeks 242 to 265) and `weekly` (weeks 1 to 265). No final test week is loaded.
-- Each block after "-- name:" is one result table, saved as outputs/metrics/error_<name>.csv by segments.py.
-- Error (WAPE) = total miss / units sold. Bias = (forecast - sold) / units sold.

-- setup: what each product in each store looked like before validation (fixed at week 241)
CREATE OR REPLACE TABLE profile AS
WITH recent AS (
    SELECT item_id, store_id, week, units_sold, sell_price FROM weekly WHERE week BETWEEN 190 AND 241
), pattern AS (
    SELECT item_id, store_id,
           COUNT(*) * 1.0 / NULLIF(COUNT(*) FILTER (units_sold > 0), 0)                                  AS weeks_between_sales,
           POWER(STDDEV_POP(units_sold) FILTER (units_sold > 0) / AVG(units_sold) FILTER (units_sold > 0), 2) AS size_variation,
           COALESCE(SUM(units_sold) FILTER (week >= 216), 0) / NULLIF(COUNT(*) FILTER (week >= 216), 0)  AS units_per_week,
           MAX(sell_price) FILTER (week = 241)                                                           AS price
    FROM recent GROUP BY ALL
)
SELECT k.item_id, k.store_id, k.dept_id, k.state_id,
       CASE WHEN COALESCE(p.units_per_week, 0) >= getvariable('high_units') THEN 'High velocity' ELSE 'Low velocity' END AS velocity,
       CASE WHEN p.weeks_between_sales IS NULL THEN 'No sales yet'
            WHEN p.weeks_between_sales < 1.32 AND p.size_variation < 0.49 THEN 'Smooth'
            WHEN p.weeks_between_sales < 1.32 THEN 'Erratic'
            WHEN p.size_variation < 0.49 THEN 'Intermittent' ELSE 'Lumpy' END                            AS pattern,
       CASE WHEN p.price IS NULL THEN 'New' WHEN p.price < 2 THEN '1. Under $2' WHEN p.price < 4 THEN '2. $2 to $4'
            WHEN p.price < 7 THEN '3. $4 to $7' ELSE '4. $7 or more' END                                 AS price_band
FROM (SELECT DISTINCT item_id, store_id, dept_id, state_id FROM weekly) k LEFT JOIN pattern p USING (item_id, store_id);

-- setup: every forecast with its labels. Labels in "why" use hindsight. They explain misses and are never model inputs.
CREATE OR REPLACE TABLE labelled AS
WITH history AS (
    SELECT f.origin, f.item_id, f.store_id,
           AVG(w.units_sold) FILTER (w.week > f.origin - 4)  AS last_4,
           AVG(w.units_sold) FILTER (w.week > f.origin - 13) AS last_13,
           AVG(w.units_sold) FILTER (w.week <= f.origin - 4) AS earlier,
           MAX(w.sell_price) FILTER (w.week = f.origin)      AS price_known
    FROM (SELECT DISTINCT origin, item_id, store_id FROM forecasts) f
    JOIN weekly w ON w.item_id = f.item_id AND w.store_id = f.store_id AND w.week BETWEEN f.origin - 25 AND f.origin
    GROUP BY ALL
)
SELECT f.*, p.* EXCLUDE (item_id, store_id, dept_id), ABS(f.forecast - f.actual) AS miss, ABS(f.simple - f.actual) AS simple_miss,
       CASE WHEN w.snap_days = 0 THEN '0 days' WHEN w.snap_days <= 3 THEN '1 to 3 days' ELSE '4 to 7 days' END AS snap,
       CASE WHEN w.events ILIKE '%Christmas%' THEN 'Christmas week' WHEN w.events ILIKE '%Thanksgiving%' THEN 'Thanksgiving week'
            WHEN w.event_count > 0 THEN 'Other event week' ELSE 'No event' END                           AS event,
       CASE WHEN h.earlier IS NULL OR h.earlier = 0 THEN 'No earlier sales' WHEN h.last_4 > 1.3 * h.earlier THEN 'Rising'
            WHEN h.last_4 < 0.7 * h.earlier THEN 'Falling' ELSE 'Stable' END                             AS trend,
       CASE WHEN f.actual = 0 AND COALESCE(h.last_13, 0) >= 3 THEN '1. Sold nothing (possible empty shelf)'
            WHEN COALESCE(h.last_4, 0) < 0.25 * COALESCE(h.last_13, 0) AND f.actual > f.forecast THEN '2. Came back after a near stop'
            WHEN ABS(w.sell_price / h.price_known - 1) > 0.005 THEN '3. Price changed after the forecast'
            WHEN f.actual > 2 * COALESCE(h.last_13, 0) AND f.actual >= 5 THEN '4. Sales more than doubled'
            WHEN f.actual < 0.5 * COALESCE(h.last_13, 0) AND COALESCE(h.last_13, 0) >= 5 THEN '5. Sales more than halved'
            ELSE '6. Ordinary week' END                                                                  AS why
FROM forecasts f
JOIN profile p USING (item_id, store_id)
JOIN weekly w ON w.item_id = f.item_id AND w.store_id = f.store_id AND w.week = f.week
LEFT JOIN history h ON h.origin = f.origin AND h.item_id = f.item_id AND h.store_id = f.store_id;

-- name: segments
-- One row per group, for every way of grouping
WITH long AS (
    UNPIVOT (SELECT 'All food' AS everything, velocity, pattern, dept_id, store_id, state_id, price_band, trend, snap, event,
                    CAST(horizon AS VARCHAR) AS weeks_ahead, CAST(origin AS VARCHAR) AS window_start, why,
                    forecast, actual, miss, simple_miss, luck FROM labelled)
    ON everything, velocity, pattern, dept_id, store_id, state_id, price_band, trend, snap, event, weeks_ahead, window_start, why
    INTO NAME grouping VALUE segment
)
SELECT grouping, segment, COUNT(*) AS forecasts, SUM(actual) AS units, SUM(miss) / NULLIF(SUM(actual), 0) AS wape,
       SUM(simple_miss) / NULLIF(SUM(actual), 0) AS simple_wape, SUM(forecast - actual) / NULLIF(SUM(actual), 0) AS bias,
       SUM(luck) / SUM(forecast) AS luck_wape,
       COUNT(*) * 1.0 / SUM(COUNT(*)) OVER g AS share_of_forecasts, SUM(actual) / SUM(SUM(actual)) OVER g AS share_of_units,
       SUM(miss) / SUM(SUM(miss)) OVER g AS share_of_error,
       (SUM(miss) - SUM(luck)) / SUM(SUM(miss) - SUM(luck)) OVER g AS share_beyond_luck
FROM long GROUP BY grouping, segment WINDOW g AS (PARTITION BY grouping) ORDER BY grouping, segment;

-- name: pairs
-- Two groupings at a time
WITH pairs AS (
    SELECT 'dept_id x velocity' AS pair, dept_id AS a, velocity AS b, * EXCLUDE (pattern) FROM labelled UNION ALL BY NAME
    SELECT 'store_id x dept_id' AS pair, store_id AS a, dept_id AS b, * EXCLUDE (pattern) FROM labelled UNION ALL BY NAME
    SELECT 'store_id x velocity' AS pair, store_id AS a, velocity AS b, * EXCLUDE (pattern) FROM labelled UNION ALL BY NAME
    SELECT 'pattern x velocity' AS pair, pattern AS a, velocity AS b, * EXCLUDE (pattern) FROM labelled UNION ALL BY NAME
    SELECT 'price_band x velocity' AS pair, price_band AS a, velocity AS b, * EXCLUDE (pattern) FROM labelled UNION ALL BY NAME
    SELECT 'state_id x snap' AS pair, state_id AS a, snap AS b, * EXCLUDE (pattern) FROM labelled UNION ALL BY NAME
    SELECT 'velocity x weeks_ahead' AS pair, velocity AS a, CAST(horizon AS VARCHAR) AS b, * EXCLUDE (pattern) FROM labelled UNION ALL BY NAME
    SELECT 'velocity x trend' AS pair, velocity AS a, trend AS b, * EXCLUDE (pattern) FROM labelled UNION ALL BY NAME
    SELECT 'velocity x why' AS pair, velocity AS a, why AS b, * EXCLUDE (pattern) FROM labelled
)
SELECT pair, a, b, COUNT(*) AS forecasts, SUM(actual) AS units, SUM(miss) / NULLIF(SUM(actual), 0) AS wape,
       SUM(simple_miss) / NULLIF(SUM(actual), 0) AS simple_wape, SUM(forecast - actual) / NULLIF(SUM(actual), 0) AS bias,
       SUM(actual) / SUM(SUM(actual)) OVER g AS share_of_units, SUM(miss) / SUM(SUM(miss)) OVER g AS share_of_error
FROM pairs GROUP BY pair, a, b WINDOW g AS (PARTITION BY pair) ORDER BY pair, a, b;

-- name: concentration
-- How few products in stores hold how much of the error
WITH lines AS (
    SELECT item_id, store_id, SUM(miss) AS miss, SUM(actual) AS units FROM labelled GROUP BY ALL
), ranked AS (
    SELECT *, PERCENT_RANK() OVER (ORDER BY miss DESC) AS place FROM lines
)
SELECT top AS top_share_of_lines, COUNT(*) FILTER (place <= top) AS lines, SUM(miss) FILTER (place <= top) / SUM(miss) AS share_of_error,
       SUM(units) FILTER (place <= top) / SUM(units) AS share_of_units
FROM ranked, (VALUES (0.01), (0.05), (0.10), (0.20), (0.50)) t(top) GROUP BY top ORDER BY top;

-- name: top_lines
-- The 50 products in stores with the most missed units
SELECT l.item_id, l.store_id, l.velocity, l.pattern, SUM(actual) AS units, SUM(miss) AS missed_units, SUM(miss) / NULLIF(SUM(actual), 0) AS wape,
       SUM(forecast - actual) / NULLIF(SUM(actual), 0) AS bias, COUNT(*) FILTER (actual = 0) AS weeks_at_zero,
       ARG_MAX(why, miss) AS reason_of_largest_miss, ARG_MAX(week, miss) AS week_of_largest_miss
FROM labelled l GROUP BY ALL ORDER BY missed_units DESC LIMIT 50;
