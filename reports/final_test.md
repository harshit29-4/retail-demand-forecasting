# Final test results

17 December 2026. Weeks 266 to 277 (27 February to 20 May 2016), 172,440 forecasts. Scored once. The rules, including the decision to use matching totals, were committed before any of these weeks was forecast ([docs/final_test_rules.md](../docs/final_test_rules.md)), and the forecasts were locked before scoring.

**Error** (WAPE) is the total miss as a share of units sold. **Bias** shows whether forecasts run too low (minus) or too high (plus).

## The answer

- **The locked model passed.** It beat the 4-week average for products, departments and stores, and for fast and slow sellers.
- **Matching totals did not help.** It made department and store error slightly worse, in all 3 windows. The small gain in validation did not repeat.

| Target | Result | Met? |
| --- | --- | --- |
| Beat the 4-week average, one product in one store | 33.2% against 36.9% | Yes |
| Same, high velocity | 28.9% against 32.5% | Yes |
| Same, low velocity | 42.2% against 46.0% | Yes |
| One department in one store under 10% | 6.0% with matching totals, 5.7% without | Yes |
| One store under 10% | 4.7% with matching totals, 4.5% without | Yes |
| Total bias within 5% | -2.1% for both versions | Yes |
| The likely range holds 75% to 85% of results | 88.6% | **No** |
| Matching totals lowers department or store error | +0.23 and +0.21 points | **No** |

## Both versions side by side

![Error by level and velocity](figures/final_test_levels.png)

**All products**

| Level | 4-week average | Locked model | With matching totals | Change from matching, points |
| --- | --- | --- | --- | --- |
| One product in one store | 36.9% | 33.2% | 33.3% | +0.06 |
| One department in one store | 7.5% | 5.7% | 6.0% | +0.23 |
| One store | 6.3% | 4.5% | 4.7% | +0.21 |

**High velocity** (10 or more units a week, 67.7% of units)

| Level | 4-week average | Locked model | With matching totals | Change from matching, points |
| --- | --- | --- | --- | --- |
| One product in one store | 32.5% | 28.9% | 29.0% | +0.05 |
| One department in one store | 7.6% | 6.3% | 6.4% | +0.14 |
| One store | 6.1% | 4.7% | 4.8% | +0.14 |

**Low velocity**

| Level | 4-week average | Locked model | With matching totals | Change from matching, points |
| --- | --- | --- | --- | --- |
| One product in one store | 46.0% | 42.2% | 42.3% | +0.07 |
| One department in one store | 8.8% | 6.5% | 6.8% | +0.33 |
| One store | 7.8% | 5.6% | 5.9% | +0.30 |

## Why we say matching totals did not help

| Level | Weeks | 4-week average | Locked model | With matching totals |
| --- | --- | --- | --- | --- |
| One department in one store | 266 to 269 | 6.5% | 5.4% | 5.6% |
| One department in one store | 270 to 273 | 8.0% | 5.8% | 6.2% |
| One department in one store | 274 to 277 | 7.9% | 5.9% | 6.1% |
| One store | 266 to 269 | 5.2% | 4.4% | 4.6% |
| One store | 270 to 273 | 6.6% | 4.5% | 4.9% |
| One store | 274 to 277 | 7.0% | 4.6% | 4.6% |

- It was better in 10 of 30 departments and 1 of 10 stores.
- In validation it went from 7.04% to 6.80% for departments. Here it went from 5.73% to 5.97%.
- Both differences are small and rest on a few windows. The fair reading is that there is no reliable gain, not that the method is harmful.
- It was chosen before the test, so 6.0% and 4.7% are the official department and store results. Going back to the locked model alone would be a choice made after seeing the test, and must be described that way.

## Insights

**1. The forecast avoids 88,273 units of error** over 12 weeks compared with the 4-week average, or 9.9% of its misses. This counts units short and units over together, and is not a stock saving.

| Version | Units short | Units over | Bias |
| --- | --- | --- | --- |
| 4-week average | 467,754 | 420,587 | -2.0% |
| Locked model | 425,605 | 374,463 | -2.1% |
| With matching totals | 425,873 | 375,562 | -2.1% |

**2. For a 4-week total of a department or store, the simple average was better.** The model is ahead week by week and for single products, but not here. In validation the model was ahead on these totals too, so this can go either way. *So:* use the model for weekly planning and product orders, and show the 4-week average next to it for monthly budgets.

| Level | 4-week average | Locked model | With matching totals |
| --- | --- | --- | --- |
| One product in one store | 27.9% | 23.6% | 23.7% |
| One department in one store | 4.0% | 4.4% | 4.5% |
| One store | 3.0% | 3.6% | 3.7% |

**3. CA_2 is the store to watch.** The model had 9.2% error there against 7.1% for the simple average, the only store where it lost. It forecast 7.1% too low. Sales in this store jumped in 2015 (see [sales_patterns.md](sales_patterns.md)). *So:* check CA_2's totals by hand before using them.

| Store | Units sold | 4-week average | Locked model | With matching totals |
| --- | --- | --- | --- | --- |
| CA_3 | 336,536 | 3.2% | 3.2% | 3.2% |
| TX_2 | 224,301 | 3.9% | 3.4% | 3.8% |
| TX_1 | 177,539 | 4.9% | 3.4% | 3.4% |
| WI_3 | 245,159 | 8.7% | 3.5% | 3.7% |
| CA_1 | 258,304 | 4.6% | 3.7% | 3.8% |
| CA_4 | 147,807 | 4.8% | 3.7% | 4.1% |
| WI_1 | 227,229 | 4.2% | 3.9% | 4.1% |
| TX_3 | 215,269 | 5.1% | 4.1% | 4.0% |
| WI_2 | 332,458 | 13.5% | 6.1% | 6.5% |
| CA_2 | 244,074 | 7.1% | 9.2% | 10.0% |

**4. Small departments miss most.** The model lost to the simple average in 5 of 30 departments: CA_2 FOODS_1, CA_2 FOODS_2, CA_2 FOODS_3, CA_3 FOODS_1, TX_2 FOODS_3. The six with the highest error:

| Store | Department | 4-week average | Locked model | Share of units |
| --- | --- | --- | --- | --- |
| WI_3 | FOODS_1 | 18.4% | 15.3% | 1.0% |
| WI_2 | FOODS_1 | 16.1% | 14.2% | 1.4% |
| CA_3 | FOODS_1 | 12.6% | 12.6% | 1.5% |
| CA_4 | FOODS_1 | 13.5% | 12.5% | 0.8% |
| CA_2 | FOODS_2 | 10.1% | 12.4% | 1.8% |
| TX_3 | FOODS_1 | 11.1% | 10.8% | 1.0% |

**5. Unusual weeks still do much of the damage.** Ordinary weeks are 76.1% of forecasts and had 24.1% error. Weeks with no sales, which may be empty shelves, are 4.6% of forecasts and 6.3% of missed units. These labels use hindsight.

**6. Falling products are still forecast badly**, at 56.6% error and -17.4% bias, against 28.7% for stable ones. Together they sold more than forecast. *So:* don't cut orders for them on the forecast alone.

## Read this before quoting the numbers

- **These weeks were easier.** The model's product error fell from 37.4% in validation to 33.2%, but the 4-week average also fell, from 43.1% to 36.9%. Against that average, the model's error is 9.9% lower here and was 13.3% lower in validation. So the model did not improve.
- 12 weeks in spring say nothing about Christmas or Thanksgiving.
- The likely range is too wide, as it was in validation.
- Sales are not demand. A product that was out of stock shows as zero.
- Not done yet from Phase 11: the hand review of the 20 largest misses, errors turned into cost, and the notebook.

Every number comes from `outputs/metrics/final_test_*.csv`, made by [sql/06_final_test.sql](../sql/06_final_test.sql) and [sql/04_error_analysis.sql](../sql/04_error_analysis.sql). The product, department and store errors were recomputed from the raw daily file and agree.
