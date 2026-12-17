# One-store version: results so far

Store CA_1 (California), food products, 16 December 2026. Full tables are in [one_store_tables.md](one_store_tables.md).

## In short

The project now runs from raw data to a simulated ordering decision with one command, in about 15 seconds. The best simple forecast is the average of the last 4 weeks. In the simulation, ordering from that forecast needed about a third less stock than a fixed rule for the same level of missed demand.

These are validation results with simple forecasts. The final test weeks have not been used, and no machine learning model is included yet.

## Findings

**1. The 4-week average is the score to beat.** Its total error was 42.0% of units sold, with almost no overall bias (+0.4%). "Same week last year" did much worse, at 63.1%. On RMSE, which punishes large misses more, "last week" was slightly better (13.6 against 14.1 units).

![Forecast error by method](figures/one_store_baselines.png)

**2. Steady products are much easier to forecast.** Error was 34% for steady sellers, and between 52% and 56% for medium and slow ones. Forecasts for slow sellers were 17% too low overall. The bottom-right chart shows one reason: a product with no sales for months starts selling again, and an average cannot see that coming.

![Actual against forecast](figures/one_store_forecasts.png)

**3. Updating the forecast saves stock.** With a 2-week lead time:

| Policy | Demand not met | Average stock held |
|---|---|---|
| Order from the 4-week average, 90% target | 2.5% | 2.6 weeks of demand |
| Fixed rule, 6 weeks of cover | 2.4% | 3.9 weeks of demand |

![Stock against missed demand](figures/one_store_stock_policies.png)

**4. Going for a higher service level costs more stock.** Moving the target from 95% to 98% cut missed demand from 1.6% to 1.0%, but raised average stock from 3.1 to 3.7 weeks of demand.

## Evidence and assumptions

| From the data | Assumed |
|---|---|
| Units sold, prices and forecast errors | Lead time, case pack of 6, minimum order of 1 case |
| Which products sell steadily or rarely | 30% margin and 25% yearly holding cost |
| | Recorded sales equal true demand |
| | Every policy starts with the same stock |

## Limits

- The 4-week average is a fair method to beat, but it has known weak spots. It gives the same number for all 4 weeks ahead, reacts late when sales jump or stop, and knows nothing about holidays, food assistance days or prices. It also counts empty-shelf weeks as low demand.
- Real demand was higher wherever a shelf was empty. In this store, 1,133 runs of 3 or more zero weeks followed sales of at least 10 units a week. Some of those may be stockouts.
- The simulation covers 1,258 of 1,437 products. It leaves out 95 that were too new and 84 that had stopped selling.
- The fixed rule is a simple comparison I defined. It is not Walmart's actual policy.
- The policies did better than their targets partly because orders round up to full cases of 6.

## Check on all 10 stores

The same pipeline also ran on all 10 stores, in under a minute. The 4-week average scored 43.1%, close to the 43.2% from the earlier research trial, which used separate code. The stock comparison pointed the same way. See [all_stores_tables.md](all_stores_tables.md).

## Next

Explore the sales patterns, add the promotion and stockout study, then build the LightGBM model and see whether it beats 42.0% here and 43.1% across all stores.
