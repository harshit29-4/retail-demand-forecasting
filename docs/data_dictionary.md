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
| `stock_curves.csv` | Phase 12, simulated. Every ordering rule and setting, by period and speed. `demand_met` is units sold as a share of units wanted. `target_was_enough` is how often the target covered the weeks it was meant for |
| `stock_saving_range.csv`, `stock_same_service.csv` | Stock the model saves at the same demand met, with a range from resampling products, and the same for every scenario |
| `stock_cost_of_service.csv` | Cost and gain of each step up in the service target, for each cost assumption. `pays` says whether the step earns more than it costs |
| `stock_slow_rules.csv` | Simple rules for slow sellers against the model. `rule_saves` below 0 means the rule needs more stock |
| `stock_scenarios.csv` | Delivery time, case size, demand and offer scenarios, with low, base and high costs |
| `stock_stores.csv`, `stock_weekly.csv` | Results by store and department, and by week. For the dashboard |
| `stock_risk_lines.csv`, `stock_concentration.csv` | The 50 lines that lose the most margin, with a suggested action, and how few lines hold the shortages |
| `stock_lines_used.csv` | How many lines were simulated and left out |
| `kpi_*.csv` | Phase 13. KPIs behind the dashboard and the final report, defined in [kpi_definitions.md](kpi_definitions.md). `kpi_checks.csv` compares them with raw sales and earlier results |
| `inventory_*.csv` | First version, simple forecasts only. Simulation results by policy, setting and lead time |
| `inventory_segments_*.csv` | The same, split by type of product |
| `fresh_*.csv` | Promotion and stockout tables from `fresh.py`, companion data only. Effects are shares. Lost and sold units are in the publisher's scaled units |
| `experiments.csv` | One row per model version tried. `stage` is `screen` (2 stores, 2 windows) or `full` (all stores, 6 windows). Settings and package versions are in `details` and `versions` |
| `model_segments.csv` | Scores of the 3 fully tested versions and the 4-week average, overall and by segment |
| `model_gap_check.csv` | Scores with and without weeks that look like gaps. Uses hindsight, for judging only |
| `model_importance.csv` | Share of the error reduction credited to each feature, per week ahead, for the model trained at week 261 |
| `model_comparison.csv` | Each other method, and the final model on exactly the same forecasts. The store and department rows score totals |
| `bias_correction.csv` | Scores after each correction. `learned_from` is `others` (the other 5 windows) or `earlier` (earlier windows only, so origin 241 is not scored) |
| `slow_seller_bias.csv` | Final model's bias for slow sellers in each window |
| `range_methods.csv`, `range_segments.csv` | Share of results inside, below and above the likely range, its width as a share of units sold, and pinball loss. By method, and by segment for the chosen one |
| `error_by_level.csv` | Error of the same forecasts added up to each planning level, for one week and for 4-week totals |
| `error_by_velocity.csv` | The same, for high and low velocity apart |
| `error_segments.csv` | Error for each group, one grouping at a time. `luck_wape` is an estimate of the miss that chance alone would cause. `share_beyond_luck` is the group's share of the rest |
| `error_pairs.csv` | Error for two groupings at a time |
| `error_concentration.csv`, `error_top_lines.csv` | How much of the error the worst lines hold, and the 50 worst |
| `error_sources.csv` | Error by demand type, sales volume and dead lines, judged at each origin |
| `model_mixes.csv`, `four_week_total_test.csv`, `split_model_test.csv` | Ideas tested to lower the error: mixing methods, training on 4-week totals, one model per velocity group |
| `m5_by_level.csv` | Scores of the M5 winner and the best simple method, copied from the M5 paper. A different measure (WRMSSE) |
| `patterns_*.csv` | Sales pattern tables from `patterns.py`, training weeks only. Effects are shares, so 0.05 means 5% higher. `low` and `high` are 95% ranges |

## Model features (`src/demand_forecast/features.py`)

Built in memory for each origin (the last known week). Everything uses weeks up to the origin, except calendar facts, which are published in advance.

| Feature | Meaning |
|---|---|
| `dept`, `store`, `state` | Who the row belongs to. `item` exists but is not used by the chosen model |
| `age` | Weeks since the product went on sale in that store |
| `lag_1` to `lag_13`, `lag_52` | Units sold in earlier weeks. `lag_1` is the origin week. `lag_52` is the target week a year ago |
| `mean_*`, `std_*`, `zero_share_*` | Average, spread and share of zero weeks over the last 4, 13 or 26 weeks (`mean_52` too) |
| `clean_mean_*` | The same averages without weeks that look like gaps |
| `weeks_without_sale`, `level_before_gap` | Length of the current run of zero weeks, and average sales in the 13 weeks before it |
| `gap_share_26`, `other_stores_at_zero` | Share of the last 26 weeks inside a gap, and share of other stores where the product sold nothing in the origin week |
| `shift_line`, `shift_item`, `shift_store_dept` | Last 4 weeks against last 26, for the line, the product in all stores, and the store's department. `_13_52` compares 13 weeks with 52 |
| `item_mean_*`, `store_dept_mean_*` | Average weekly sales per line for the product in all stores, and for the store's department |
| `price`, `price_gap_to_high`, `price_vs_department` | Price in the origin week, how far it is below the 13-week high, and its ratio to the department's middle price in that store |
| `weeks_since_price_change`, `last_price_cut`, `last_price_rise` | When the price last moved, and by how much |
| `week_of_year`, `month`, `day_of_month`, `event_count` | Calendar of the target week |
| `christmas_week`, `week_before_christmas`, `week_before_easter` | Flags for the target week |
| `snap_days`, `snap_vs_last_4`, `snap_vs_last_week` | SNAP days in the target week, and the change from recent weeks |
| `season_last_year` | How much the department's sales in that state moved at this time last year |
| `scale` | Usual weekly sales of the line. The model learns sales relative to it |
| `day_1` to `day_7` | Units sold on each of the last 7 days, where `day_1` is the latest |
| `days_since_sale`, `zero_days_28` | Days since the last sale, and share of the last 28 days without a sale |
| `last_3_days_vs_usual`, `weekend_share` | Last 3 days against the same weekdays before, and share of sales on weekends |
| `state_mean_*`, `others_mean_*`, `others_shift` | Average sales of the product in other stores: same state, and all others. `others_shift` is their recent change |
| `target_price`, `target_price_change` | The target week's real price. Only for measuring what knowing it is worth |

A **gap** is a run of zero weeks that looks like missing stock: 2 or more weeks in which at least 5 units would normally have sold. It is a guess, because M5 has no stock records.

## Final forecasts (`final.forecast`, and `outputs/forecasts/final_validation.parquet`)

| Column | Meaning |
|---|---|
| `origin`, `horizon`, `week` | Last known week, weeks ahead, and the week being forecast |
| `demand_type` | steady, medium, slow or new, judged at each origin. Older tables judge it once, at origin 241, so their segment scores differ a little |
| `forecast` | Expected units, the average of 3 models |
| `low`, `middle`, `high` | 10%, 50% and 90% points, in whole units |
| `variation`, `unsteady` | Spread of the last 26 weeks over their average, and its group |
| `size` | Forecast size group |

`config/frozen_model.json` holds the frozen version: features, seeds, settings, package versions, correction and range tables.

## Simulated stock (`outputs/forecasts/sim_inventory.parquet`)

One row per run, line and week, for the main runs. `line` is the row number in `stock_keys.parquet`, counted from 0, which holds the product and store. `run` is the run number in `stock_runs.parquet`. `demand` is units wanted, `lost` is units short, `on_hand` is stock at the end of the week and `ordered` is units ordered that week, which arrive after the delivery time. Not in Git, and not real stock.
