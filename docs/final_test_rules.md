# Final test rules, written before running it

17 December 2026. Harshit approved this plan before any forecast for weeks 266 to 277 was made or scored.

## Decided in advance

- **Matching totals is used for department and store numbers.** This was chosen on validation weeks, where department error went from 7.04% to 6.80% and store error from 5.78% to 5.60% (`outputs/metrics/matching_validation.csv`). The final test does not choose between versions. It shows how well each one does.
- **Product orders keep the locked model's own forecasts.** Matching also nudges product forecasts slightly, so product scores are shown for both versions.
- **Only the weighted least squares version was merged** from the branch `addon-empty-shelves-and-matching-totals`. Three other versions were tried there and are not used. The empty-shelf method did not pass and was not merged.
- **The locked model is unchanged** (`config/frozen_model.json`).

## How it runs

1. Origins 265, 269 and 273, each 1 to 4 weeks ahead. At each origin the locked model is refitted with the same settings on all weeks up to that origin, as it was in validation.
2. Matching totals learns its weights from errors in windows that are already over at that origin. So origin 269 may learn from weeks 266 to 269, as it would in real use.
3. All forecasts are saved and their fingerprints committed to Git before anything is scored.
4. `final_test.py score` runs once and refuses to run again. The scoring code was checked on validation weeks first.
5. Nothing is tuned, dropped or added to the forecasts after the scores are seen.

## What is reported

Locked model, locked model with matching totals, and the 4-week average, on the same rows. At product, department and store level, for all products and for high and low velocity apart. Velocity groups are the fixed ones from weeks 216 to 241. Error is WAPE for single weeks. Bias, units short and units over are shown next to it.

## Targets (from PLAN.md, unchanged)

| Target | Judged on |
| --- | --- |
| One product in one store: lower error than the 4-week average, in both velocity groups | Locked model |
| Department in one store, and one store: under 10% error | Matching totals. Locked model shown too |
| Total bias within 5% | Both versions |
| The likely range holds 75% to 85% of results. It held 86.9% in validation, so expect a miss | Locked model |

**Did matching totals help?** Yes if department or store error is lower than the locked model's, and error for one product in one store is no more than 0.1 points higher. The earlier gain was small, and this test has only 3 windows, so a small difference either way could be luck. If it did not help, the report says so. Any later switch must then be described as made after seeing the test.

## Already known about these weeks

Some early data checks (totals, lowest-sales days and price limits) covered all 277 weeks. No forecast or simulation has been scored on weeks 266 to 277.

## Added after the test

17 December 2026, after the scores were seen. Nothing above was changed.

- **Matching totals did not help**, by the rule above. Department error went from 5.73% to 5.97% and store error from 4.50% to 4.72%.
- **Harshit decided to drop it and use the locked model alone** for department and store numbers too. This choice was made after seeing the test, so any mention of the locked model's 5.7% and 4.5% must say so. The version chosen in advance scored 6.0% and 4.7%.
- The code stays in `matching.py`, so that the test can be repeated. Nothing else uses it.
