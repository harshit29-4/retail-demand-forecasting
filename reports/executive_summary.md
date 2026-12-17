# Order from the forecast, aim for 90% service, and look at WI_2 and CA_2 first

Executive summary, 17 December 2026. Food sales in 10 Walmart stores, from the public M5 data up to 20 May 2016.

## The answer

**Ordering from our weekly forecast needs about 10% to 12% less stock than ordering from a 4-week average, with the same share of demand met.** That is about $91k to $109k less money tied up in stock, measured with a 95% service target for the 4-week average. This part is simulated, because the data has no stock records, and costs are our assumptions.

| Measure | Result | Compared with |
| --- | --- | --- |
| Sales value, last 52 weeks | $25.0 million | +11.3% on the year before |
| Units sold | 9.56 million | +8.1% on the year before |
| Forecast error, one product in one store in one week | 33.2% | 36.9% with a 4-week average |
| Forecast error, one department in one store in one week | 5.7% | 7.5% with a 4-week average |
| Stock needed for the same demand met (simulated) | 10% to 12% less | than ordering from a 4-week average |

## What happened to sales

Units grew 8.1% in the last 52 weeks, but the growth is narrow. **One store, CA_2, brought 55% of it.** Without CA_2, growth was 3.9%. Most of the gain came from new products and products with long gaps in their sales. Only 27% came from products that sold steadily in both years. CA_2 jumped in June 2015, so that gain will not repeat in the next year-on-year comparison.

## What to do

| Who | Action | Why |
| --- | --- | --- |
| Replenishment planner | Place weekly orders from the forecast plus safety stock, for fast and slow sellers | Less stock for the same service in both periods tested |
| Operations lead | Start with a 90% service target. Move to 95% once real margin and holding costs confirm it | 90% paid under every cost we tested. 95% adds $30k to $39k a year at our middle costs |
| Category manager | Check WI_2 and CA_2 first | Every department there is past a limit. In WI_2 FOODS_1 the forecast runs 11.9% low. For CA_2 as a whole, the simple average still beats the forecast |
| Buyers | Send planners a weekly list of products being paused, brought back or put on offer | Paused and returning products caused 14 of the 20 largest misses |

## What to keep in mind

- **Sales are not demand.** An empty shelf looks like zero demand in this data.
- **The safety stock method was changed after we saw first results**, so no weeks are a fully clean check of the stock saving.
- The 5.7% department error belongs to the model we kept after the final test. The version picked before it scored 6.0%.
- Spoilage is not included, which matters for fresh food.

More: [final report](final_report.md), [dashboard](../README.md#the-dashboard).
