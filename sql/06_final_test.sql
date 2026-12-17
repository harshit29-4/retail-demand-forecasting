-- Final test KPIs. Input: `forecasts`, one row per product, store and week, with three forecasts and the units sold.
-- Versions: locked = the frozen model, matched = the frozen model with matching totals, average = 4-week average.
-- Error (WAPE) = total miss / units sold. Bias = (forecast - sold) / units sold.
-- Units short = sold above the forecast. Units over = forecast above what sold.
-- Each block after "-- name:" is one result table, saved as outputs/metrics/final_test_<name>.csv by final_test.py.

-- setup: one row per version, for all products and for each velocity group
CREATE OR REPLACE TABLE long AS
WITH versions AS (
    UNPIVOT (SELECT origin, horizon, item_id, store_id, dept_id, velocity, actual, locked, matched, average FROM forecasts)
    ON locked, matched, average INTO NAME version VALUE forecast
)
SELECT 'all' AS speed, * EXCLUDE (velocity) FROM versions
UNION ALL
SELECT velocity AS speed, * EXCLUDE (velocity) FROM versions;

-- setup: forecasts and sales added up to each planning level, one row per week
CREATE OR REPLACE TABLE planned AS
SELECT speed, version, origin, horizon, item_id, store_id, dept_id,
       CASE GROUPING(item_id, store_id, dept_id)
            WHEN 1 THEN 'One product in one store' WHEN 3 THEN 'One product, all stores' WHEN 4 THEN 'One department in one store'
            WHEN 5 THEN 'One store' WHEN 7 THEN 'All food sales' END AS level,
       SUM(forecast) AS forecast, SUM(actual) AS actual
FROM long
GROUP BY GROUPING SETS ((speed, version, origin, horizon, item_id, store_id), (speed, version, origin, horizon, item_id),
                        (speed, version, origin, horizon, store_id, dept_id), (speed, version, origin, horizon, store_id),
                        (speed, version, origin, horizon));

-- name: levels
SELECT level, speed, version, SUM(ABS(forecast - actual)) / SUM(actual) AS wape, SUM(forecast - actual) / SUM(actual) AS bias,
       SUM(actual) AS units_sold, SUM(GREATEST(actual - forecast, 0)) AS units_short, SUM(GREATEST(forecast - actual, 0)) AS units_over,
       COUNT(*) AS forecasts
FROM planned GROUP BY ALL ORDER BY level, speed, version;

-- name: four_weeks
-- The same, for the total of each 4-week window
WITH totals AS (
    SELECT level, speed, version, origin, item_id, store_id, dept_id, SUM(forecast) AS forecast, SUM(actual) AS actual FROM planned GROUP BY ALL
)
SELECT level, speed, version, SUM(ABS(forecast - actual)) / SUM(actual) AS wape, COUNT(*) AS forecasts
FROM totals GROUP BY ALL ORDER BY level, speed, version;

-- name: windows
SELECT level, origin, version, SUM(ABS(forecast - actual)) / SUM(actual) AS wape, SUM(forecast - actual) / SUM(actual) AS bias, SUM(actual) AS units_sold
FROM planned WHERE speed = 'all' GROUP BY ALL ORDER BY level, origin, version;

-- name: scorecard
-- Every store, and every department in every store, side by side. Rank 1 has the lowest error with matching totals.
WITH wide AS (
    SELECT level, store_id, COALESCE(dept_id, 'All food') AS department, SUM(actual) FILTER (version = 'locked') AS units_sold,
           SUM(ABS(forecast - actual)) FILTER (version = 'average') / SUM(actual) FILTER (version = 'average') AS average_wape,
           SUM(ABS(forecast - actual)) FILTER (version = 'locked') / SUM(actual) FILTER (version = 'locked') AS locked_wape,
           SUM(ABS(forecast - actual)) FILTER (version = 'matched') / SUM(actual) FILTER (version = 'matched') AS matched_wape,
           SUM(forecast - actual) FILTER (version = 'matched') / SUM(actual) FILTER (version = 'matched') AS matched_bias
    FROM planned WHERE speed = 'all' AND level IN ('One department in one store', 'One store') GROUP BY ALL
)
SELECT *, matched_wape - locked_wape AS change, RANK() OVER (PARTITION BY level ORDER BY matched_wape) AS place,
       units_sold / SUM(units_sold) OVER (PARTITION BY level) AS share_of_units
FROM wide ORDER BY level, store_id, department;

-- name: range
-- How often sales fell inside the locked model's likely range. The goal is 75% to 85%.
WITH sized AS (
    SELECT *, CASE WHEN locked <= 1 THEN '1. up to 1' WHEN locked <= 4 THEN '2. 1 to 4' WHEN locked <= 12 THEN '3. 4 to 12'
                   WHEN locked <= 40 THEN '4. 12 to 40' ELSE '5. over 40' END AS forecast_size FROM forecasts
)
SELECT CASE GROUPING(velocity, forecast_size) WHEN 3 THEN 'all' WHEN 1 THEN 'velocity' ELSE 'forecast size' END AS grouping,
       COALESCE(velocity, forecast_size, 'all') AS segment, COUNT(*) AS forecasts,
       AVG((actual BETWEEN low AND high)::INT) AS inside, AVG((actual < low)::INT) AS below, AVG((actual > high)::INT) AS above
FROM sized GROUP BY GROUPING SETS ((), (velocity), (forecast_size)) ORDER BY grouping, segment;
