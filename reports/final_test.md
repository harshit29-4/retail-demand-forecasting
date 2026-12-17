# Final test results

17 December 2026. Weeks 266 to 277 (27 February to 20 May 2016), 172,440 forecasts. Scored once. The rules, including the decision to use matching totals, were committed before any of these weeks was forecast ([docs/final_test_rules.md](../docs/final_test_rules.md)), and the forecasts were locked before scoring.

**Error** (WAPE) is the total miss as a share of units sold. **Bias** shows whether forecasts run too low (minus) or too high (plus).

## The answer

- **The locked model passed.** It beat the 4-week average for products, departments and stores, and for fast and slow sellers.
- **Matching totals did not help.** It made department and store error slightly worse, in all 3 windows. The small gain in validation did not repeat.
- **From now on we use the locked model alone.** Harshit decided this on 17 December, **after seeing the test**. The version chosen before the test was matching totals, so its results stay in every table here.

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
- It was chosen before the test, so 6.0% and 4.7% are the department and store results of the version chosen in advance. The locked model's 5.7% and 4.5% belong to a version picked afterwards, so always say so when quoting them. The difference is small, and product results are not affected.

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

**7. Most of the largest misses were products stopping or returning.** We looked at the 20 largest by hand. In 10 the product came back after weeks at or near zero, in 4 it stopped selling for 2 weeks, and in 6 sales jumped while it was on sale. In 12 of the 20, the same thing happened in every store, or in every Wisconsin store, in the same weeks. That points to a decision or supply problem above store level, though M5 does not record the reason. *So:* ask buyers for a weekly list of products being paused and brought back, and overrule the forecast for those. Sales history alone gave little or no warning of them.

![Four of the largest misses](figures/final_test_largest_misses.png)

| Product | Store | Week | Forecast | Sold | What happened | Where |
| --- | --- | --- | --- | --- | --- | --- |
| FOODS_2_360 | WI_2 | 267 | 13 | 596 | Came back after weeks at or near zero | Every store |
| FOODS_3_120 | CA_3 | 267 | 519 | 1 | Stopped selling for 2 weeks | Every store |
| FOODS_3_120 | CA_3 | 266 | 383 | 0 | Stopped selling for 2 weeks | Every store |
| FOODS_3_382 | CA_3 | 268 | 10 | 382 | Sudden jump while on sale |  |
| FOODS_3_382 | CA_3 | 267 | 12 | 352 | Sudden jump while on sale |  |
| FOODS_2_360 | WI_2 | 268 | 16 | 351 | Came back after weeks at or near zero | Every store |
| FOODS_3_444 | WI_2 | 277 | 2 | 332 | Came back after weeks at or near zero | Every store |
| FOODS_3_362 | CA_3 | 267 | 32 | 359 | Came back after weeks at or near zero | Every store |
| FOODS_3_444 | WI_2 | 276 | 1 | 327 | Came back after weeks at or near zero | Every store |
| FOODS_3_498 | WI_2 | 276 | 124 | 446 | Sudden jump while on sale |  |
| FOODS_2_360 | WI_2 | 272 | 368 | 690 | Sudden jump while on sale |  |
| FOODS_1_004 | WI_2 | 275 | 3 | 312 | Came back after weeks at or near zero | Every store |
| FOODS_3_007 | WI_2 | 272 | 60 | 354 | Came back after weeks at or near zero | This store only |
| FOODS_3_120 | CA_1 | 267 | 285 | 0 | Stopped selling for 2 weeks | Every store |
| FOODS_3_811 | WI_2 | 272 | 145 | 423 | Sudden jump while on sale |  |
| FOODS_2_360 | WI_2 | 269 | 21 | 297 | Came back after weeks at or near zero | Every store |
| FOODS_3_233 | CA_3 | 267 | 18 | 284 | Came back after weeks at or near zero | Every store |
| FOODS_3_007 | WI_2 | 271 | 41 | 294 | Came back after weeks at or near zero | This store only |
| FOODS_3_282 | CA_3 | 268 | 251 | 503 | Sudden jump while on sale |  |
| FOODS_3_587 | WI_3 | 267 | 252 | 0 | Stopped selling for 2 weeks | All 3 Wisconsin stores |

**8. Weeks that look like empty shelves explain little of the error.** Without them, error would be 31.1% instead of 33.2%, and the simple average would also improve, to 34.5%. But bias would be -4.2% instead of -2.1%. *So:* the forecast runs lower than it looks when products are on the shelf. Safety stock has to cover that.

## What the misses are worth

Total sales in these 12 weeks were $6,434,220.

|  | 4-week average | Locked model | Locked model, low to high |
| --- | --- | --- | --- |
| Units short, at shelf price | $1,289,086 | $1,169,398 | no assumption needed |
| Units over, at shelf price | $1,153,000 | $1,021,607 | no assumption needed |
| Margin at risk from units short | $386,726 | $350,819 | $233,880 to $935,519 |
| Holding units over for one more week | $3,880 | $3,438 | $2,358 to $4,126 |

- **The model puts $35,906 less margin at risk than the 4-week average** over 12 weeks in 10 stores ($23,938 to $95,750 across the assumptions).
- **Units short cost far more than units over** under these assumptions, so leaning low is the expensive side. Spoilage is not included, so units over are too cheap here for fresh food.
- **These are not predicted losses.** They price the forecast miss itself. Safety stock would cover part of the units short. The stock simulation will test that.
- Margin (30% of price, tested from 20% to 40%), the cost of a lost sale (1 to 2 times margin) and holding cost (25% a year, tested from 15% to 35%) are our placeholders, not data ([docs/assumptions.md](../docs/assumptions.md)).

## Where to trust the forecast

| Use it | Check it by hand |
| --- | --- |
| Weekly orders for fast sellers and for products with stable sales | Products just paused or brought back |
| Weekly department and store totals, except CA_2 | CA_2, and the small FOODS_1 departments |
| | 4-week department and store totals: compare with the 4-week average |
| | Slow and falling products: treat the forecast as a low estimate |

## Read this before quoting the numbers

- **These weeks were easier.** The model's product error fell from 37.4% in validation to 33.2%, but the 4-week average also fell, from 43.1% to 36.9%. Against that average, the model's error is 9.9% lower here and was 13.3% lower in validation. So the model did not improve.
- 12 weeks in spring say nothing about Christmas or Thanksgiving.
- The likely range is too wide, as it was in validation.
- Sales are not demand. A product that was out of stock shows as zero.
- The hand review describes what sales did. The reasons are our reading, because M5 has no stock or range records.

Every number comes from `outputs/metrics/final_test_*.csv`, made by [sql/06_final_test.sql](../sql/06_final_test.sql), [sql/07_final_test_follow_up.sql](../sql/07_final_test_follow_up.sql) and [sql/04_error_analysis.sql](../sql/04_error_analysis.sql). The product, department and store errors were recomputed from the raw daily file and agree.
