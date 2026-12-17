# Stock simulation rules, written before running it

17 December 2026. Written before any simulation used the locked model's forecasts. An older, smaller simulation with simple forecasts exists (`reports/one_store_report.md`), and the final test scores are known, so these weeks are not unseen. Nothing here changes the model.

## The question

Each store orders every product once a week. How much should it order, and what does better service cost?

M5 has no stock, cost or delivery records. **Every result is simulated**, and recorded sales stand in for demand. Use the results to compare ordering rules, not as Walmart's real costs.

## How an order is made

1. At the end of week *t* the store counts stock on the shelf plus stock on its way.
2. It orders up to a target, in whole cases of 6. With a 2-week delivery time the order is on the shelf at the start of week *t + 3*, so the target must cover 3 weeks of demand (delivery time plus the week until the next order).
3. Target = the demand forecast for those weeks, plus safety stock.
4. Demand that can't be met is lost. It does not come back later.

## Forecasts

- The locked model (`config/frozen_model.json`) with no new settings. It is refitted every 4 weeks on the weeks up to then, and makes a new forecast every week. In refit weeks its forecasts must equal the ones already scored.
- One extra refit at week 229 supplies past errors for the first safety stocks. It is used until week 240.
- The 4-week average, as the simple method to beat.

## Safety stock

- It comes from how far real demand landed from past forecasts, **over the whole 3 weeks together**. Not from one-week errors scaled up, and not from a bell curve.
- Past forecasts are grouped by size and by how unsteady the product's sales are. In each group we take the level that covered the chosen share of past cases. A 95% service target uses the level that was enough in 95% of them.
- Only outcomes already known in the order week are used, from the last 26 order weeks.
- Periods that look like an empty shelf are left out, judged only by what was known in the order week. The final test showed the forecast runs 4.2% low on weeks when products are on the shelf. Because the safety stock is built from real demand over forecast, it adds that shortfall back by itself.
- Both forecasts get exactly the same treatment.

## Ordering rules compared

| Rule | Settings |
|---|---|
| Fixed weeks of cover: last year's average, never updated | 2 to 8 weeks |
| 4-week average plus safety stock | Service targets from 50% to 99% |
| Locked model plus safety stock | The same |
| Slow sellers only: keep at least a set number of units | 3 to 36 units |
| Slow sellers only: keep enough for the busiest 3 weeks of the last 13, 26 or 52 | |
| Slow sellers only: locked model, but never below 1 case | Service targets from 50% to 99% |

## Weeks and products

- Products on sale for at least 26 weeks by week 241 that sold something in the 13 weeks before it. The rest are counted and left out.
- The simulation runs from week 242 to 277 without a break. Every rule starts with the same stock, set at the end of week 241. Weeks 242 to 245 are a warm-up and are not scored, because the first orders only start to arrive in week 245.
- Weeks 246 to 265 (validation) and 266 to 277 (test) are reported apart. **Every choice is made on 246 to 265.** Weeks 266 to 277 only show whether it held.
- Fast and slow sellers are always shown apart. The groups are the fixed ones: 10 or more units a week over weeks 216 to 241.

## What is measured

- **Demand met** (units sold as a share of units wanted) is the main service measure. Weeks without a stockout comes second, because it flatters products that rarely sell.
- Units short, average stock, weeks of stock, stock value at cost, holding cost and margin lost on units short.
- Rules are compared **at the same share of demand met**, reading each rule's curve between its settings.
- Ranges: costs under the low, middle and high assumptions in `config.yaml`, and resampling whole products 500 times for the main comparison.

## Choices and how they are made

1. **Does the model help?** Yes if it needs less stock value than the 4-week average at the same demand met, for fast and slow sellers, in both periods. If it fails in any of the four, the report says which.
2. **Service target.** The highest of 90%, 95% and 98% whose last step still earns more margin than it costs to hold, for both velocity groups, even in the worst case tested (20% margin and 35% holding cost). Spoilage is not in the data, so the report also gives the holding cost at which each step stops paying.
3. **Slow sellers.** A simple rule is recommended if one of its settings needs at least 2% less stock value than the locked model at the same demand met. Otherwise the model stays.

## Scenarios

All use the chosen 2-week delivery time, 95% target and cases of 6 unless they say otherwise.

- Delivery in 1, 2 and 3 weeks. Service targets of 90%, 95% and 98%. Cases of 1, 6 and 12. A minimum order of 2 cases.
- Demand 20% higher or lower than recorded in every week, with nobody adjusting the targets. This is harsher than real life, where forecasts would catch up.
- Promotions: each product is on offer one week in 8. The sales lift is the low and high range measured in the fresh food data, for discounts of 10% to 20%, 20% to 30% and 30% to 40%. Once with no extra order, and once with the middle of the range ordered in advance. One version lets half of the extra sales come out of the following week.
- Hidden demand: weeks that look like empty shelves (runs of up to 8 weeks) get demand back in 74% of cases, at the product's earlier level. 74% is the share of zero-sales days that were empty shelves in the fresh food data. It is an assumption for M5.

## Not allowed

Changing the model, or changing a rule above after seeing results. Anything added later is listed below and marked as added afterwards.

## Added after seeing results

Nothing yet.
