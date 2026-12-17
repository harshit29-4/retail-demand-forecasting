# Assumptions

Values marked *placeholder* are not from the data. They are reasonable starting points that I chose, and each one is tested over a range. Replace them if you have better figures.

## Data

| Assumption | Effect if wrong |
|---|---|
| Recorded sales stand in for demand | Demand is understated when a product was out of stock |
| No price means the product was not on sale that week | Series would start too late |
| Promotion effects in the companion data only suggest a range for M5 | It covers 90 days of fresh food in China, so the uplift may not carry over. Use it for scenarios, never as an M5 result |
| In the companion data, lost sales are estimated from the product's normal level, the store's day, the discount and the usual sales per hour | Stockout days may be busier than the estimate assumes, so it has a low, middle and high version |
| A lost sale is not moved to another product or day | The retailer's real loss is smaller than the estimate |
| Prices are planned 4 weeks ahead | The model would look better than it is. Also report a version without future prices |
| Events and SNAP days are known in advance | Low risk, because both are published calendars |

## Inventory simulation

| Assumption | Base value | Range tested | Status |
|---|---|---|---|
| Lead time | 2 weeks | 1, 2, 3 | placeholder |
| Review period | 1 week | fixed | placeholder |
| Service level target | 95% | 90%, 95%, 98% | placeholder |
| Gross margin | 30% of price | 20% to 40% | placeholder |
| Holding cost | 25% of unit cost per year | 15% to 35% | placeholder |
| Cost of a lost sale | The gross margin | 1 to 2 times margin | placeholder |
| Case pack | 6 units | 1, 6, 12 | placeholder |
| Minimum order | 1 case | 1 to 2 cases | placeholder |
| Unmet demand | Lost, not back-ordered | fixed | placeholder |
| Spoilage | Not modeled | none | Overstock cost of fresh food is understated |
| Starting stock | The 4-week average's 95% target, the same for every rule | fixed | Weeks 242 to 245 are a warm-up and are not scored |
| Lift from an offer | None in the base case | The range measured in the companion data | Scenario only, from fresh food in China |
| Hidden demand | None in the base case | Sales put back in weeks that look like empty shelves | A guess, because M5 has no stock records |

Lead time plus the review week must not exceed the 4-week forecast horizon, so the longest lead time tested is 3 weeks.

## Change log

| Date | Change | Reason |
|---|---|---|
| 2026-12-16 | First version | Planning |
| 2026-12-16 | Added the lost sales assumptions for the companion data | Phase 6b |
| 2026-12-16 | Removed the price-based promotion rule, added the companion data | Trial showed M5 has almost no short price cuts |
| 2026-12-17 | Added starting stock, offer lift and hidden demand | Phase 12 |
