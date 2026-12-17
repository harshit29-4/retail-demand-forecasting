# Retail demand forecasting: final report

17 December 2026. Food sales in 10 Walmart stores in California, Texas and Wisconsin, from the public M5 data (29 January 2011 to 20 May 2016). The one-page version is the [executive summary](executive_summary.md). The [dashboard](../README.md#the-dashboard) shows the same numbers by state, store, department and sales speed.

## 1. The question and the answer

Each week a store decides how much of every product to order. Too little leaves empty shelves. Too much ties up money. **How should these 10 stores order, and where should managers look first?**

- **Order from the weekly forecast.** For the same share of demand met, it needs about 10% to 12% less stock than ordering from a 4-week average. This is simulated, with a 95% service target for the 4-week average.
- **Aim for a 90% service target first.** It paid under every cost we tested. Going to 95% also pays at our middle costs, so check real costs before deciding.
- **Look at WI_2 and CA_2 first.** They are the only stores where every department is past at least one of our limits.

## 2. What happened to sales

![Units sold a week and change by store](figures/final_growth.png)

A year here is 52 full weeks, ending 20 May 2016. Sales value was $25,022,080, up 11.3%. Units were 9,562,425, up 8.1%. In the year before, units had fallen 2.9%.

| Store | Units this year | Units on last year | Sales value | Value on last year | Share of sales | Weeks with no sales |
| --- | --- | --- | --- | --- | --- | --- |
| CA_2 | 942,940 | +71.6% | $2,524,611 | +80.1% | 10.1% | 15.1% (was 25.3%) |
| WI_3 | 927,878 | +23.2% | $2,250,856 | +21.5% | 9.0% | 20.7% (was 25.4%) |
| WI_2 | 1,187,775 | +12.1% | $3,117,439 | +17.6% | 12.5% | 17.5% (was 22.5%) |
| WI_1 | 902,948 | +7.3% | $2,359,546 | +10.4% | 9.4% | 15.3% (was 19.1%) |
| TX_3 | 880,509 | +5.3% | $2,335,525 | +8.6% | 9.3% | 21.4% (was 25.3%) |
| CA_4 | 584,896 | +2.0% | $1,605,906 | +4.2% | 6.4% | 18.7% (was 21.8%) |
| TX_2 | 918,033 | +0.8% | $2,355,180 | +3.6% | 9.4% | 19.7% (was 23.0%) |
| TX_1 | 722,655 | -1.8% | $1,867,990 | +1.3% | 7.5% | 21.8% (was 24.6%) |
| CA_1 | 1,058,302 | -3.3% | $2,816,245 | -0.3% | 11.3% | 17.3% (was 18.2%) |
| CA_3 | 1,436,489 | -3.9% | $3,788,781 | -0.4% | 15.1% | 11.2% (was 13.1%) |

- **CA_2 brought 55% of the extra units and the 3 Wisconsin stores 51%.** The two add up to more than 100% because the other 6 stores together sold slightly less. CA_1, CA_3 and TX_1 fell.
- **FOODS_2 grew fastest, FOODS_3 is still the largest.**

| Department | Units on last year | Sales value | Value on last year | Share of sales |
| --- | --- | --- | --- | --- |
| FOODS_1 | +13.4% | $3,083,800 | +15.8% | 12.3% |
| FOODS_2 | +25.9% | $6,635,870 | +28.9% | 26.5% |
| FOODS_3 | +3.0% | $15,302,410 | +4.3% | 61.2% |

## 3. Why sales changed

**Most growth came from new products and products with long gaps, not from steady sellers.** Each product in each store sits in one group. A long gap is 13 or more weeks without a sale, in either year.

| Group | Product-store lines | Change in units | Share of the change |
| --- | --- | --- | --- |
| New this year | 337 | +103,351 | 14% |
| Launched during last year | 1,069 | +151,786 | 21% |
| Long gap in either year | 5,818 | +265,920 | 37% |
| Sold steadily in both years | 7,146 | +192,187 | 27% |

- Products had fewer weeks with no sales: 17.9% of product-weeks against 21.8%. The data does not say whether stock, range or demand caused that.
- **Prices explain little.** Of the $2,542,221 in extra sales value, $222,299 came from different prices and the rest from quantities and new products. Prices moved in only 1.1% of product-weeks.
- **CA_2 changed, not only grew.** It jumped in June 2015, and FOODS_2 there sold 158,922 units against 38,447. The data does not say why. A refit or extension is a guess.

**The calendar moves sales in ways a planner can use.** These come from weeks 1 to 241 and are patterns, not proof of cause.

- Days when food assistance (SNAP) is paid go with 5% more food sales in California, 11% in Texas and 22% in Wisconsin.
- Christmas week is 8% lower than a normal week. The week before Christmas is 5% higher, and the week before Easter 6% higher.

![Extra food sales on SNAP days](figures/patterns_snap.png)

## 4. What will sell next

The forecast gives units for each product, store and week, 1 to 4 weeks ahead. It was tested once on 12 weeks that had not been used before. **Error** is the total miss as a share of units sold.

| Level, one week | 4-week average | Forecast | Version picked before the test |
| --- | --- | --- | --- |
| One product in one store | 36.9% | 33.2% | 33.3% |
| One department in one store | 7.5% | 5.7% | 6.0% |
| One store | 6.3% | 4.5% | 4.7% |
| One product in one store, fast sellers | 32.5% | 28.9% | 29.0% |
| One product in one store, slow sellers | 46.0% | 42.2% | 42.3% |

![Actual sales against forecast](figures/final_forecast_examples.png)

The three products are fast sellers picked by rule, at the 10th, 50th and 90th percentile of error in the final test. Weeks at zero, as in the poor example, may be empty shelves. The data does not say.

**Use it for** weekly orders, and for weekly department and store totals outside CA_2. **Check it by hand for:**

- **CA_2.** The simple average had 7.1% error for the whole store, against 9.2% for the forecast. It is the only store where the average won.
- **Products being paused or brought back.** They caused 14 of the 20 largest misses. Sales history gives little warning.
- **4-week totals of a store.** There the simple average was closer: 3.0% error against 3.6%.

**How a product sells matters more than its department.** Slow, irregular and falling products are hardest to forecast. This chart is from the earlier weeks 242 to 265, where error was higher overall.

![Forecast error by group of products](figures/error_segments.png)

The forecast runs a little low: 2.1% overall, and 4.2% in weeks when products seem to be on the shelf. The likely range held 88.6% of results and was meant to hold 75% to 85%, so it is too wide.

## 5. What to order

**Everything in this section is simulated.** M5 has no stock, delivery or cost records. Orders are placed weekly in cases of 6 and arrive after 2 weeks. Safety stock is extra stock for weeks that sell more than forecast.

![Demand met against stock held](figures/stock_curves.png)

| Weeks | Products | Demand met by both | Less stock with the forecast | Likely range |
| --- | --- | --- | --- | --- |
| 246 to 265 | All | 98.4% | 9.6% | 6.6% to 12.5% |
| 246 to 265 | Fast sellers | 98.5% | 11.8% | 7.5% to 16.2% |
| 246 to 265 | Slow sellers | 98.1% | 9.3% | 7.7% to 11.1% |
| 266 to 277 | All | 98.7% | 11.9% | 9.3% to 14.7% |
| 266 to 277 | Fast sellers | 98.7% | 13.2% | 9.6% to 17.2% |
| 266 to 277 | Slow sellers | 98.6% | 11.0% | 8.9% to 13.3% |

- **Each step up in service costs more and earns less.** Going from 90% to 95% leaves $39,428 a year after holding costs at middle costs in weeks 246 to 265, and $29,539 in weeks 266 to 277. With the least favourable costs it can lose money.
- **A 95% target is not 95% of demand met.** It met 97.8% to 98.5%, because most shortages are small.
- **Faster delivery saves more than a better forecast.** With delivery in 1 week, stock falls 26%. With 3 weeks, it rises 29%.
- **Shortages sit in few products.** 70% to 81% of units short come from 5% of products.

## 6. Where to look first

Four checks per department, with limits set before we saw the table: units down more than 5%, forecast error above 10%, bias beyond 5% either way, and demand met more than half a point under the 98.1% of all food. Bold means past the limit. 15 of the 30 departments pass all four and are not shown.

| Store | Department | Sales a year | Units on last year | Forecast error | Forecast bias | Demand met (simulated) | Limits passed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| WI_2 | FOODS_1 | $359,947 | +12.7% | **14.2%** | **-11.9%** | **96.9%** | 3 |
| TX_2 | FOODS_2 | $545,904 | +13.2% | 6.0% | **+5.8%** | **97.3%** | 2 |
| WI_3 | FOODS_1 | $241,542 | +45.5% | **15.3%** | -4.4% | **97.0%** | 2 |
| CA_2 | FOODS_2 | $554,278 | +313.4% | **12.4%** | **-8.4%** | 98.1% | 2 |
| CA_3 | FOODS_3 | $2,482,297 | **-7.7%** | 3.7% | +2.7% | 98.2% | 1 |
| WI_2 | FOODS_3 | $1,585,680 | +4.9% | 5.2% | -3.7% | **97.5%** | 1 |
| WI_2 | FOODS_2 | $1,171,812 | +30.8% | 9.2% | **-6.5%** | 97.6% | 1 |
| CA_2 | FOODS_3 | $1,522,308 | +58.8% | 8.6% | **-6.6%** | 98.0% | 1 |
| TX_1 | FOODS_3 | $1,169,240 | **-5.7%** | 4.7% | -3.3% | 97.9% | 1 |
| CA_3 | FOODS_1 | $419,738 | +8.0% | **12.6%** | +3.4% | 97.8% | 1 |
| CA_2 | FOODS_1 | $448,025 | +35.4% | 8.9% | **-7.5%** | 98.2% | 1 |
| TX_3 | FOODS_1 | $318,763 | +13.2% | **10.8%** | -3.4% | 98.1% | 1 |
| TX_2 | FOODS_1 | $261,319 | +1.9% | **10.5%** | +0.7% | 97.9% | 1 |
| CA_1 | FOODS_1 | $280,289 | **-7.3%** | 8.5% | +0.6% | 98.5% | 1 |
| CA_4 | FOODS_1 | $206,965 | +15.0% | **12.5%** | -3.0% | 98.8% | 1 |

The products that lose the most margin, at a 95% target over all 32 scored weeks:

| Product | Store | Units short | Weeks short, of 32 | Margin lost | Suggested action |
| --- | --- | --- | --- | --- | --- |
| FOODS_3_120 | TX_2 | 553 | 4 | $826 | Short in 4 or more weeks: raise its target |
| FOODS_1_096 | WI_2 | 332 | 6 | $722 | Short in 4 or more weeks: raise its target |
| FOODS_3_090 | WI_3 | 1,236 | 6 | $512 | Short in 4 or more weeks: raise its target |
| FOODS_2_352 | CA_3 | 162 | 5 | $485 | Short in 4 or more weeks: raise its target |
| FOODS_2_029 | CA_3 | 153 | 6 | $458 | Short in 4 or more weeks: raise its target |
| FOODS_3_090 | TX_1 | 964 | 5 | $434 | Short in 4 or more weeks: raise its target |
| FOODS_3_382 | CA_3 | 726 | 5 | $431 | Short in 4 or more weeks: raise its target |
| FOODS_3_282 | CA_3 | 503 | 6 | $383 | Short in 4 or more weeks: raise its target |
| FOODS_3_120 | CA_2 | 241 | 5 | $360 | Short in 4 or more weeks: raise its target |
| FOODS_2_115 | WI_2 | 136 | 8 | $357 | Short in 4 or more weeks: raise its target |

The [dashboard](../README.md#the-dashboard) lists 50. 31 of them were short in 4 or more weeks, so their target should go up. The other 19 were short in 1 to 3 weeks, which looks like a one-off jump.

## 7. What to do, by product group

| Group | Action | Reason |
| --- | --- | --- |
| Fast sellers | Order from the forecast, 90% target, then test 95% | 11.8% to 13.2% less stock than the simple average |
| Slow sellers | Same method. Do not switch to a fixed minimum | The best simple minimum rule needed 14% to 17% more stock |
| Products short in 4 or more weeks | Raise their own target | Few products cause most shortages, so raising every target is wasteful |
| Products paused or coming back | Overrule the forecast with the buyer's plan | They caused most of the largest misses |
| Products going on offer | Order the expected lift in advance | Without it, the simulation ran short in offer weeks. The lift comes from fresh food in China, so test it here |
| All of CA_2 | Compare with the simple average before ordering | The average was closer for the whole store |
| All of WI_2 | Review safety stock, starting with FOODS_1 | Forecasts run low and demand met is among the lowest |

## 8. Evidence and assumptions

| From the data | Assumed by us |
| --- | --- |
| Units, prices, growth and calendar patterns | Sales equal demand, and a missed sale is lost |
| Forecast error, on weeks used once | Delivery in 2 weeks, weekly orders, cases of 6 |
| Which products and weeks the forecast missed | Margin 30% of price (20% to 40% tested) |
| Lift from offers, but from another retailer | Holding cost 25% of stock value a year (15% to 35% tested), no spoilage |

## 9. What did not work, and limits

- **Matching totals.** We picked this extra step before the final test, and it made department and store error slightly worse. We dropped it after seeing the test. When quoting 5.7% and 4.5%, say that the version picked in advance scored 6.0% and 4.7%.
- **The first safety stock method.** It made the forecast look far better than it is, so we replaced it after seeing the results. The stock saving therefore has no fully clean check.
- **An error under 10% for one product in one store.** No method we know of gets there. On average it holds for departments and stores, but 7 of the 30 store departments are above 10%.
- **Sales are not demand.** In a second dataset that does record stock, 17% to 20% of demand was never sold because shelves were empty. That is fresh food in China, not a Walmart figure.
- The final test covers 12 spring weeks. It says nothing about Christmas.
- The data ends in May 2016. Use the method today, not the numbers.

## 10. How to check this

- KPI queries: [sql/05_kpis.sql](../sql/05_kpis.sql). Definitions and owners: [docs/kpi_definitions.md](../docs/kpi_definitions.md).
- 18 checks compare the KPI tables with raw daily sales and with earlier results. All pass (`outputs/metrics/kpi_checks.csv`).
- Every result here is read from `outputs/metrics/` by `src/demand_forecast/summary.py`.
- Detail: [sales patterns](sales_patterns.md), [final test](final_test.md), [error analysis](error_analysis.md), [stock simulation](stock_simulation.md), [promotions and stockouts](promotions_and_stockouts.md).

Data: M5 Forecasting Accuracy ([Zenodo](https://zenodo.org/records/12636070)), from the Kaggle competition, used for non-commercial learning. FreshRetailNet-50K by Dingdong-Inc ([Hugging Face](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K)), CC BY 4.0.
