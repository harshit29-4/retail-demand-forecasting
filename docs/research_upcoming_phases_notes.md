# Notes for Phases 7 to 14

Two parts: the guidance for Phase 7 with what we found when testing it, and the full research brief it came from. The brief was written from published sources and was not run on this project's data. Its claims about other people's work were not rechecked here.

## Phase 7 guidance and what testing showed

Scores are from 2 stores and 2 windows unless the row says otherwise. Sources: `outputs/metrics/experiments.csv`, `model_segments.csv` and `model_gap_check.csv`. Random seeds alone moved the error by 0.06 points.

| Guidance | What testing showed |
|---|---|
| Check for leakage first. The trial's gain may come from the future price | It did not. The future price was worth 0.2 points (39.0% against 39.2%). On all stores the model without it scored 38.4%, close to the trial's 38.5% |
| One model per week ahead | Done. The alternative (one model fed its own forecasts) was not tested |
| Leave suspected stockout weeks out of the averages | No clear gain. Signals added after the level shifts left the error at 38.7%. On all stores, with and without were 38.36% and 38.41% |
| Scale each product to its own level | The clearest gain of the added ideas: 38.7% to 38.3% |
| Signals for sudden level changes | No change in total error (38.36% with, 38.34% without, all stores). CA_2's bias was -5.3% with them and -7.2% without |
| No product ID | Confirmed. Removing it gave 38.9% against 39.2% |
| Weight recent weeks more | No gain (38.4% with a half-life of 52 weeks, 38.3% without) |
| From Phase 6b: leave gap weeks out of training | Much worse on recorded sales (45.9%, bias +10.7%). Better on weeks that do not look like gaps (32.3% against 34.1%), but that check uses hindsight and favours higher forecasts |

---

# Research brief: upcoming phases (7, 10, 11, 12, 13, 14)

16 December 2026. Research only, nothing here was run on the project data. Phase numbers follow PLAN.md. Sources are numbered at the end. Where a point is my own judgement rather than a source's finding, it says "my suggestion".

## What sets expectations for everything below

- **Gains at product-store level are small in the literature.** The M5 winner was 22% better than the exponential-smoothing benchmark overall, but only about 3% better at product-store level, and "similarly accurate" to Croston there. The top methods' gains "mainly refer to the top and middle parts of the hierarchies" [1]. Our trial's 38.5% vs 43.1% WAPE is already a bigger gap than that, so treat it with care until the leakage and price issues below are closed.
- **Value the model through the stock simulation, not WAPE alone.** In an M5 food study, the most accurate model by RMSE was not the cheapest in inventory cost, and rankings can shift with the shortage-to-holding cost ratio [9].

---

## Phase 7: features

**Do**
1. **One model per horizon (direct), not recursive.** Train 4 models, h = 1 to 4. For horizon h, every sales-based feature uses data at least h weeks before the target. Used by the 4th-place M5 entry and a top-3% solution [1][2]. It avoids feeding predictions back in, and it fits our leakage rule 1.
2. **Rolling stats at several levels**, not only product-store: product across all stores, and department-store. Long-term mean and variance plus 4/13/26-week means [2].
3. **Stockout-aware history.** Before computing lags and rolling means, set suspected stockout weeks to missing, so a run of zeros does not drag the average down. This "masking" plus per-series scaling mattered more than model choice in the VN2 winner (weekly retail data, 43% zero weeks) [3]. The suspected-stockout flag must be recomputed from history up to the origin (HANDOFF trap 2).
4. **Level-shift signals** (for CA_2's +81% jump): ratio of 4-week to 26-week mean at product-store and at store level, and a short slope. VN2 also gave recent data more weight, halving the weight of each older 53-week block [3]. My suggestion: try recency weights as one of the tuning settings, and always report CA_2 separately.
5. **Price features from the origin week only** (price, price vs 1 and 2 weeks earlier [2], price vs regular price). The trial used the target week's actual price. Keep that as a labelled "prices known 4 weeks ahead" variant, as PLAN.md already says.
6. **Save the feature table to Parquet once per origin.** Most of the 37 minutes is avoidable rebuilding.

**Avoid**
- **Product ID as a categorical.** It helps leaderboards but overfits and does not carry over to new products [3]. Use department, store and state. Test product ID only as one setting.
- **`zero_runs` columns** (look-ahead) and anything computed over the whole dataset.

**Leakage test (stronger version, my suggestion):** build features at an origin twice, once from the full data and once from data cut at the origin. They must match exactly. Then also scramble future sales and check nothing moves (the PLAN.md test).

---

## Phase 10: models

**Main model: LightGBM, Tweedie objective.** The winner and the 4th-place entry used Tweedie with no early stopping [1].
- Tune `tweedie_variance_power` between 1.1 and 1.5 inside the existing 20-setting cap (my suggestion for the range; 1.0 is Poisson, values near 2 suit continuous data).
- **Average a few variants.** The winner averaged 6 LightGBM models per series (global, per store, per department-store, recursive and direct) with equal weights, and combining was a key M5 finding [1]. A cheap version: average 3 seeds or 3 variance powers. Each extra model is about 90 seconds per fit.

**Fixing the negative bias** (trial: -4.5% overall, -18.8% for slow sellers):
1. Keep training for the mean (Tweedie), never the median. Already decided.
2. **Calibrate a multiplier on validation**, per horizon and demand class (my suggestion). The 2nd-place M5 entry tuned an asymmetric loss to control bias directly, and noted the best setting changed between periods [4], so check the multiplier is stable across the 6 windows before freezing it.
3. Anchoring to a more accurate store-department total forecast also worked in M5 (2nd and 5th place) [1][5].

**Slow and intermittent sellers.** Compare LightGBM with TSB and SBA on the same series. For series with over 95% zeros, a large retail study found simple benchmarks hard to beat [6]. Choosing TSB for those series is an acceptable outcome.

**Hierarchy and reconciliation** (store-department totals, 30 series).
- **Default: bottom-up.** Sum product forecasts and report the store and department accuracy too.
- **Do not put aggregate rows into the same tree model.** Trees cannot predict above their largest training value, so a product-level LightGBM asked for a total under-predicts massively. On M5 the error was over 99% [5]. Per-series scaling fixes it if aggregates are ever needed [5].
- **MinT reconciliation (optional).** FPP recommends `mint_shrink` when there are many bottom series, available in Nixtla's `hierarchicalforecast` [7]. Use `nonnegative=True` so no forecast goes below zero [8]. With 14,370 bottom series, its covariance matrix is about 14k by 14k (about 1.6 GB), so it is heavy for a laptop. Cut this first if time is short (my judgement).

**Forecast intervals (10%, 50%, 90%).** Three options, cheapest first:
1. **Empirical residual quantiles** (split-conformal style) from the validation windows, by horizon and demand class. Cheap, and they keep the point model. Their weakness is that coverage breaks when the data shifts. Use the most recent windows and check CA_2 [10].
2. **Parametric:** Poisson or negative binomial around the mean, with spread estimated from recent residuals. This was competitive on M5 and up to about 1,900 times cheaper than direct quantile models. Negative binomial beat Poisson where demand was over-dispersed [6].
3. **LightGBM quantile objective:** one model per quantile per horizon, so 12 models. It was the M5 Uncertainty winner's family [11], but it costs about 3 times the training time.

My recommendation is option 1, plus option 2 for slow sellers. Report coverage per segment against the 75 to 85% target. For count data, add pinball loss and a randomized PIT histogram, which suit low counts better than point measures [12].

**Tuning safeguard.** Tuning on 2 stores and 2 windows can pick settings that do not generalize. Re-score the best 3 on all 6 windows before choosing, as PLAN.md says. Top M5 methods did not keep their ranking across periods [research_findings.md ref 2].

---

## Phase 11: final test

1. **Write the analysis plan before running.** List the tables, segments and pass/fail targets in the notebook header, then run once. Record the Git commit and package versions in `final_test.csv`.
2. **Refit at origins 265, 269 and 273** with the frozen settings, and score the 4-week average on exactly the same rows.
3. **Show uncertainty in the comparison** (my suggestion). Bootstrap over series for a range on the WAPE difference, and give per-window wins and losses. With only 3 windows, avoid claiming significance.
4. **Split under- and over-forecast units**, and separate bias from spread for each segment.
5. **Interval coverage** by horizon and demand class.
6. **The 20 largest misses:** label each as a possible stockout, an event, a new product, a level shift or unknown.

---

## Phase 12: stock simulation (replacing the z-score shortcut)

**Why replace it.** The normal z-score assumes errors are normal and independent. Studies find this understates safety stock. At short lead times the main problem is non-normal errors, and kernel or empirical quantiles work best. At longer lead times, errors that are related over time dominate [13]. Our lead time plus review period is 2 to 4 weeks, so it is in the short range.

**Recommended method**
1. **Order-up-to level = the q-quantile of total demand over lead time plus review**, taken directly from the empirical distribution of *cumulative* backtest errors at that horizon (forecast for those weeks plus error quantile). Do not add up weekly quantiles: the quantile of a sum is not the sum of quantiles. Our earlier trial already showed the total-error method beats the one-week method.
2. **Pick the target from costs:** service target q = shortage cost / (shortage cost + holding cost). VN2 used a 1.0 : 0.2 ratio, so q is about 0.83, and simple, explicit policies were enough to win [3]. Test several cost ratios, because rankings can change [9].
3. **Slow sellers:** use sampled demand paths (bootstrap residual blocks, or negative binomial draws) instead of a quantile from very few non-zero weeks. VN2's author also recommends empirical or probabilistic quantiles over the normal factor for intermittent demand [3].

**Simulation hygiene**
- Lost sales, not backorders, for grocery (my judgement). Report **fill rate** (share of units met) as the main service measure, and cycle service (weeks without a stockout) second. Cycle service looks good for slow sellers that sell nothing most weeks.
- Report results with and without case-pack rounding (HANDOFF trap 9), and keep the order-timing test.
- Use the same demand paths and random seeds for every policy, so differences come from the policy.
- Sales are not demand. Add a sensitivity case where suspected-stockout weeks get extra demand, using FreshRetailNet's finding that most zero days were empty shelves. Label it as an assumption.
- Policies to compare: fixed weeks of cover; 4-week average plus empirical safety stock; model plus empirical safety stock; model plus its own quantiles.

---

## Phase 13: report and dashboard

**Tool choice**

| Tool | Cost to share publicly | Fit |
|---|---|---|
| **Streamlit Community Cloud** (recommended) | Free. About 2.7 GB memory at most, sleeps after 12 hours without visits [14] | Same Python code, can show the store/product picker and stock scenarios |
| Tableau Public | Free, but everything published is public | Good if targeting BI analyst roles. Data is uploaded as an extract |
| Power BI | Free licence cannot "publish to web" or share. Needs Pro [15] | Good locally, weak for a public portfolio link |

Feed the dashboard pre-aggregated Parquet files (forecasts, intervals, simulation results), not the 14,370-series raw data, to stay inside the memory limit.

**Data licence check needed.** The Zenodo copy of M5 is CC BY 4.0, which allows redistribution with attribution [16]. HANDOFF.md says Kaggle's rules limit M5 to non-commercial use. Keep the conservative rule (no raw files published, aggregates and forecasts only, with attribution) until this is settled.

**Write-up structure** (my suggestion): the business question, then the answer in one line (for example "the model cuts simulated stock by X at the same fill rate"), then the data limits (sales are not demand, simulated stock), the approach, results against the baseline by segment, what did not work, and how to reproduce. Lead with the stock result, not WAPE. Keep "simulated" next to every cost figure.

---

## Phase 14: reproducibility

- Fix `seed`, set `deterministic=True` and fix `num_threads` in LightGBM. Otherwise reruns differ slightly and the "metrics match the report" check can fail.
- Lock versions in `requirements.lock.txt` and record them in each experiment row.
- The clean-copy rebuild should regenerate every number in the report from `outputs/metrics/`. Add a test that compares the two.

---

## Sources

1. Makridakis, Spiliotis, Assimakopoulos, "M5 accuracy competition: results, findings and conclusions", IJF 2022. [PDF](https://statmodeling.stat.columbia.edu/wp-content/uploads/2021/10/M5_accuracy_competition.pdf)
2. btrotta, top-3% M5 solution (direct per-horizon LightGBM). [GitHub](https://github.com/btrotta/kaggle-m5)
3. VN2 winner report: stockout-aware features, dynamic scaling and cost-aware ordering (weekly retail). [arXiv 2601.18919](https://arxiv.org/pdf/2601.18919)
4. Anderer and Li, "Hierarchical forecasting with a top-down alignment of independent level forecasts" (M5 2nd place). [arXiv 2103.08250](https://arxiv.org/pdf/2103.08250)
5. "Global tree forecasters collapse at the hierarchical aggregate", 2026. [arXiv 2609.27912](https://arxiv.org/pdf/2609.27912)
6. Long et al., "Scalable probabilistic forecasting in retail with gradient boosted trees". [arXiv 2311.00993](https://arxiv.org/pdf/2311.00993)
7. Hyndman and Athanasopoulos, *Forecasting: Principles and Practice (Python edition)*, chapter 11. [otexts](https://otexts.com/fpppy/11-hierarchical-forecasting.html)
8. Nixtla `hierarchicalforecast`, non-negative reconciliation. [Docs](https://nixtlaverse.nixtla.io/hierarchicalforecast/examples/nonnegativereconciliation.html.md)
9. "Beyond accuracy: evaluating forecasting models by multi-echelon inventory cost" (M5 CA_FOODS_1). [arXiv 2603.16815](https://arxiv.org/pdf/2603.16815)
10. "A gentle introduction to conformal time series forecasting". [arXiv 2511.13608](https://arxiv.org/html/2511.13608v1)
11. Makridakis, Petropoulos, Spiliotis, introduction to the M5 special issue, IJF 2022. [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC9232271)
12. Kolassa, "Evaluating predictive count data distributions in retail sales forecasting", IJF 2016. [Lancaster](https://eprints.lancs.ac.uk/id/eprint/134005)
13. Trapero, Cardós, Kourentzes, "Empirical safety stock estimation based on kernel and GARCH models", Omega 2019. [Lancaster](https://eprints.lancs.ac.uk/id/eprint/125041)
14. Streamlit Community Cloud limits. [Docs](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app)
15. Power BI free-user features. [Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/fundamentals/end-user-features)
16. M5 dataset on Zenodo, CC BY 4.0. [Zenodo](https://zenodo.org/records/12636070)
17. Intermittent demand, local vs global models (TiDE best, LightGBM Tweedie failed numerically on daily M5). Background only. [arXiv 2601.14031](https://arxiv.org/html/2601.14031)
