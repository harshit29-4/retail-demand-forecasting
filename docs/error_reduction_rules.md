# Lowering the error: rules written before running anything

16 December 2026. Harshit asked for a lower error than 38% before the final test. The model frozen in Phase 10 may be replaced, because the final test weeks (266 to 277) have still not been seen. All scores use validation weeks 242 to 265.

The limit of 20 settings from PLAN.md was used up in Phase 10. This adds 8 more, and no more after that. They run on CA_1 and TX_2, origins 241 and 253, where the current version scores 38.34%.

1. **Daily sales.** So far the model sees only weekly totals. Add each of the last 7 days, days since the last sale, zero-sales days in the last 28, and the last 3 days against the same weekdays before.
2. **Daily sales plus the average of the product in the same state and in the other stores.**
3. **Slower, finer training:** 255 bins, rate 0.04, 600 rounds.
4. **Train for the typical miss** (absolute error) instead of the average. This aims straight at WAPE, but we expect forecasts that run too low.
5. **The same, with a smaller step:** a mix of the two forecasts, half and half.
6. **Best of the above together.** Two settings are kept free for combinations.

**A lever counts only if** it lowers WAPE by at least 0.1 points on the 2 stores, does the same on all stores, and keeps total bias within 5%. If it lowers WAPE by breaking the bias limit, we report it and do not use it.

Also measured, without new tuning:

- **Mixing the model with other methods** (ridge, 4-week average, TSB, exponential smoothing). Weights are learned on the other windows.
- **4-week totals** instead of single weeks, from the same forecasts added up, and from a model trained on 4-week totals.
- **Leaving out dead lines**, meaning no sale in the 13 weeks before the forecast. This changes what is scored, not how good the forecast is, so it is reported separately and never as an improvement.
- **Adding up to product, department, store and total level.** The same applies: the forecast is not better, the question is easier.

## Added on 17 December 2026: high and low velocity

Harshit asked to separate fast and slow sellers. Written before testing separate models.

- **Definition.** High velocity means at least 10 units a week in that store, on average over weeks 216 to 241. Those weeks are before validation and the final test. The group never changes after that. Lines launched later count as low velocity.
- **Seventh setting:** one model trained on high-velocity lines and another on low-velocity lines, otherwise the same as the chosen version. Same 2 stores and windows, and the same 0.1-point rule.
- **Targets.** Department and store level: under 10% error. One product in one store: lower error than the 4-week average, in each group. These targets were set after seeing validation scores, so only the final test can confirm them.
- Leaving a group out of the scores is not allowed. Every result shows both groups and the total.

**Result, 17 December:** separate models scored 37.48% against 37.51% for one model, so the gain was 0.03 points. Bias for low velocity went from -6.1% to -9.1%. The rule asks for 0.1 points, so we keep one model. One setting is left unused.
