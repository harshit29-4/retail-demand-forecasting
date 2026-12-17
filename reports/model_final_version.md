# The final model

Phase 10, updated on 17 December 2026 after a round of work to lower the error. The model is now frozen, which means nothing about it may change before the final test. The rules for every choice below were written down first, in [docs/phase10_rules.md](../docs/phase10_rules.md) and [docs/error_reduction_rules.md](../docs/error_reduction_rules.md). Scores cover weeks 242 to 265. The final test weeks (266 to 277) have not been used.

**Error** (WAPE) is the total forecast error as a share of units sold. **Bias** shows whether forecasts run too low (minus) or too high (plus) overall.

## Result

| Goal | Result | Met? |
| --- | --- | --- |
| Beat the 4-week average | 37.4% error against 43.1% | Yes |
| Total bias within 5% | -4.2% | Yes |
| The likely range holds 75% to 85% of results | 86.9% | No, the range is too cautious |

The final model is the average of 3 copies, each trained with a different random seed. Averaging lowered the error from 37.49% to 37.41%.

This replaces the version frozen on 16 December, which had 38.2% error. The new version also sees daily sales and nearby stores, and it trains more slowly. [forecast_error.md](forecast_error.md) explains where the remaining error comes from.

## No other method was better

![Error of each method against the final model](figures/model_comparison.png)

| Method | Compared on | Its error | Our model's error, same rows |
| --- | --- | --- | --- |
| 4-week average | All lines | 43.1% | 37.4% |
| Ridge regression | All lines | 40.5% | 37.4% |
| TSB | All lines | 45.6% | 37.4% |
| SBA (Syntetos-Boylan) | All lines | 50.3% | 37.4% |
| Croston | All lines | 50.8% | 37.4% |
| Exponential smoothing | Steady sellers | 35.2% | 31.8% |
| Random forest, sample | 1,000 lines | 40.8% | 38.0% |
| Seasonal ARIMA | 30 store and department totals | 7.4% | 7.0% |

Each method is compared on the same forecasts as our model. The random forest learned from only 1,000 product and store lines, because it is slow. LightGBM trained on those same lines had 39.6% error, so it still won. Croston, SBA and TSB are made for products that sell now and then. On slow sellers the best of them, TSB, had 66.0% error against 48.4% for our model.

Three settings were tried on 2 stores for the first version. None was better than it:

| Version | Error on 2 stores |
| --- | --- |
| All features, scaled | 38.34% |
| Scaled, Tweedie power 1.1 | 38.44% |
| Scaled, Tweedie power 1.4 | 38.37% |
| Scaled, smaller trees | 38.41% |

## The low forecasts could not be fixed safely

The model forecasts 4.2% too low overall, and 14.1% too low for slow sellers. We tried multiplying the forecasts by a correction, learned on some windows and scored on another.

| Correction | Error | Total bias | Average size of window bias | Same, learned from earlier weeks only (5 windows) |
| --- | --- | --- | --- | --- |
| By demand type | 37.68% | +0.0% | 2.3% | 2.9% |
| By weeks ahead | 37.66% | +0.0% | 2.3% | 2.9% |
| By weeks ahead and demand type | 37.68% | +0.0% | 2.3% | 2.8% |
| No correction | 37.41% | -4.2% | 4.5% | 4.1% |
| One factor | 37.65% | -0.0% | 2.3% | 2.9% |
| Slow sellers only (tried afterwards) | 37.49% | -3.4% | 3.9% | 3.6% |

- The corrections removed the total bias but raised the error by 0.2 to 0.3 points. The rule allowed 0.1.
- The bias is not steady. For slow sellers it moved between -27.9% and -9.4% from one window to the next, so a fixed correction is often wrong. Learned from earlier weeks only, as in real use, the corrections hardly helped.
- So the final model has no correction. People ordering stock should know that it leans low for slow sellers. The safety stock in Phase 12 has to cover that.

## The likely range

Each forecast comes with a low and a high point. They come from how far past results landed from similar forecasts. The aim is that 8 in 10 results fall between them.

**86.9% of results fell inside, more than the 75% to 85% we aimed for.** The main reason is that sales are whole units. If a forecast is 1 unit a week, the range is most often 0 to 3, and a result can't fall below 0. For larger forecasts the range works as planned:

| Forecast, units per week | Results inside the range | Below it | Above it | Forecasts |
| --- | --- | --- | --- | --- |
| under 1 | 91.9% | 0.0% | 8.1% | 36,737 |
| 1 to 4 | 92.1% | 0.0% | 7.9% | 93,260 |
| 4 to 12 | 85.0% | 6.5% | 8.5% | 129,669 |
| 12 to 40 | 81.8% | 8.9% | 9.3% | 66,436 |
| over 40 | 81.0% | 9.3% | 9.7% | 18,237 |

Of the 4 ways we tried to build the range, this one had the best score (0.1247 pinball loss, lower is better, against 0.1257 for the next one).

## Limits

- Choices were made on the same weeks that are scored here, so expect the final test to be slightly worse.
- The range assumes that future errors look like recent ones. A sudden change, such as CA_2's jump in sales, would break that.
- A range for one product and week can't be added up to get a range for several weeks. Phase 12 needs its own.
- The other methods ran with one sensible setting each. Our model had 27 versions tried, so it got more attention.
- We did not test models that learn the range directly, or matching product forecasts to store totals. Both are slow or heavy on memory.

Every number comes from `outputs/metrics/`: `model_comparison.csv`, `bias_correction.csv`, `slow_seller_bias.csv`, `range_methods.csv`, `range_segments.csv` and `experiments.csv`.
