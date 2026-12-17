# Where the forecast error comes from

17 December 2026. Scores cover weeks 242 to 265. The final test weeks (266 to 277) have not been used. Error is WAPE: the total miss as a share of units sold.

**The short answer:** the model misses by 37.4% for one product in one store in one week, down from 38.2%. About half of that is ordinary luck in what customers buy. For the decisions made at higher levels, the same forecasts miss by 19.9% (a product across all stores), 7.0% (a department in one store) and 5.9% (a whole store).

## Error at the levels a business plans at

![Error by planning level](figures/error_by_level.png)

| What is forecast | Error, one week | 4-week average, one week | Error, 4-week total | 4-week average, 4-week total |
| --- | --- | --- | --- | --- |
| One product in one store | 37.4% | 43.1% | 27.2% | 33.2% |
| One product, all stores | 19.9% | 25.7% | 16.0% | 21.0% |
| One department in one store | 7.0% | 10.0% | 5.9% | 7.5% |
| One store | 5.9% | 8.2% | 5.0% | 6.1% |
| All food sales | 5.0% | 7.1% | 4.5% | 5.9% |

Adding up does not make the model better. Misses in both directions cancel out, so the question gets easier. Use the level that matches the decision: product and store for weekly orders, product for buying, department or store for budgets and staffing.

## Which products cause it

| Type of product | Error | Of which luck, at least | Share of all error | Share of units sold |
| --- | --- | --- | --- | --- |
| Steady (fewer than 1 in 10 weeks at zero) | 31.7% | 16.6% | 54.7% | 64.5% |
| In between | 47.2% | 22.6% | 38.0% | 30.1% |
| Slow (half the weeks or more at zero) | 50.8% | 25.3% | 7.3% | 5.4% |

| Units sold per week, recent average | Error | Of which luck, at least | Share of all error | Share of units sold |
| --- | --- | --- | --- | --- |
| under 1 | 84.1% | 54.7% | 2.7% | 1.2% |
| 1 to 5 | 58.3% | 40.7% | 16.2% | 10.4% |
| 5 to 10 | 44.1% | 28.5% | 17.9% | 15.2% |
| 10 to 25 | 37.3% | 19.8% | 24.9% | 25.0% |
| 25 to 50 | 33.6% | 13.6% | 15.7% | 17.5% |
| over 50 | 27.5% | 7.8% | 22.6% | 30.7% |

- **The smaller the seller, the larger the error.** If a product sells 3 a week, a miss of 1 is already 33%.
- **But most of the total error comes from steady sellers**, because they make up most of the units.
- **Luck** is the miss we would expect even if the model knew each product's true average and customers bought at random. It is an estimate. Real sales jump around more than this, so the part no model can remove is probably larger.

## High and low velocity

High velocity means at least 10 units a week in that store, on average over weeks 216 to 241. The groups were fixed before validation and never change.

| What is forecast | High velocity | 4-week average, high | Low velocity | 4-week average, low |
| --- | --- | --- | --- | --- |
| One product in one store | 32.6% | 38.5% | 48.8% | 54.2% |
| One product, all stores | 19.7% | 25.8% | 25.3% | 30.9% |
| One department in one store | 7.7% | 10.9% | 7.7% | 11.4% |
| One store | 6.2% | 8.8% | 6.5% | 9.7% |
| All food sales | 5.0% | 7.5% | 5.6% | 8.8% |

High-velocity lines are 30% of all lines and 70% of units. Targets by group: beat the 4-week average for one product in one store, and stay under 10% for department and store totals. Training a separate model for each group changed the error from 37.51% to 37.48% on 2 stores. We use one model for both, because the rule asked for a gain of 0.1 points.

## What we tried, to bring it down

Tested on 2 stores and 2 windows first. The rules were written before the tests ([docs/error_reduction_rules.md](../docs/error_reduction_rules.md)).

| Change | Error on 2 stores | Bias | Used? |
| --- | --- | --- | --- |
| Before | 38.4% | -5.8% |  |
| Add daily sales | 37.8% | -6.4% | Yes |
| Also add nearby stores | 37.8% | -6.3% | Yes |
| Slower, finer training | 38.2% | -6.2% | Yes |
| All three together | 37.5% | -6.4% | **Yes** |
| Aim at the typical miss, not the average | 38.5% | -8.9% | No, forecasts run too low |

On all 10 stores, the new version has 37.5% error, and the average of 3 copies has 37.41%. The version before had 38.23%.

What did not help:

- **Special methods for slow sellers.** The best one, TSB, had 66.0% error on slow sellers, against 48.4% for our model.
- **Mixing the model with other methods.** The best mix gained 0.00 points, below the 0.1 we asked for.
- **A model trained on 4-week totals.** It had 27.9% error on 2 stores, against 27.4% for the weekly forecasts added up.
- **A separate model for each velocity group.** The gain was 0.03 points on 2 stores, and slow sellers' forecasts ran lower.
- **Leaving out products that have stopped selling.** Lines with no sale in 13 weeks hold 2.5% of the error. Without them the figure would be 36.8%. We keep them in, because that only changes what is counted.

## How this compares

The M5 competition used the same Walmart data, with all product groups and daily forecasts. Its paper scores teams with a different measure (WRMSSE), so the numbers can't be set against our percentages. What can be compared is how much the winner improved on the best simple method at each level:

| Level | How much the winner cut the error of the best simple method |
| --- | --- |
| All sales | 53% |
| One store | 31% |
| One department in one store | 21% |
| One product, all stores | 5% |
| One product in one store | 3% |

So the best of thousands of teams gained very little for one product in one store, and a lot for totals. The authors put this down to randomness at the lowest level. Our gain at that level is 13%, but against a simpler method, with weekly sales and food only. It does not mean our model is better than theirs.

Source: Makridakis, Spiliotis and Assimakopoulos, [M5 accuracy competition: results, findings and conclusions](https://statmodeling.stat.columbia.edu/wp-content/uploads/2021/10/M5_accuracy_competition.pdf), tables 3 and B.

## Limits

- The new version was chosen on the weeks scored here, so expect the final test to be slightly worse.
- Sales are not demand. A product that was out of stock shows as zero.
- Every number comes from `outputs/metrics/`: `error_by_level.csv`, `error_sources.csv`, `experiments.csv`, `model_mixes.csv`, `four_week_total_test.csv`, `model_comparison.csv` and `m5_by_level.csv`.
