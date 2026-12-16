# First machine learning model

Phase 7. The model is LightGBM, which combines many small decision trees. It forecasts weekly units for each food product in each of the 10 stores, 1 to 4 weeks ahead. The scores cover weeks 242 to 265. The final test weeks (266 to 277) have not been used.

**Error** (WAPE) is the total forecast error as a share of units sold. **Bias** shows whether forecasts run too low (minus) or too high (plus) overall.

## Result

**The model's error is 38.4%, against 43.1% for the best simple method**, the average of the last 4 weeks. That is 11.1% less error. It was better in every store, every department, every 4-week window and at every distance ahead. It uses only facts known on the day of the forecast.

**It runs a little low.** Total bias is -3.8%, inside the 5% limit. For slow sellers it is -14.6%. Phase 10 will try to correct this.

![Error by weeks ahead and by store](figures/model_first_version.png)

| Weeks ahead | Error, 4-week average | Error, model | Bias, 4-week average | Bias, model |
| --- | --- | --- | --- | --- |
| 1 | 37.7% | 33.4% | -4.0% | -0.3% |
| 2 | 41.3% | 37.0% | -4.7% | -4.2% |
| 3 | 46.5% | 41.0% | +1.7% | -6.1% |
| 4 | 47.5% | 42.4% | +1.3% | -4.7% |

| Type of product | Error, 4-week average | Error, model | Bias, 4-week average | Bias, model |
| --- | --- | --- | --- | --- |
| Medium sellers | 56.5% | 49.2% | -1.2% | -3.3% |
| New products | 49.7% | 47.4% | -2.8% | +0.4% |
| Slow sellers | 55.1% | 50.2% | -17.6% | -14.6% |
| Steady sellers | 36.0% | 32.3% | -0.1% | -3.0% |

## What we tried

Versions were compared on 2 stores and 2 windows, so these numbers do not match the ones above.

| Version | Error | Bias | Bias, slow sellers |
| --- | --- | --- | --- |
| Early trial's features, with the future price | 39.0% | -7.1% | -23.4% |
| The same, with only today's price | 39.2% | -7.0% | -22.3% |
| Product ID removed | 38.9% | -6.2% | -14.9% |
| Calendar and price history added | 38.7% | -5.7% | -15.8% |
| Sudden changes of level added | 38.7% | -6.5% | -17.2% |
| Likely empty-shelf signals added | 38.7% | -7.1% | -16.6% |
| Each product measured against its own usual sales (**chosen**) | 38.3% | -6.4% | -16.7% |
| Likely empty-shelf weeks left out of training | 45.9% | +10.7% | +76.9% |

- **Knowing the future price barely matters.** It lowered the error by 0.2 points. The model does not use it.
- **Some differences are too small to trust.** Training the chosen version 3 times with different random seeds gave errors from 38.33% to 38.39%. The empty-shelf and change-of-level signals are within or close to that range. They stay in because they cost little. The change-of-level signals also kept store CA_2 less biased: -5.3% with them and -7.2% without.
- **Leaving likely empty-shelf weeks out of training made the score much worse**, because the model then expects sales in weeks that recorded none. In weeks that do not look like empty shelves, it did better: 32.3% error against 34.1%, and -3.0% bias against -10.6%. This comparison picks the weeks with hindsight and removes only weeks with no sales, which favours higher forecasts. Treat it as a hint. It may be a better guide for how much stock to order, so Phase 12 should test it.

## Limits

- The versions were chosen on the same weeks that are scored here, so expect the final test to be slightly worse.
- Two windows on their own are outside the 5% bias limit: the ones starting after week 241 (-6.3%) and week 261 (-6.8%).
- M5 has no stock records. "Likely empty shelf" is a guess from runs of zero sales.
- Sales are not demand: a product that was out of stock shows as zero.

Every number comes from `outputs/metrics/model_segments.csv`, `model_gap_check.csv` and `experiments.csv`.
