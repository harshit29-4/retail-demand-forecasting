# Phase 10: rules written before running anything

16 December 2026. Written and committed before any Phase 10 score was seen. All scores use validation weeks 242 to 265. Weeks 266 to 277 stay unseen until Phase 11.

1. **Tuning.** 17 of the 20 allowed settings are used. The last 3 are: Tweedie power 1.1, Tweedie power 1.4, and smaller trees (63 leaves, at least 300 rows per leaf). They run on CA_1 and TX_2, origins 241 and 253. One replaces "All features, scaled" only if its WAPE is at least 0.1 points lower, because random seeds alone move the score by 0.06 points. A winner also has to beat the current version on all stores.
2. **Average of 3 seeds** (42, 1, 2) on all stores. Use it if its WAPE is not worse than one seed.
3. **Other models.** Ridge regression and the slow-seller methods (Croston, SBA, TSB) on all stores, random forest on a sample of lines, exponential smoothing on steady sellers, seasonal ARIMA on the 30 store-department totals. Each is compared on the same rows as LightGBM. If a slow-seller method beats LightGBM on slow sellers by at least 0.1 points of WAPE, and its bias is no larger, use it for them.
4. **Bias correction.** A factor is actual units divided by forecast units. Try none, one factor, one per demand type, one per horizon, and one per horizon and demand type. Fit each on the other 5 windows and score it on the window left out. Also fit on earlier windows only, as in real use. Choose the version with the smallest average size of window bias, as long as WAPE rises by no more than 0.1 points. If two are within 0.1 points of bias, take the simpler one.
5. **Likely range.** The 10%, 50% and 90% points come from past errors. Try groups by demand type, by forecast size, and by forecast size with how unsteady the line is, each per horizon, and a negative binomial curve. Fit on the other windows and score on the window left out. Choose by pinball loss (the standard score for such points). Pass mark: the 10% to 90% range holds 75% to 85% of results. Report it by store, horizon and demand type.
6. **Freeze.** Record the choice, reasons, factors and versions in a tracked file. Train on weeks up to 265 and save the models. Phase 11 refits with the same settings at origins 265, 269 and 273.

Reconciling store and department totals is optional, because of its memory use, and is skipped unless everything else is done.
