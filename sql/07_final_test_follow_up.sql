-- Follow-up on the final test: what the misses are worth, how much possible empty shelves matter, and facts on the largest misses.
-- Inputs: `forecasts` (scored test forecasts), `weekly` (weeks 1 to 277), `rates` (low, base and high assumptions from config.yaml).
-- Saved as outputs/metrics/final_test_<name>.csv by final_followup.py. No forecast is changed here.

-- setup: one row per version
CREATE OR REPLACE TABLE priced AS
WITH versions AS (
    UNPIVOT (SELECT item_id, store_id, dept_id, velocity, origin, week, actual, locked, average FROM forecasts)
    ON locked, average INTO NAME version VALUE forecast
)
SELECT v.*, w.sell_price AS price, GREATEST(actual - forecast, 0) AS short, GREATEST(forecast - actual, 0) AS over
FROM versions v JOIN weekly w USING (item_id, store_id, week);

-- name: cost
-- Value at shelf price needs no assumption. The other columns do: a unit short loses its margin, a unit over is held one more week.
-- This prices the forecast miss itself. Safety stock would cover part of the units short, so it is not a forecast of real losses.
SELECT r.scenario, p.version, COALESCE(p.velocity, 'all') AS speed,
       SUM(p.actual * p.price) AS sales_value, SUM(p.short * p.price) AS short_at_price, SUM(p.over * p.price) AS over_at_price,
       SUM(p.short * p.price) * r.margin * r.lost_sale_multiple AS margin_at_risk,
       SUM(p.over * p.price) * (1 - r.margin) * r.holding_rate / 52 AS holding_cost
FROM priced p CROSS JOIN rates r
GROUP BY GROUPING SETS ((r.scenario, r.margin, r.lost_sale_multiple, r.holding_rate, p.version, p.velocity),
                        (r.scenario, r.margin, r.lost_sale_multiple, r.holding_rate, p.version))
ORDER BY scenario, speed, version;

-- name: without_empty
-- Error with and without weeks that look like an empty shelf: nothing sold, though the line sold 3 or more a week in the 13 weeks before.
-- The label uses hindsight, so the second number is not a score the model could claim.
WITH usual AS (
    SELECT o.origin, w.item_id, w.store_id, AVG(w.units_sold) AS last_13
    FROM (SELECT DISTINCT origin FROM forecasts) o JOIN weekly w ON w.week BETWEEN o.origin - 12 AND o.origin GROUP BY ALL
), labelled AS (
    SELECT p.*, p.actual = 0 AND u.last_13 >= 3 AS looks_empty FROM priced p JOIN usual u USING (origin, item_id, store_id)
)
SELECT version, COUNT(*) AS forecasts, COUNT(*) FILTER (looks_empty) AS look_empty, SUM(short + over) / SUM(actual) AS wape,
       SUM(short + over) FILTER (NOT looks_empty) / SUM(actual) AS wape_without, SUM(forecast - actual) / SUM(actual) AS bias,
       SUM(forecast - actual) FILTER (NOT looks_empty) / SUM(actual) AS bias_without
FROM labelled GROUP BY version ORDER BY version;

-- name: largest_misses
-- The 20 largest misses, with what the sales history and the other 9 stores show
WITH top AS (
    SELECT *, ABS(locked - actual) AS miss, ROW_NUMBER() OVER (ORDER BY ABS(locked - actual) DESC) AS place FROM forecasts QUALIFY place <= 20
)
SELECT t.place, t.item_id, t.store_id, t.week, t.horizon, t.locked AS forecast, t.low, t.high, t.actual, t.miss,
       AVG(w.units_sold) FILTER (w.store_id = t.store_id AND w.week BETWEEN t.origin - 3 AND t.origin)            AS last_4_weeks,
       COUNT(*) FILTER (w.store_id = t.store_id AND w.week BETWEEN t.origin - 12 AND t.origin AND w.units_sold = 0) AS zero_weeks_of_last_13,
       SUM(w.units_sold) FILTER (w.store_id <> t.store_id AND w.week BETWEEN t.origin - 3 AND t.origin) / 4        AS other_stores_before,
       SUM(w.units_sold) FILTER (w.store_id <> t.store_id AND w.week = t.week)                                     AS other_stores_that_week
FROM top t JOIN weekly w ON w.item_id = t.item_id AND w.week BETWEEN t.origin - 12 AND t.week
GROUP BY ALL ORDER BY t.place;
