# Error analysis: where the forecast misses, and why

17 December 2026. Covers weeks 242 to 265, 344,339 forecasts of one product in one store in one week. The final test weeks have not been used. The queries are in [sql/04_error_analysis.sql](../sql/04_error_analysis.sql).

**Error** (WAPE) is the total miss as a share of units sold. **Bias** shows whether forecasts run too low (minus) or too high (plus).

M5 hides product names, so there are no categories such as milk or bread. We made our own groups from how each product behaves in each store, using sales up to week 241.

## Findings

**1. Slow sellers have the highest error rate, but fast sellers cause most of the missed units.** High-velocity lines (10 or more units a week) have 32.6% error and cause 61% of all missed units. Low-velocity lines have 48.8% and cause 39%. *So:* work on the forecast for fast sellers, and test simple minimum stock rules for slow ones.

**2. How a product sells matters more than where.** Error differs by 23 points between sales patterns, and by 7 points between the best and worst store. *So:* set stock rules by type of product, not by store.

![Error by group](figures/error_segments.png)

**3. Unusual weeks do much of the damage.** 26% of forecasts landed on a week when the product sold nothing, came back, changed price, or had sales more than double or halve. Those weeks hold 45% of the missed units. In the other weeks, high-velocity lines have 22.5% error. *So:* ask for real stock records first. They would show which of these weeks were empty shelves.

![What happened in the weeks we missed](figures/error_reasons.png)

| What happened that week | Share of forecasts | Share of all missed units |
| --- | --- | --- |
| Sold nothing (possible empty shelf) | 7.1% | 9.7% |
| Came back after a near stop | 2.0% | 4.0% |
| Price changed after the forecast | 2.0% | 3.0% |
| Sales more than doubled | 8.6% | 18.2% |
| Sales more than halved | 6.0% | 10.2% |
| Ordinary week | 74.4% | 54.8% |

These labels use what happened afterwards. They explain misses and can't be used to forecast. Weeks picked because sales jumped will always show a large miss, so the split shows where the error sits, not what could be saved.

**4. A few products hold much of the error.** 10% of lines (1,437) cause 41% of missed units. They also sell 46% of all units. Product FOODS_3_090 appears in 9 stores among the 50 worst lines. *So:* a planner can review a short list by hand.

| Product | Store | Units sold | Units missed | Error | Bias | Weeks with no sales |
| --- | --- | --- | --- | --- | --- | --- |
| FOODS_3_090 | CA_3 | 14,517 | 3,773 | 26% | -7% | 0 |
| FOODS_3_090 | WI_3 | 10,212 | 3,686 | 36% | -30% | 4 |
| FOODS_3_681 | CA_3 | 8,583 | 3,322 | 39% | -21% | 0 |
| FOODS_3_234 | WI_2 | 5,332 | 2,952 | 55% | -14% | 3 |
| FOODS_3_090 | TX_3 | 9,076 | 2,893 | 32% | -18% | 4 |
| FOODS_3_090 | TX_2 | 8,248 | 2,854 | 35% | -20% | 4 |
| FOODS_3_090 | TX_1 | 7,353 | 2,738 | 37% | -24% | 4 |
| FOODS_3_498 | WI_2 | 2,395 | 2,625 | 110% | -3% | 7 |
| FOODS_3_711 | WI_2 | 3,054 | 2,474 | 81% | +2% | 3 |
| FOODS_3_070 | WI_2 | 5,747 | 2,360 | 41% | -22% | 0 |

**5. Falling products are forecast badly.** Error is 57.7% when sales have dropped by more than 30%, against 31.7% for stable products. *So:* check whether these products are being removed before ordering more.

**6. Error grows with distance.** It is 32.2% one week ahead and 41.9% four weeks ahead. *So:* shorter delivery times would cut the error more than any model change we tried.

**7. Thanksgiving week is harder than other weeks**, at 41.7% against 37.1% with no event. This rests on one Thanksgiving, so treat it as a hint.

## Two groups at a time

![Error for pairs of groups](figures/error_pairs.png)

## All groups

| Group |  | Error | 4-week average | Bias | Share of units | Share of all missed units |
| --- | --- | --- | --- | --- | --- | --- |
| Sales speed | High | 32.6% | 38.5% | -3.7% | 70.3% | 61.2% |
| Sales speed | Low | 48.8% | 54.2% | -5.6% | 29.7% | 38.8% |
| Sales pattern | Erratic | 47.5% | 54.4% | -3.4% | 4.9% | 6.2% |
| Sales pattern | Intermittent | 50.9% | 60.4% | -5.4% | 15.0% | 20.5% |
| Sales pattern | Lumpy | 56.0% | 65.2% | -4.4% | 2.7% | 4.1% |
| Sales pattern | Smooth | 33.3% | 38.1% | -3.8% | 76.0% | 67.7% |
| Department | FOODS_1 | 44.0% | 47.7% | -1.1% | 11.8% | 13.9% |
| Department | FOODS_2 | 38.3% | 43.9% | -4.9% | 21.0% | 21.5% |
| Department | FOODS_3 | 36.0% | 42.1% | -4.6% | 67.2% | 64.6% |
| Store | CA_1 | 36.6% | 42.0% | -1.9% | 10.8% | 10.6% |
| Store | CA_2 | 35.8% | 40.5% | -5.8% | 10.2% | 9.8% |
| Store | CA_3 | 34.3% | 40.7% | -3.3% | 14.9% | 13.7% |
| Store | CA_4 | 40.2% | 45.7% | -1.3% | 6.0% | 6.5% |
| Store | TX_1 | 41.0% | 46.9% | -1.9% | 7.3% | 8.0% |
| Store | TX_2 | 38.0% | 44.1% | -5.5% | 9.6% | 9.7% |
| Store | TX_3 | 36.6% | 42.8% | -4.3% | 9.1% | 8.9% |
| Store | WI_1 | 37.0% | 41.8% | -3.0% | 9.6% | 9.5% |
| Store | WI_2 | 40.0% | 46.6% | -5.8% | 12.4% | 13.2% |
| Store | WI_3 | 37.6% | 42.8% | -8.0% | 10.0% | 10.1% |
| State | CA | 36.1% | 41.7% | -3.3% | 42.0% | 40.5% |
| State | TX | 38.4% | 44.4% | -4.1% | 26.0% | 26.7% |
| State | WI | 38.3% | 44.0% | -5.7% | 32.0% | 32.8% |
| Price | Under $2 | 35.3% | 41.6% | -3.9% | 46.5% | 44.0% |
| Price | $2 to $4 | 39.6% | 44.8% | -4.2% | 37.9% | 40.1% |
| Price | $4 to $7 | 36.9% | 42.2% | -5.1% | 12.7% | 12.5% |
| Price | $7 or more | 44.6% | 50.4% | -6.0% | 2.6% | 3.1% |
| Recent trend | Falling | 57.7% | 66.4% | -10.3% | 15.0% | 23.1% |
| Recent trend | Rising | 36.8% | 43.8% | -3.3% | 29.0% | 28.6% |
| Recent trend | Stable | 31.7% | 35.7% | -2.5% | 54.7% | 46.3% |
| SNAP days in the week | 0 days | 38.8% | 45.1% | -5.9% | 40.0% | 41.4% |
| SNAP days in the week | 1 to 3 days | 36.5% | 41.4% | -5.5% | 25.2% | 24.6% |
| SNAP days in the week | 4 to 7 days | 36.5% | 42.1% | -1.4% | 34.8% | 34.0% |
| Holiday or event | Christmas week | 38.4% | 45.8% | -1.2% | 7.7% | 7.9% |
| Holiday or event | No event | 37.1% | 42.9% | -4.7% | 50.3% | 49.9% |
| Holiday or event | Other event week | 37.1% | 42.3% | -4.1% | 38.2% | 38.0% |
| Holiday or event | Thanksgiving week | 41.7% | 50.0% | -6.1% | 3.8% | 4.2% |
| Weeks ahead | 1 | 32.2% | 37.7% | -0.7% | 25.7% | 22.1% |
| Weeks ahead | 2 | 36.0% | 41.3% | -4.4% | 25.8% | 24.8% |
| Weeks ahead | 3 | 40.0% | 46.5% | -6.6% | 24.2% | 25.9% |
| Weeks ahead | 4 | 41.9% | 47.5% | -5.4% | 24.3% | 27.2% |

Our model beats the 4-week average in every group shown.

## How the groups are made

- **Sales speed:** average weekly units in that store over weeks 216 to 241. High is 10 or more.
- **Sales pattern:** standard cut-offs. Smooth and erratic products sell in most weeks. Intermittent and lumpy ones often skip weeks. Erratic and lumpy ones also sell very uneven amounts.
- **Recent trend:** last 4 weeks against the 22 before. Rising is more than 30% up, and falling is more than 30% down.
- **Price:** price in week 241.
- M5 has no stock records, so "possible empty shelf" is a guess.
- Lines too new to classify are left out of the tables by group. They are in the files.

Every number comes from `outputs/metrics/error_segments.csv`, `error_pairs.csv`, `error_concentration.csv` and `error_top_lines.csv`.
