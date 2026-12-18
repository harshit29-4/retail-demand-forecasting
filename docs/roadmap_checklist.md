# Roadmap checklist

All 168 topics from the roadmap.sh [Data Analyst Project](https://roadmap.sh/ai/roadmap/data-analyst-project?fl=0) roadmap, with how this project covers each one. Phase numbers match [PLAN.md](../PLAN.md). Ticked topics have a working first version (168 of 168).

- *(adapted)*: the dataset has no direct field, so we derive or narrow it (10 topics).
- *(simulated or assumed)*: the result depends on assumptions in [assumptions.md](assumptions.md) (14 topics).

## Phase 1: Project Scope

### Business Problem

- [x] **Forecast weekly product demand:** Weekly units per product and store, 1 to 4 weeks ahead
- [x] **Minimize stockouts and overstock:** Measured in the Phase 12 simulation *(simulated or assumed)*
- [x] **Support replenishment planning:** Turn forecasts into order quantities
- [x] **Identify high-risk products:** Rank by forecast error, volatility and simulated stockouts
- [x] **Quantify inventory carrying costs:** Average simulated stock multiplied by an assumed holding rate *(simulated or assumed)*
- [x] **Define forecast decision users:** Planner, category manager, operations lead

### Project Boundaries

- [x] **Select a retail category:** FOODS
- [x] **Choose a store or region scope:** All 10 stores in 3 states
- [x] **Set a historical time window:** 277 complete weeks, 29 Jan 2011 to 20 May 2016
- [x] **Define a forecast horizon:** 4 weeks
- [x] **Specify forecast update frequency:** Weekly in the simulation, every 4 weeks in the accuracy backtest
- [x] **Exclude unavailable operational signals:** No stock, supplier, cost or footfall data

## Phase 2: Data Acquisition

### Data Sources

- [x] **Point-of-sale transactions:** M5 daily unit sales. These are daily totals, not receipts *(adapted)*
- [x] **Product catalog records:** Product, department and category IDs from the sales file
- [x] **Store attributes:** Store and state in `dim_store`, plus size derived from sales in `patterns_stores.csv` *(adapted)*
- [x] **Inventory snapshots:** Not in M5. Simulated in Phase 12 *(simulated or assumed)*
- [x] **Promotion calendars:** Not in M5. Taken from the companion dataset *(adapted)*
- [x] **Holiday calendars:** Event names and types in the M5 calendar

### Data Collection

- [x] **Locate public datasets:** M5 chosen. Alternatives are listed in data_sources.md
- [x] **Document data licenses:** CC BY 4.0 on the Zenodo copy
- [x] **Track source URLs:** Recorded in data_sources.md
- [x] **Record extraction dates:** Fill in on download
- [x] **Preserve raw source files:** data/raw is never edited
- [x] **Create dataset version records:** MD5, size and row counts per file

## Phase 3: Data Modeling

### Core Entities

- [x] **Products:** dim_product
- [x] **Stores:** dim_store
- [x] **Dates:** dim_date and dim_week
- [x] **Transactions:** fact_sales_daily
- [x] **Inventory positions:** sim_inventory *(simulated or assumed)*
- [x] **Promotions:** Offers in the companion study (`fresh.py`), plus `price_change` in the weekly M5 data *(adapted)*

### Data Relationships

- [x] **Define product keys:** item_id
- [x] **Define store keys:** store_id
- [x] **Standardize date keys:** date for days, wm_yr_wk for weeks
- [x] **Resolve duplicate records:** Enforce unique keys on every table
- [x] **Specify table grain:** One sentence per table in the data dictionary
- [x] **Document relationship cardinality:** One product, store or date to many fact rows

## Phase 4: Data Quality

### Quality Checks

- [x] **Detect missing dates:** Compare with an unbroken daily calendar
- [x] **Check duplicate transactions:** Count rows per product, store and day
- [x] **Validate quantity ranges:** No negative or fractional units. Review extremes
- [x] **Reconcile sales totals:** Long table equals raw wide file exactly
- [x] **Identify invalid product keys:** Every sale and price matches dim_product
- [x] **Flag inconsistent store records:** Each store has exactly one state

### Missing Data

- [x] **Measure missingness patterns:** Prices are missing only before a product's first week on sale. After it, none of the 3,109,939 rows lacks a price or a week
- [x] **Separate structural gaps:** Pre-launch and store closure, against real zeros
- [x] **Compare imputation strategies:** Companion data, where stockouts hide demand. M5 has no missing prices after launch
- [x] **Preserve missingness indicators:** Keep a price_was_missing flag
- [x] **Document imputation assumptions:** Record in assumptions.md
- [x] **Test sensitivity to imputation:** Stockout days kept against dropped in the companion data, and lost sales put back as a stock scenario in M5

## Phase 5: Data Preparation

### Cleaning Workflow

- [x] **Parse date and time fields:** Dates stored as a date type
- [x] **Normalize product identifiers:** Product and store are separate columns. All 1,437 product codes already had one format, so nothing was changed
- [x] **Standardize category labels:** FOODS_1, FOODS_2 and FOODS_3 are the only labels, so nothing was changed
- [x] **Correct documented data errors:** All 11 checks passed, so there was nothing to correct. Odd prices are flagged, not changed
- [x] **Remove confirmed duplicates:** 0 found, so none removed. The count is in the data quality report
- [x] **Maintain transformation logs:** Rows and units in and out of each step

### Analytical Dataset

- [x] **Aggregate demand by week:** Sum daily units by Walmart week
- [x] **Align products and stores:** Only product-store pairs that were on sale
- [x] **Fill required calendar periods:** Full week grid, with 0 for no sales
- [x] **Join promotion attributes:** Price-change fields for M5, real offer fields for the companion data
- [x] **Join holiday attributes:** Events and SNAP days per week
- [x] **Preserve target definitions:** units_sold is never filled, capped or smoothed

## Phase 6: Exploratory Analysis

### Demand Patterns

- [x] **Plot weekly sales trends:** Total, department and store lines
- [x] **Compare product demand levels:** Share of units from the top 10%, top 20% and bottom half of lines
- [x] **Measure zero-sales frequency:** Share of zero weeks per series
- [x] **Inspect seasonal patterns:** Month profile by department, with the range across years
- [x] **Identify intermittent demand:** Classify by demand interval and variability
- [x] **Examine store-level variation:** Level and mix per store

### Business Drivers

- [x] **Compare promoted and regular sales:** Companion data, same product, fully stocked days only
- [x] **Measure holiday effects:** Event weeks against nearby weeks
- [x] **Analyze price variation:** Frequency and size of price changes
- [x] **Inspect stockout periods:** Real stockout hours in the companion data. Possible stockouts in M5, with start, end, length and frequency *(adapted)*
- [x] **Compare product categories:** The 3 FOODS departments
- [x] **Test regional differences:** California, Texas, Wisconsin

## Phase 7: Feature Engineering

### Time Features

- [x] **Week of year:** From dim_week
- [x] **Month of year:** Month of the middle of the week
- [x] **Holiday proximity:** Flags for Christmas week and the weeks before Christmas and Easter, plus the number of events
- [x] **Days since launch:** Weeks since the first week with a price *(adapted)*
- [x] **Lagged demand:** 1, 2, 3, 4, 8, 13 and 52 weeks back from the origin
- [x] **Rolling demand summaries:** Mean, spread and zero share over 4, 13, 26 weeks

### Commercial Features

- [x] **Promotion indicators:** Price-change fields in M5, real flag in the companion data *(adapted)*
- [x] **Discount depth:** Gap to the 13-week high in M5, real discount in the companion data
- [x] **Regular price:** Highest price over the previous 13 weeks *(adapted)*
- [x] **Product category:** Department
- [x] **Store attributes:** Store, state and sales-based size
- [x] **Availability indicators:** On-sale flag and weeks since last sale *(adapted)*

## Phase 8: Forecast Design

### Forecast Definition

- [x] **Define target quantity:** Units sold per week
- [x] **Choose weekly aggregation:** Saturday to Friday
- [x] **Select forecast horizon:** 1 to 4 weeks, each scored separately
- [x] **Set forecast origin dates:** Weeks 241 to 261 for validation, 265 to 273 for test
- [x] **Define product-store unit:** item_id and store_id
- [x] **Prevent future information leakage:** Five rules in PLAN.md and `tests/test_leakage.py`

### Validation Strategy

- [x] **Use chronological splits:** Train, then validation, then test
- [x] **Create rolling forecast origins:** 6 validation and 3 test origins
- [x] **Reserve a final test period:** Last 12 weeks, scored once
- [x] **Match evaluation horizon:** Each window is 4 weeks, the same as the horizon
- [x] **Compare against seasonal baselines:** Same week last year in every results table
- [x] **Record split boundaries:** Stored in config.yaml

## Phase 9: Baseline Models

### Simple Forecasts

- [x] **Last observed week:** Repeat the origin week
- [x] **Recent moving average:** Mean of the last 4 weeks
- [x] **Seasonal naive forecast:** Same week 52 weeks earlier
- [x] **Category median forecast:** Department median within the store
- [x] **Store-product average:** Mean of all history up to the origin
- [x] **Zero-demand baseline:** Always zero, as a check on sparse items

### Baseline Evaluation

- [x] **Calculate mean absolute error:** MAE in units
- [x] **Calculate root mean squared error:** RMSE in units
- [x] **Calculate weighted absolute error:** WAPE, the main metric
- [x] **Measure forecast bias:** Total forecast minus actual, over actual
- [x] **Compare segment performance:** Department, store, horizon, demand type
- [x] **Document baseline limitations:** In `reports/one_store_report.md`

## Phase 10: Advanced Modeling

### Model Candidates

- [x] **Regularized regression:** Ridge
- [x] **Gradient-boosted trees:** LightGBM, the expected main candidate
- [x] **Random forest regression:** Sample of series
- [x] **Exponential smoothing:** Smooth series
- [x] **Seasonal autoregressive models:** Seasonal ARIMA on 30 department-store totals *(adapted)*
- [x] **Intermittent-demand methods:** Croston, SBA and TSB, against the zero-demand baseline

### Training Process

- [x] **Build reproducible pipelines:** One training script with fixed seeds
- [x] **Fit preprocessing on training data:** Refit at every origin
- [x] **Tune within chronological validation:** 6 validation windows only
- [x] **Track model configurations:** One row per run in experiments.csv
- [x] **Save fitted model artifacts:** models folder, named by run
- [x] **Record package versions:** Saved with each run

## Phase 11: Forecast Evaluation

### Error Analysis

- [x] **Compare errors by horizon:** Weeks 1, 2, 3 and 4
- [x] **Compare errors by product:** WAPE and volume together
- [x] **Compare errors by store:** 10 stores and 3 states
- [x] **Analyze underforecasting:** Units short, by segment
- [x] **Analyze overforecasting:** Units in excess, by segment
- [x] **Inspect extreme misses:** Review the 20 largest by hand

### Business Metrics

- [x] **Estimate stockout exposure:** Simulated lost units and percentage of demand unmet *(simulated or assumed)*
- [x] **Estimate excess inventory:** Simulated units above need *(simulated or assumed)*
- [x] **Calculate service-level impact:** Simulated fill rate *(simulated or assumed)*
- [x] **Quantify inventory cost:** Assumed holding and shortage costs *(simulated or assumed)*
- [x] **Compare planning scenarios:** Fixed rule, baseline, model
- [x] **State metric assumptions:** assumptions.md, repeated in the report

## Phase 12: Inventory Decisions

### Replenishment Logic

- [x] **Define lead-time assumptions:** 2 weeks, tested at 1 and 3 *(simulated or assumed)*
- [x] **Set safety-stock policies:** Each line's own spread of total forecast error over lead time plus review week, times a factor from past errors
- [x] **Calculate reorder points:** Expected need over lead time plus safety stock
- [x] **Model order constraints:** Weekly ordering and case packs *(simulated or assumed)*
- [x] **Account for minimum quantities:** Minimum order per product *(simulated or assumed)*
- [x] **Compare forecast-based policies:** Same weeks and same starting stock

### Scenario Analysis

- [x] **Simulate demand shocks:** Demand up and down 20% *(simulated or assumed)*
- [x] **Test promotion changes:** Apply the uplift range measured in the companion data *(simulated or assumed)*
- [x] **Vary lead times:** 1, 2 and 3 weeks *(simulated or assumed)*
- [x] **Adjust service-level targets:** 90%, 95% and 98%
- [x] **Compare policy outcomes:** Service level against inventory cost
- [x] **Report uncertainty ranges:** Low, middle and high for each result

## Phase 13: Communication

### Stakeholder Deliverables

- [x] **Write an executive summary:** One page
- [x] **Explain forecast limitations:** Sales are not demand, simulated stock, old data
- [x] **Present key business findings:** 5 to 8 findings from Phase 6
- [x] **Show representative forecast charts:** Good, typical and poor examples
- [x] **Recommend replenishment actions:** By product group, with the reason
- [x] **Separate evidence from assumptions:** A dedicated table in the report

### Visualization

- [x] **Plot actual and predicted demand:** Selected products and department totals
- [x] **Show forecast intervals:** 80% band
- [x] **Highlight promotion periods:** Price-change and event weeks in M5, promotions in the companion data
- [x] **Display error by segment:** Department, store, demand type
- [x] **Compare baseline and candidate:** WAPE side by side
- [x] **Annotate unusual demand events:** Holidays and possible stockouts

## Phase 14: Reproducibility

### Project Organization

- [x] **Separate raw and processed data:** data/raw, data/interim, data/processed
- [x] **Version analysis scripts:** Git, with a commit for each phase
- [x] **Store configuration settings:** config/config.yaml
- [x] **Document environment dependencies:** requirements.txt and a lock file
- [x] **Provide data dictionary:** docs/data_dictionary.md
- [x] **Include setup instructions:** README.md

### Quality Assurance

- [x] **Add transformation tests:** Totals, unique keys and leakage
- [x] **Validate forecast output ranges:** No negative, missing or extreme values. The forecast steps stop if one is missing or negative
- [x] **Re-run the full workflow:** One command, `python -m demand_forecast.rebuild`
- [x] **Check results from a clean setup:** New folder and new environment on 18 December. 104 result files matched, 2 differed only in row order or by $1 of rounding
- [x] **Review chart labels and units:** All 34 report charts checked on 18 December. Single products are shown as an index
- [x] **Archive final project artifacts:** Tagged version v1.0 with model settings, metrics and reports
