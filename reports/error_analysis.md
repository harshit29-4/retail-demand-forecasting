# Error analysis: where the forecast misses, and why

17 December 2026. Covers weeks 242 to 265, 344,339 forecasts of one product in one store in one week. The final test weeks have not been used. The queries are in [sql/04_error_analysis.sql](../sql/04_error_analysis.sql).

**Error** (WAPE) is the total miss as a share of units sold. **Bias** shows whether forecasts run too low (minus) or too high (plus).

M5 hides product names, so there are no categories such as milk or bread. We made our own groups from how each product behaves in each store, using sales up to week 241.

## Findings

**1. Slow sellers have the highest error rate, but fast sellers cause most of the missed units.** High-velocity lines (10 or more units a week) have 32.7% error and cause 61% of all missed units. Low-velocity lines have 48.9% and cause 39%. *So:* work on the forecast for fast sellers, and test simple minimum stock rules for slow ones.

**2. How a product sells matters more than where.** Error differs by 23 points between sales patterns, and by 7 points between the best and worst store. *So:* set stock rules by type of product, not by store.

![Error by group](figures/error_segments.png)

**3. Unusual weeks do much of the damage.** 26% of forecasts landed on a week when the product sold nothing, came back, changed price, or had sales more than double or halve. Those weeks hold 45% of the missed units. In the other weeks, high-velocity lines have 22.6% error. *So:* ask for real stock records first. They would show which of these weeks were empty shelves.

![What happened in the weeks we missed](figures/error_reasons.png)

| What happened that week | Share of forecasts | Share of all missed units |
| --- | --- | --- |
| Sold nothing (possible empty shelf) | 7.1% | 9.7% |
| Came back after a near stop | 2.0% | 4.1% |
| Price changed after the forecast | 2.0% | 3.0% |
| Sales more than doubled | 8.6% | 18.3% |
| Sales more than halved | 6.0% | 10.2% |
| Ordinary week | 74.4% | 54.8% |

These labels use what happened afterwards. They explain misses and can't be used to forecast. Weeks picked because sales jumped will always show a large miss, so the split shows where the error sits, not what could be saved.

**4. A few products hold much of the error.** 10% of lines (1,437) cause 41% of missed units. They also sell 46% of all units. Product FOODS_3_090 appears in 9 stores among the 50 worst lines. *So:* a planner can review a short list by hand.

| Product | Store | Units sold | Units missed | Error | Bias | Weeks with no sales |
| --- | --- | --- | --- | --- | --- | --- |
| FOODS_3_090 | WI_3 | 10,212 | 3,811 | 37% | -31% | 4 |
| FOODS_3_090 | CA_3 | 14,517 | 3,760 | 26% | -8% | 0 |
| FOODS_3_681 | CA_3 | 8,583 | 3,362 | 39% | -21% | 0 |
| FOODS_3_234 | WI_2 | 5,332 | 2,996 | 56% | -15% | 3 |
| FOODS_3_090 | TX_3 | 9,076 | 2,869 | 32% | -18% | 4 |
| FOODS_3_090 | TX_2 | 8,248 | 2,779 | 34% | -19% | 4 |
| FOODS_3_090 | TX_1 | 7,353 | 2,776 | 38% | -24% | 4 |
| FOODS_3_498 | WI_2 | 2,395 | 2,647 | 111% | -5% | 7 |
| FOODS_3_711 | WI_2 | 3,054 | 2,469 | 81% | +3% | 3 |
| FOODS_3_070 | WI_2 | 5,747 | 2,432 | 42% | -23% | 0 |

**5. Falling products are forecast badly.** Error is 57.8% when sales have dropped by more than 30%, against 31.7% for stable products. *So:* check whether these products are being removed before ordering more.

**6. Error grows with distance.** It is 32.3% one week ahead and 42.0% four weeks ahead. *So:* shorter delivery times would cut the error more than any model change we tried.

**7. Thanksgiving week is harder than other weeks**, at 41.6% against 37.2% with no event. This rests on one Thanksgiving, so treat it as a hint.

## Two groups at a time

![Error for pairs of groups](figures/error_pairs.png)

## All groups

| Group |  | Error | 4-week average | Bias | Share of units | Share of all missed units |
| --- | --- | --- | --- | --- | --- | --- |
| Sales speed | High | 32.7% | 38.5% | -3.8% | 70.3% | 61.3% |
| Sales speed | Low | 48.9% | 54.2% | -5.7% | 29.7% | 38.7% |
| Sales pattern | Erratic | 47.7% | 54.4% | -3.5% | 4.9% | 6.2% |
| Sales pattern | Intermittent | 51.0% | 60.4% | -5.6% | 15.0% | 20.5% |
| Sales pattern | Lumpy | 56.1% | 65.2% | -4.6% | 2.7% | 4.1% |
| Sales pattern | Smooth | 33.4% | 38.1% | -3.9% | 76.0% | 67.7% |
| Department | FOODS_1 | 44.0% | 47.7% | -1.1% | 11.8% | 13.9% |
| Department | FOODS_2 | 38.3% | 43.9% | -5.0% | 21.0% | 21.5% |
| Department | FOODS_3 | 36.1% | 42.1% | -4.7% | 67.2% | 64.6% |
| Store | CA_1 | 36.7% | 42.0% | -2.1% | 10.8% | 10.6% |
| Store | CA_2 | 35.9% | 40.5% | -5.8% | 10.2% | 9.8% |
| Store | CA_3 | 34.4% | 40.7% | -3.5% | 14.9% | 13.7% |
| Store | CA_4 | 40.3% | 45.7% | -1.5% | 6.0% | 6.5% |
| Store | TX_1 | 41.1% | 46.9% | -1.9% | 7.3% | 8.0% |
| Store | TX_2 | 38.0% | 44.1% | -5.6% | 9.6% | 9.7% |
| Store | TX_3 | 36.7% | 42.8% | -4.3% | 9.1% | 8.9% |
| Store | WI_1 | 37.0% | 41.8% | -3.0% | 9.6% | 9.5% |
| Store | WI_2 | 40.1% | 46.6% | -6.0% | 12.4% | 13.3% |
| Store | WI_3 | 37.6% | 42.8% | -8.2% | 10.0% | 10.1% |
| State | CA | 36.2% | 41.7% | -3.4% | 42.0% | 40.5% |
| State | TX | 38.4% | 44.4% | -4.1% | 26.0% | 26.6% |
| State | WI | 38.4% | 44.0% | -5.8% | 32.0% | 32.8% |
| Price | Under $2 | 35.4% | 41.6% | -4.0% | 46.5% | 44.0% |
| Price | $2 to $4 | 39.7% | 44.8% | -4.3% | 37.9% | 40.1% |
| Price | $4 to $7 | 36.9% | 42.2% | -5.3% | 12.7% | 12.5% |
| Price | $7 or more | 44.7% | 50.4% | -6.1% | 2.6% | 3.1% |
| Recent trend | Falling | 57.8% | 66.4% | -10.6% | 15.0% | 23.2% |
| Recent trend | Rising | 36.9% | 43.8% | -3.5% | 29.0% | 28.6% |
| Recent trend | Stable | 31.7% | 35.7% | -2.5% | 54.7% | 46.2% |
| SNAP days in the week | 0 days | 38.8% | 45.1% | -6.1% | 40.0% | 41.4% |
| SNAP days in the week | 1 to 3 days | 36.6% | 41.4% | -5.6% | 25.2% | 24.6% |
| SNAP days in the week | 4 to 7 days | 36.6% | 42.1% | -1.5% | 34.8% | 34.0% |
| Holiday or event | Christmas week | 38.5% | 45.8% | -1.4% | 7.7% | 7.9% |
| Holiday or event | No event | 37.2% | 42.9% | -4.8% | 50.3% | 50.0% |
| Holiday or event | Other event week | 37.2% | 42.3% | -4.2% | 38.2% | 37.9% |
| Holiday or event | Thanksgiving week | 41.6% | 50.0% | -6.3% | 3.8% | 4.2% |
| Weeks ahead | 1 | 32.3% | 37.7% | -0.7% | 25.7% | 22.1% |
| Weeks ahead | 2 | 36.0% | 41.3% | -4.5% | 25.8% | 24.8% |
| Weeks ahead | 3 | 40.0% | 46.5% | -6.8% | 24.2% | 25.8% |
| Weeks ahead | 4 | 42.0% | 47.5% | -5.6% | 24.3% | 27.3% |

Our model beats the 4-week average in every group shown.

## How the groups are made

- **Sales speed:** average weekly units in that store over weeks 216 to 241. High is 10 or more.
- **Sales pattern:** standard cut-offs. Smooth and erratic products sell in most weeks. Intermittent and lumpy ones often skip weeks. Erratic and lumpy ones also sell very uneven amounts.
- **Recent trend:** last 4 weeks against the 22 before. Rising is more than 30% up, and falling is more than 30% down.
- **Price:** price in week 241.
- M5 has no stock records, so "possible empty shelf" is a guess.
- Lines too new to classify are left out of the tables by group. They are in the files.

Every number comes from `outputs/metrics/error_segments.csv`, `error_pairs.csv`, `error_concentration.csv` and `error_top_lines.csv`.
