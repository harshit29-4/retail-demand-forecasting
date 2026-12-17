-- Phase 12: stock KPIs from the simulation. Every figure is simulated, and costs rest on the assumptions in config.yaml.
-- Inputs: `lines` (one row per run, line and period), `runs` (what each run was), `keys` (product, store, department, speed of each line),
--         `detail` (week by week, for the main runs), `rates` (low, base, high and worst cost assumptions).
-- Saved as outputs/metrics/stock_<name>.csv by stock.py. Money is at shelf price unless the column says otherwise.

-- setup: totals for fast sellers, slow sellers and all lines
CREATE OR REPLACE TABLE totals AS
SELECT l.run, l.period, COALESCE(k.velocity, 'all') AS speed, COUNT(*) AS lines, MAX(l.weeks) AS weeks,
       SUM(l.demand::DOUBLE) AS demand, SUM(l.lost::DOUBLE) AS lost, SUM(l.stock::DOUBLE) AS stock, SUM(l.short_weeks) AS short_weeks,
       SUM(l.orders) AS orders, SUM(l.excess::DOUBLE) AS excess, SUM(l.covered) AS covered, SUM(l.demand_value::DOUBLE) AS demand_value,
       SUM(l.lost_value::DOUBLE) AS lost_value, SUM(l.stock_value::DOUBLE) AS stock_value, SUM(l.promo_demand::DOUBLE) AS promo_demand,
       SUM(l.promo_lost::DOUBLE) AS promo_lost
FROM lines l JOIN keys k USING (line)
GROUP BY GROUPING SETS ((l.run, l.period, k.velocity), (l.run, l.period));

-- setup: one row of KPIs per run, period and speed. Costs use the base assumptions
CREATE OR REPLACE TABLE kpis AS
SELECT r.*, t.period, t.speed, t.lines, t.weeks, t.demand AS units_wanted, t.lost AS units_short,
       1 - t.lost / t.demand                                        AS demand_met,
       1 - t.short_weeks / (t.lines * t.weeks)                      AS weeks_without_stockout,
       t.covered / (t.lines * t.weeks)                              AS target_was_enough,
       t.stock / t.weeks                                            AS average_stock,
       t.stock / t.demand                                           AS weeks_of_stock,
       t.excess / t.stock                                           AS excess_share,
       t.orders / t.weeks                                           AS orders_per_week,
       t.stock_value / t.weeks                                      AS stock_at_price,
       t.stock_value / t.weeks * (1 - b.margin)                     AS stock_at_cost,
       t.stock_value * (1 - b.margin) * b.holding_rate / 52         AS holding_cost,
       t.lost_value                                                 AS short_at_price,
       t.lost_value * b.margin * b.lost_sale_multiple               AS margin_lost,
       t.demand_value,
       CASE WHEN t.promo_demand > 0 THEN 1 - t.promo_lost / t.promo_demand END AS demand_met_in_offer_weeks
FROM totals t JOIN runs r USING (run) CROSS JOIN (SELECT * FROM rates WHERE costs = 'base') b;

-- name: curves
-- Service against stock for every ordering rule. The "done when" table of Phase 12
SELECT * EXCLUDE (run, scenario, lead_time, case_pack, min_cases, demand_met_in_offer_weeks)
FROM kpis WHERE scenario = 'Base' ORDER BY period DESC, speed, rule, demand_met;

-- setup: each rule's curve cut into pieces between neighbouring settings
CREATE OR REPLACE TABLE pieces AS
SELECT scenario, rule, period, speed, demand_met AS met_from, stock_at_cost AS stock_from, weeks_of_stock AS weeks_from,
       LEAD(demand_met) OVER w AS met_to, LEAD(stock_at_cost) OVER w AS stock_to, LEAD(weeks_of_stock) OVER w AS weeks_to
FROM kpis WINDOW w AS (PARTITION BY scenario, rule, period, speed ORDER BY demand_met, stock_at_cost);

-- name: same_service
-- Stock each rule needs to meet the same share of demand. Blank rows are left out: the rule never reaches that level in the settings tried
WITH wanted AS (SELECT UNNEST([0.90, 0.95, 0.96, 0.97, 0.98, 0.99]) AS demand_met),
read AS (
    SELECT p.scenario, p.period, p.speed, w.demand_met, p.rule,
           p.stock_from + (p.stock_to - p.stock_from) * (w.demand_met - p.met_from) / NULLIF(p.met_to - p.met_from, 0) AS stock_at_cost,
           p.weeks_from + (p.weeks_to - p.weeks_from) * (w.demand_met - p.met_from) / NULLIF(p.met_to - p.met_from, 0) AS weeks_of_stock
    FROM pieces p JOIN wanted w ON w.demand_met >= p.met_from AND w.demand_met < p.met_to
)
SELECT r.*, 1 - m.stock_at_cost / r.stock_at_cost AS model_saves
FROM read r LEFT JOIN read m ON m.rule = 'Locked model' AND (m.scenario, m.period, m.speed, m.demand_met) = (r.scenario, r.period, r.speed, r.demand_met)
ORDER BY r.scenario, r.period DESC, r.speed, r.demand_met, r.stock_at_cost;

-- name: cost_of_service
-- What each step up in the service target costs and earns in a year, under each cost assumption
WITH priced AS (
    SELECT r.rule, r.service_target, t.period, t.speed, c.costs, t.demand, t.lost, c.holding_rate,
           t.lost / t.weeks * 52                                                AS short_per_year,
           t.stock_value / t.weeks * (1 - c.margin)                             AS stock_at_cost,
           t.stock_value / t.weeks * (1 - c.margin) * c.holding_rate            AS holding_per_year,
           t.lost_value / t.weeks * 52 * c.margin * c.lost_sale_multiple        AS margin_lost_per_year
    FROM totals t JOIN runs r USING (run) CROSS JOIN rates c
    WHERE r.scenario = 'Base' AND r.service_target >= 0.85 AND r.rule IN ('Locked model', '4-week average')
), steps AS (
    SELECT *, LAG(service_target) OVER w AS from_target, stock_at_cost - LAG(stock_at_cost) OVER w AS extra_stock_at_cost,
           holding_per_year - LAG(holding_per_year) OVER w AS extra_holding, LAG(short_per_year) OVER w - short_per_year AS extra_units_sold,
           LAG(margin_lost_per_year) OVER w - margin_lost_per_year AS extra_margin
    FROM priced WINDOW w AS (PARTITION BY rule, period, speed, costs ORDER BY service_target)
)
SELECT rule, period, speed, costs, from_target, service_target AS to_target, 1 - lost / demand AS demand_met, stock_at_cost, extra_stock_at_cost,
       extra_units_sold, extra_holding, extra_margin, extra_margin - extra_holding AS net_gain, extra_holding / NULLIF(extra_units_sold, 0) AS holding_per_extra_unit,
       extra_margin / NULLIF(extra_stock_at_cost, 0) AS break_even_holding_rate, extra_margin > extra_holding AS pays
FROM steps WHERE from_target IS NOT NULL ORDER BY rule DESC, period DESC, speed, costs, to_target;

-- name: slow_rules
-- Slow sellers: each simple setting against the locked model's stock at the same demand met
SELECT s.period, s.rule, s.setting, s.demand_met, s.weeks_without_stockout, s.weeks_of_stock, s.stock_at_cost, s.holding_cost, s.margin_lost,
       p.stock_from + (p.stock_to - p.stock_from) * (s.demand_met - p.met_from) / NULLIF(p.met_to - p.met_from, 0) AS model_stock_at_cost,
       1 - s.stock_at_cost / model_stock_at_cost AS rule_saves
FROM kpis s LEFT JOIN pieces p ON p.scenario = 'Base' AND p.rule = 'Locked model' AND p.period = s.period AND p.speed = 'low'
                              AND s.demand_met >= p.met_from AND s.demand_met < p.met_to
WHERE s.scenario = 'Base' AND s.speed = 'low' AND s.rule <> 'Locked model'
ORDER BY s.period DESC, s.rule, s.demand_met;

-- name: scenarios
-- Every scenario, with yearly costs under the low, base and high assumptions
SELECT k.scenario, k.rule, k.service_target, k.period, k.speed, k.lead_time, k.case_pack, k.min_cases, k.units_wanted, k.units_short, k.demand_met,
       k.weeks_without_stockout, k.weeks_of_stock, k.stock_at_cost, k.excess_share, k.orders_per_week, k.demand_met_in_offer_weeks,
       MAX(t.stock_value / t.weeks * (1 - c.margin) * c.holding_rate) FILTER (c.costs = 'low')          AS holding_low,
       MAX(t.stock_value / t.weeks * (1 - c.margin) * c.holding_rate) FILTER (c.costs = 'base')         AS holding_base,
       MAX(t.stock_value / t.weeks * (1 - c.margin) * c.holding_rate) FILTER (c.costs = 'high')         AS holding_high,
       MAX(t.lost_value / t.weeks * 52 * c.margin * c.lost_sale_multiple) FILTER (c.costs = 'low')      AS margin_lost_low,
       MAX(t.lost_value / t.weeks * 52 * c.margin * c.lost_sale_multiple) FILTER (c.costs = 'base')     AS margin_lost_base,
       MAX(t.lost_value / t.weeks * 52 * c.margin * c.lost_sale_multiple) FILTER (c.costs = 'high')     AS margin_lost_high
FROM kpis k JOIN totals t USING (run, period, speed) CROSS JOIN rates c
WHERE k.service_target IS NOT NULL AND k.rule IN ('Locked model', '4-week average')
GROUP BY ALL ORDER BY k.scenario, k.period DESC, k.speed, k.rule, k.service_target;

-- name: stores
-- Store and department scorecard at the 95% target, model against the 4-week average
WITH grouped AS (
    SELECT l.period, COALESCE(k.store_id, 'All stores') AS store_id, COALESCE(k.dept_id, 'All departments') AS dept_id, COALESCE(k.velocity, 'all') AS speed, r.rule,
           COUNT(*) AS lines, SUM(l.demand::DOUBLE) AS units_wanted, SUM(l.lost::DOUBLE) AS units_short, SUM(l.stock::DOUBLE) / SUM(l.demand::DOUBLE) AS weeks_of_stock,
           SUM(l.stock_value::DOUBLE) / MAX(l.weeks) * (1 - MAX(b.margin)) AS stock_at_cost, SUM(l.lost_value::DOUBLE) / MAX(l.weeks) * 52 * MAX(b.margin) AS margin_lost_per_year
    FROM lines l JOIN runs r USING (run) JOIN keys k USING (line) CROSS JOIN (SELECT * FROM rates WHERE costs = 'base') b
    WHERE r.scenario = 'Base' AND r.service_target = 0.95 AND r.rule IN ('Locked model', '4-week average')
    GROUP BY l.period, r.rule, CUBE (k.store_id, k.dept_id, k.velocity)
)
SELECT *, 1 - units_short / units_wanted AS demand_met,
       RANK() OVER (PARTITION BY period, rule, speed, store_id = 'All stores', dept_id = 'All departments' ORDER BY units_short / units_wanted DESC) AS worst_first
FROM grouped ORDER BY period DESC, speed, store_id, dept_id, rule;

-- name: weekly
-- Week by week, for the dashboard
SELECT r.rule, r.setting, d.week, k.store_id, k.velocity AS speed, SUM(d.demand::DOUBLE) AS units_wanted, SUM(d.lost::DOUBLE) AS units_short,
       SUM(d.on_hand::DOUBLE) AS units_in_stock, SUM(d.ordered::DOUBLE) AS units_ordered
FROM detail d JOIN runs r USING (run) JOIN keys k USING (line) GROUP BY ALL ORDER BY r.rule, r.setting, d.week, k.store_id, speed;

-- name: risk_lines
-- The 50 products most often short at the 95% target with the locked model, by margin lost over all scored weeks
WITH per_line AS (
    SELECT k.item_id, k.store_id, k.dept_id, k.velocity AS speed, SUM(l.weeks) AS weeks, SUM(l.demand::DOUBLE) AS units_wanted, SUM(l.lost::DOUBLE) AS units_short,
           SUM(l.short_weeks) AS short_weeks, SUM(l.stock::DOUBLE) / SUM(l.weeks) AS average_stock, SUM(l.lost_value::DOUBLE) * MAX(b.margin) AS margin_lost
    FROM lines l JOIN runs r USING (run) JOIN keys k USING (line) CROSS JOIN (SELECT * FROM rates WHERE costs = 'base') b
    WHERE r.scenario = 'Base' AND r.service_target = 0.95 AND r.rule = 'Locked model' GROUP BY ALL
)
SELECT ROW_NUMBER() OVER (ORDER BY margin_lost DESC, item_id, store_id) AS place, *, 1 - units_short / NULLIF(units_wanted, 0) AS demand_met,
       margin_lost / SUM(margin_lost) OVER () AS share_of_margin_lost,
       CASE WHEN short_weeks >= 4 THEN 'Short in 4 or more weeks: raise its target'
            ELSE 'Short in 1 to 3 weeks: review by hand, likely a one-off jump' END AS suggested_action
FROM per_line QUALIFY place <= 50 ORDER BY place;

-- name: concentration
-- How much of the shortage sits in the worst lines
WITH ranked AS (
    SELECT l.lost::DOUBLE AS lost, l.period, PERCENT_RANK() OVER (PARTITION BY l.period ORDER BY l.lost DESC, l.line) AS place
    FROM lines l JOIN runs r USING (run) WHERE r.scenario = 'Base' AND r.service_target = 0.95 AND r.rule = 'Locked model'
)
SELECT period, top, SUM(lost) FILTER (place <= top) / SUM(lost) AS share_of_units_short, COUNT(*) FILTER (lost = 0) / COUNT(*) AS lines_never_short
FROM ranked CROSS JOIN (SELECT UNNEST([0.01, 0.05, 0.10, 0.20]) AS top) GROUP BY period, top ORDER BY period DESC, top;
