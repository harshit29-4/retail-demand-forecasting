# Retail Demand Forecasting: project plan

Version 2, 16 December 2026. Version 1 was checked against published research and trial runs on the real data. [docs/research_findings.md](docs/research_findings.md) has the evidence, and section 8 lists what changed.

Based on the roadmap.sh [Data Analyst Project](https://roadmap.sh/ai/roadmap/data-analyst-project?fl=0) roadmap, which has 14 sections and 168 topics. Each section is one phase below. [docs/roadmap_checklist.md](docs/roadmap_checklist.md) lists every topic and how this project covers it.

## 1. What we are building

A weekly forecast of unit sales for each food product in each store, 1 to 4 weeks ahead, and a replenishment simulation that shows what the forecast is worth in stockouts avoided and inventory held.

The project answers four questions:

1. How many units of each product will each store sell in each of the next 4 weeks?
2. How much better is a trained model than a simple rule such as "same as last week"?
3. Which products are most at risk of running out or being overstocked?
4. How much stock should each store order, and what does a higher service level cost?

**This is a data analyst project.** The forecast is one part of it. The work a reader should remember is the analysis: clean data, SQL, findings, KPIs, a dashboard and a clear recommendation. The table shows where each piece is made.

| Data analyst deliverable | Where | State on 16 December 2026 |
|---|---|---|
| SQL data model and checks | Phases 3 to 5, `sql/`, `reports/data_quality_report.md` | Done |
| Exploratory analysis with findings | Phase 6, three notebooks, two reports, 15 findings | Done |
| Measuring forecast error for the business | Phases 9 to 11, `sql/04_error_analysis.sql`, `reports/error_analysis.md` | Done. Final test run on 17 December (`reports/final_test.md`, `notebooks/03_error_analysis.ipynb`) |
| SQL analysis and KPIs | Phase 13, `sql/05_kpis.sql`, `docs/kpi_definitions.md` | Done on 17 December. 18 of 18 checks pass |
| Stock decisions and scenarios | Phase 12, `sql/08_stock_kpis.sql`, `notebooks/04_inventory_scenarios.ipynb` | Done on 17 December, simulated (`reports/stock_simulation.md`) |
| Dashboard | Phase 13, `dashboard/index.html` | Done on 17 December. Opens with a double-click |
| Executive summary and story | Phase 13, `reports/executive_summary.md`, `reports/final_report.md` | Done on 17 December |

No more model work is planned after Phase 11.

**Who uses it:** a replenishment planner (weekly order quantities), a category manager (promotion and range decisions) and an operations lead (service level against inventory cost).

## 2. Decisions already made

These are my recommended defaults. The settings are stored in [config/config.yaml](config/config.yaml). Change them before Phase 5 if needed.

| Decision | Choice | Why |
|---|---|---|
| Main dataset | M5 (Walmart daily sales, 2011 to 2016) | The best free match found: over 5 years, 10 stores, prices and events. Already downloaded and checked |
| Companion dataset | FreshRetailNet-50K (90 days of fresh food sales in China) | Has the real promotion and stockout records that M5 lacks. Used for those two topics only |
| Category | FOODS, all 3 departments | High volume, with a mix of steady and intermittent products |
| Stores | All 10 (California, Texas, Wisconsin) | Allows store and regional comparison |
| Forecast unit | One product in one store in one week | The level at which orders are placed |
| Horizon | 1, 2, 3 and 4 weeks ahead | Covers a lead time of up to 3 weeks plus a 1-week review |
| Forecast update | Accuracy backtest: every 4 weeks. Inventory simulation: every week | Orders are placed weekly, so the simulation needs a fresh forecast each week |
| Week definition | Walmart week, Saturday to Friday (`wm_yr_wk`) | Prices in the data change on this week |
| Main metric | WAPE (total absolute error divided by total units), with a bias limit of ±5% | Easy to explain. WAPE alone can reward forecasts that are too low, so bias must pass as well |
| Tools | Python, DuckDB (SQL), scikit-learn, LightGBM, statsmodels | All free, and suitable for a laptop with 16 GB of memory |

### What the data cannot tell us

| Roadmap asks for | What M5 has | How we handle it |
|---|---|---|
| Inventory snapshots | Nothing | Simulate stock in Phase 12, and label every result as simulated |
| Stockout periods | Nothing. A zero can mean no demand or no stock | Log runs of zeros as *possible* stockouts. Use the companion dataset to see how well that kind of rule works |
| Promotion calendar | No promotion flag, and almost no short price cuts (0.6% of product-store weeks) | Study promotions in the companion dataset. In M5, study price changes only |
| Store attributes | Store ID and state only | Derive size and product mix from sales history |
| Costs and lead times | Nothing | Use stated assumptions and test a range ([docs/assumptions.md](docs/assumptions.md)) |

The model therefore forecasts **sales**, not true demand. Where a product was out of stock, real demand was higher than the data shows. This belongs in the final report.

## 3. How we will test the forecast

M5 covers 29 January 2011 to 22 May 2016. That is 277 complete weeks, plus 2 leftover days that we drop.

| Period | Weeks | Dates | Use |
|---|---|---|---|
| Training history | 1 to 241 | 29 Jan 2011 to 11 Sep 2015 | Fit models. The first 52 weeks mainly supply history for yearly features |
| Validation | 242 to 265 | 12 Sep 2015 to 26 Feb 2016 | 6 rolling windows of 4 weeks, used to choose features, settings and the model |
| Final test | 266 to 277 | 27 Feb 2016 to 20 May 2016 | 3 rolling windows of 4 weeks, scored once at the end |

- **Validation origins** (last week known when forecasting): 241, 245, 249, 253, 257, 261.
- **Test origins:** 265, 269, 273.
- At each origin the model is refitted on all weeks up to that origin.
- **Inventory simulation:** forecasts are refreshed every week, but the model is refitted only every 4 weeks. It runs over weeks 242 to 277, because 12 test weeks alone are too few once a 1 to 3 week lead time is taken out. Validation and test weeks are reported separately.

**Leakage rules**

1. A forecast *h* weeks ahead may only use sales from *h* or more weeks before the target week.
2. Rolling averages, encodings, scaling and imputation are calculated only from weeks up to the origin. For a one-week-ahead forecast of week *t*, lag 1 reads week *t-1*, and a rolling mean never includes week *t*.
3. Calendar events are known in advance, so they are allowed.
4. Future prices are allowed only under the assumption that prices are planned 4 weeks ahead. We also report a version without them.
5. Nobody looks at test scores until the model is frozen.

**Targets (proposed, not predictions)**

- The chosen model beats the best simple baseline on WAPE in validation and in the final test.
- Total bias is within ±5%.
- The 80% forecast interval contains the actual value 75% to 85% of the time.

Added on 17 December, because Harshit asked for an error below 10%:

- **Department and store totals: under 10% error.** This is where budgets and staffing are planned.
- **One product in one store: lower error than the 4-week average, in both velocity groups.** Under 10% is not realistic there for any method we know of. `reports/forecast_error.md` explains why.

High velocity means at least 10 units a week in that store over weeks 216 to 241. Every result shows both groups and the total.

If a target is missed, we report that. A simple baseline winning is a valid result.

**What to expect:** expect a useful gain, not a dramatic one. In the M5 competition, the top 50 teams beat the best standard benchmark by only about 3% on average at product and product-store level. In our trial, an untuned LightGBM scored 38.5% WAPE in validation against 43.2% for the 4-week average, which is about 11% less error. It was ahead in all 6 windows, but only just in the last one. It also forecast 4.5% too low overall and 19% too low for slow sellers, so bias needs as much work as accuracy.

## 4. Phases

Each phase ends with a check. Build a thin version first: run one store (CA_1) through Phases 3 to 12 with the 4-week average as the forecast. Then go back and deepen each phase for all 10 stores. This means there is always a working project, and problems between phases show up early.

### Phase 0: Setup (done)

- ~~Create a virtual environment, install the packages and lock their versions.~~ Done on Python 3.13.
- Start a Git repository and make the first commit. Raw data and models stay out of Git.
- **Done when:** the packages import, and the first commit exists.

### Phase 1: Project scope

- Confirm the decisions in section 2 and the assumptions file.
- Write a one-page problem statement: the users, the decision each one makes, and what is out of scope.
- **Output:** `docs/problem_statement.md`
- **Done when:** every forecast output has a named user and decision.

### Phase 2: Data acquisition (files downloaded and checked)

- ~~Download M5, check its MD5, unzip to `data/raw/m5/` and record row counts and checksums.~~ Done, see [docs/data_sources.md](docs/data_sources.md).
- ~~Download FreshRetailNet-50K to `data/raw/freshretailnet/` and check it.~~ Done.
- Write the download script, so that someone else can repeat both downloads.
- Never edit raw files, and never publish the M5 files. See the license note in the source record.
- **Output:** `src/demand_forecast/download.py`, `data/raw/`, and a completed source record
- **Done when:** the checksum matches and all expected files open.

### Phase 3: Data modeling

Build a small star schema in DuckDB.

| Table | One row per | Key | Source |
|---|---|---|---|
| `dim_product` | product | `item_id` | sales file |
| `dim_store` | store | `store_id` | sales file |
| `dim_date` | day | `date` | calendar |
| `dim_week` | Walmart week | `wm_yr_wk` | calendar |
| `fact_sales_daily` | product, store, day | `item_id, store_id, date` | sales file, reshaped from wide to long |
| `fact_price_weekly` | product, store, week | `item_id, store_id, wm_yr_wk` | price file |
| `fact_price_change` | product, store, week | same as price | derived in Phase 5 |
| `companion_daily` | product, store, day | `product_id, store_id, dt` | FreshRetailNet, kept separate |
| `sim_inventory` | product, store, week, policy | all four | simulated in Phase 12 |

- **Output:** `sql/01_dimensions.sql`, `sql/02_facts.sql`, `docs/data_dictionary.md`
- **Done when:** every key is unique, and every fact row matches a product, store and date.

### Phase 4: Data quality

- Check for missing dates, duplicate keys, negative or non-integer quantities, unknown keys, and stores that change state.
- Reconcile total units in the long table with the raw wide file. They must match exactly.
- Separate the types of gap: not yet launched (no price, zero sales), closed on Christmas Day, and a real zero-sales week.
- Log every run of zero sales: start, end, length, and how often it happens for each product and store. Split the runs into "sales came back" and "never came back" (probably discontinued).
- Review prices below $0.50 and prices far below a product's usual level. Some are as low as $0.01.
- Missing prices: the trial found none after a product's first week on sale, so nothing needs filling. To cover the roadmap topic, compare imputation methods on the companion data, where stockouts hide real demand.
- **Output:** `src/demand_forecast/quality.py`, `reports/data_quality_report.md`
- **Done when:** totals reconcile, and each issue has a decision: fix, flag or accept.

### Phase 5: Data preparation

- Filter to FOODS, parse dates and standardize IDs.
- Sum daily units to Walmart weeks, then drop the 2 leftover days.
- Start each product-store series at its first week with a price. Earlier zeros mean "not on sale".
- Build a complete week grid, so that a week with no sales appears as 0 and not as a missing row.
- Describe price with three features: price against its 13-week high, weeks since the last change, and size of that change. Do not call these promotions. In the trial, half of the price cuts found this way lasted 11 weeks or more, so many are lasting price changes.
- Join events and SNAP days per week. SNAP is the US food assistance program, and its days differ by state.
- Log the rows in and out of each step.
- **Output:** `src/demand_forecast/prepare.py`, `data/processed/weekly_sales.parquet`, `reports/transformation_log.csv`
- **Done when:** there is one row per product, store and active week, and units still match Phase 4 after the documented exclusions.

### Phase 6: Exploratory analysis

- **Demand patterns:** weekly trend, yearly seasonality, share of zero-sales weeks, and store differences. Classify each series as smooth, erratic, intermittent or lumpy.
- **Business drivers in M5:** event effects, price changes, SNAP weeks, department, state, and runs of zeros.
- **Business drivers in the companion data:** sales on promoted and regular days, effect of discount depth, and sales lost to stockouts. Compare only days that were fully in stock, because promotions can also cause stockouts.
- Use weeks 1 to 241 only, so that the validation and test periods stay unseen.
- Describe promotion and price effects as associations. This data cannot prove cause.
- **Output:** `notebooks/01_demand_patterns.ipynb`, `notebooks/02_business_drivers.ipynb`, `notebooks/02b_promotions_and_stockouts.ipynb`
- **Done when:** there are 5 to 8 written findings, each with a chart and a consequence for the model.

### Phase 7: Feature engineering

| Group | Features |
|---|---|
| Calendar | week of year, month, weeks to and since the nearest event, SNAP days in the week |
| Product age | weeks since first sale |
| Past sales | lags of 1, 2, 3, 4, 8, 13 and 52 weeks, always counted back from the origin |
| Rolling | mean, standard deviation and share of zeros over 4, 13 and 26 weeks |
| Price | 13-week high, gap to that high, weeks since last change, price relative to the department |
| Identity | product, department, store, state |
| Availability | weeks since the last sale, possible-stockout flag |

- **Output:** `src/demand_forecast/features.py`, `tests/test_leakage.py`
- **Done when:** the leakage test passes. It changes future sales and confirms that no feature moves.

### Phase 8: Forecast design

- Write the target, unit, horizon, origins and split boundaries into code that reads `config.yaml`.
- Build one backtest function that every model uses, so that all scores are comparable.
- **Output:** `src/demand_forecast/backtest.py`
- **Done when:** a dummy model runs through all 6 validation windows, and the printed dates match section 3.

### Phase 9: Baseline models

- Run six simple forecasts: last week, 4-week average, same week last year, department median, product-store average, and always zero.
- Score MAE, RMSE, WAPE and bias, overall and by department, store, horizon and demand type.
- **Output:** `src/demand_forecast/baselines.py`, `outputs/metrics/baselines.csv`
- **Done when:** the best baseline is named. This is the score to beat.

### Phase 10: Advanced modeling

Work from simple to complex, and stop adding complexity when validation stops improving.

| Order | Model | Where it runs |
|---|---|---|
| 1 | Ridge regression | All series |
| 2 | LightGBM with a Tweedie or Poisson objective | All series. Expected to be the main candidate |
| 3 | Random forest | Sample of series, because it is slow at this size |
| 4 | Exponential smoothing | Smooth series |
| 5 | Seasonal ARIMA | Department-store totals (30 series). Too slow and noisy per product |
| 6 | Croston, SBA and TSB | Intermittent series. SBA (Syntetos-Boylan) corrects Croston's tendency to forecast too high. TSB adapts when a product stops selling. Compare all three with the zero-demand baseline |

- When a model covers only some series, compare it with the others on those same series.
- Train LightGBM for the average (Tweedie or squared error), not for the median. A median forecast can score well on WAPE while running too low for ordering stock.
- Tune on the validation windows only. Log each run's settings, features, scores and package versions.
- **Keep tuning small.** One full LightGBM fit took about 90 seconds in the trial, and one setting needs 24 fits (6 windows, 4 horizons). Build the features once and save them, tune on 2 stores and 2 windows with at most 20 settings, then run only the best 3 in full.
- Add quantile models (10%, 50% and 90%) for forecast intervals.
- **Output:** `src/demand_forecast/train.py`, `models/`, `outputs/metrics/experiments.csv`
- **Done when:** one model is frozen, with a written reason for choosing it.

### Phase 11: Forecast evaluation

- Run the final test once.
- Report the error at every planning level: product in a store, product, department in a store, store, and total, for single weeks and 4-week totals.
- Break errors down by horizon, product, store, department and demand type. Separate under-forecasting from over-forecasting.
- Rerun the error analysis (`sql/04_error_analysis.sql`) on the test weeks, with the same groups: velocity, sales pattern, department, store, price, trend, SNAP, events and weeks ahead.
- Review the 20 largest misses by hand and note the likely cause of each.
- Check interval coverage.
- Translate errors into units short and units in excess, and then into cost under the stated assumptions.
- Report scores with and without weeks that look like stockouts.
- **Done on 17 December.** Matching totals was chosen before the test, did not help, and was dropped afterwards.
- **Output:** `notebooks/03_error_analysis.ipynb`, `outputs/metrics/final_test_*.csv`, `reports/final_test.md`
- **Done when:** we can say where the forecast should and should not be trusted.

### Phase 12: Inventory decisions

**Done on 17 December 2026.** Results are in [reports/stock_simulation.md](reports/stock_simulation.md). One difference from the steps below: safety stock uses a factor read from past errors and not a z-score. The rules are in [docs/stock_simulation_rules.md](docs/stock_simulation_rules.md).

- Simulate a weekly review. Each store orders up to a target level: expected demand over the lead time plus one review week, plus safety stock.
- Set safety stock as the service-level z-score times the standard deviation of the **total** forecast error over that whole period, for each product and store. Do not scale up a one-week error. In the trial, that shortcut kept 93.7% of weeks free of stockouts, against 96.3% for the total-error method, with a target of 95%.
- Report high and low velocity apart. For low velocity, compare the forecast with simple minimum stock rules, and recommend the one that costs less for the same service.
- For slow sellers, also try the 95th percentile of past errors. Both methods reached only about 92.6% in the trial, so report slow sellers separately.
- Do not add up weekly 95% forecasts to get a multi-week 95% level. That overstates the stock needed.
- Test the order timing with constant demand before using real data. My trial first had orders arriving one week early, which made every result look too good.
- Apply case-pack sizes and minimum order quantities.
- Compare three policies on the same weeks: a fixed rule, the best baseline forecast, and the chosen model.
- Run scenarios: demand up 20% and down 20%, a promotion with the uplift range measured in the companion data, lead times of 1, 2 and 3 weeks, and service levels of 90%, 95% and 98%.
- Report lost units, percentage of demand unmet, stockout weeks, average stock and holding cost, with ranges and not single figures.
- **Output:** `src/demand_forecast/inventory.py`, `notebooks/04_inventory_scenarios.ipynb`
- **Done when:** there is a service-level against inventory-cost curve for each policy.

The simulation treats recorded sales as true demand, so it is best used to compare policies. Its absolute cost figures are illustrative.

### Phase 13: Communication

- Write a one-page executive summary: the answer, the evidence, the recommended actions and the limits.
- Write a full report with a section that separates evidence from assumptions.
- Make the core charts: actual against forecast with intervals and price-change or event weeks marked, error by segment, baseline against model, and service level against cost.
- List the high-risk products with a suggested action for each.
- **KPIs in SQL** (`sql/05_kpis.sql`), each with a written definition and an owner in `docs/kpi_definitions.md`: units and sales value, growth against last year, share of sales by department and store, product-weeks with no sales, price changes, forecast error and bias by planning level, simulated demand not met, and weeks of stock held. Use window functions, common table expressions and joins on the star schema, and check the totals against Phase 4.
- **A dashboard, required.** Four pages: overview (KPIs and trend), sales insights (store, department, SNAP, events, prices), forecast (actual against forecast with the range, error by level and by group) and stock (service level against stock, list of products at risk). Filters for state, store, department and velocity. It reads small summary files and never the raw M5 data.
- **Tell one story:** what happened to sales, why, what will sell next, what to order, and what it is worth. Lead with the business answer. Keep the model to one section.
- **Output:** `sql/05_kpis.sql`, `docs/kpi_definitions.md`, `dashboard/`, `reports/executive_summary.md`, `reports/final_report.md`, `reports/figures/`
- **Done when:** someone outside the project can read the summary and state the recommendation, and can answer "which store and department need attention?" from the dashboard alone.

### Phase 14: Reproducibility

Work on this from Phase 0. The final pass is:

- Run every test, then run the whole pipeline with one command from a clean copy and a new environment.
- Confirm that the final metrics match the report.
- Check chart titles, labels and units, and check that forecasts are never negative or missing.
- Lock package versions, finish the README and data dictionary, and tag the release.
- **Output:** `run_pipeline.py`, `requirements.lock.txt`, a tagged version
- **Done when:** a clean run reproduces the reported numbers.

## 5. Milestones

| Milestone | Phases | What you can show |
|---|---|---|
| M1: Trusted data | 0 to 5 | Clean weekly dataset, data dictionary and quality report |
| M2: Insight | 6 | Findings with charts |
| M3: Score to beat | 7 to 9 | Working backtest and baseline results |
| M4: Final model | 10 to 11 | Frozen model, test result and error analysis |
| M5: Business value | 12 to 13 | Inventory scenarios, KPIs in SQL, dashboard, report and executive summary |
| M6: Portfolio-ready | 14 | Reproducible repository |

If the project needs to be cut short, M3 plus a short report is already a complete piece of analysis. The dashboard, KPIs and executive summary are not to be cut.

## 6. What could stop us, and the way around it

| Problem | How likely | What we do | Fallback |
|---|---|---|---|
| M5 has too few promotions to study | Confirmed | Use the companion data for promotions | dunnhumby Breakfast at the Frat, a 156-week promotion dataset |
| No inventory or stockout records in M5 | Confirmed | Simulate stock, and learn about stockouts from the companion data | Report M5 stockouts only as "possible" |
| Model runs take too long on this laptop | Confirmed for full tuning | Saved features, small tuning budget, one-store development | Use one model for all 4 horizons, or fewer stores |
| The model runs too low, above all for slow sellers | Seen in the trial | Track bias by segment, and correct it using validation data only | Hold extra safety stock for slow sellers. The 4-week average runs almost as low for them, so switching does not fix it |
| The accuracy gain is small in some periods | Seen in the last validation window | Report every window. Judge by stock results as well as accuracy | Recommend the simple forecast where the model does not help |
| Future information leaks into features | Common in this kind of project | Leakage test, and one shared backtest | Rebuild the features from the test |
| Better accuracy does not reduce stock cost | Possible, and seen in published work | Compare policies at the same service level | Report the trade-off curve |
| M5 license is questioned | Low for learning or a portfolio | Keep use non-commercial. Publish code and charts, not raw data | Link to the source for others to download |
| Data disappears or files get damaged | Low | Local copy with checksums. Kaggle is a second source | Download again and compare checksums |
| A package update breaks the code | Medium | Versions are locked in `requirements.lock.txt` | Rebuild the environment from that file |
| The project looks like many other M5 projects | High | Lead with the honest baseline comparison, the stock simulation and the two-dataset stockout study | None needed |
| Work stops partway | Possible | The thin version comes first, so every milestone can be shown alone | Stop at M3 and write it up |

**Go or no-go checks**

- **After the thin version:** does one store run from raw data to a stock result? If not, fix that before adding anything.
- **After Phase 9:** are the baseline scores close to the trial scores in the findings file? If they differ a lot, look for a bug.
- **After Phase 10:** does LightGBM beat the best baseline in most validation windows? If not, stop tuning and keep the baseline.

## 7. Next step

The one-store version is done, and the same code also runs for all 10 stores. Results are in [reports/one_store_report.md](reports/one_store_report.md). It covers Phases 0 to 5, 8 and 9, plus a first version of Phase 12 with simple forecasts.

1. Exploratory analysis of M5 (Phase 6).
2. Promotion and stockout study on the companion data (Phase 6).
3. Features and the LightGBM model (Phases 7 and 10).

## 8. What changed from version 1

| Change | Reason |
|---|---|
| Added a companion dataset for promotions and stockouts | M5 has almost no short price cuts, so the promotion work would have failed at Phase 6 |
| Dropped the rule "5% below the 13-week high is a promotion" | It mostly caught lasting price changes |
| Simulation now uses weekly forecasts over weeks 242 to 277 | Version 1 refreshed forecasts every 4 weeks, which would not cover weekly orders |
| Thin one-store version first | Finds problems between phases early |
| Set a tuning budget | Full tuning would take many hours |
| Added a bias limit next to WAPE | WAPE can reward forecasts that are too low |
| Safety stock uses total error over the lead time plus review week | The common shortcut missed the service target in the trial |
| Added SBA, lost units, percentage of demand unmet, and the log of zero runs | From the signed-in roadmap review |
| Added fallbacks and go or no-go checks | So that one problem cannot stop the project |
