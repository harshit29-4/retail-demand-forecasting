# How much to order, and what better service costs

17 December 2026. **Every result here is simulated.** M5 has no stock, cost or delivery records. The simulation places weekly orders for 13,074 lines (one product in one store) and treats recorded sales as demand. Costs are placeholders. Use it to compare ordering rules, not as Walmart's real costs.

The rules were written before the first run ([docs/stock_simulation_rules.md](../docs/stock_simulation_rules.md)). One part was changed afterwards. See [What changed after the first run](#what-changed-after-the-first-run).

## The answer

- **Ordering from our forecast needs about 10% to 12% less stock than ordering from the 4-week average, for the same share of demand met.** That is about $91k to $109k less money tied up in stock. It holds for fast and slow sellers, in both periods.
- **A 90% service target is the safe choice.** It pays even with the least favourable costs we tested. A 95% target also pays at our middle costs. Going from 98% to 99% earns about nothing or loses money.
- **Slow sellers should use the forecast too.** The best simple minimum-stock rules needed 14% to 17% more stock for the same service.

## How an order works

Once a week the store looks at what is on the shelf and on its way, and orders up to a target in cases of 6. Delivery takes 2 weeks, so the target has to last 3 weeks.

**Target = forecast for those 3 weeks + safety stock.** Safety stock is extra stock for weeks that sell more than forecast. We size it from how far off each product's own past forecasts were. A 95% target means the stock should be enough in 95 of 100 cases.

Meeting 95% of cases is not the same as meeting 95% of demand. Most shortages are small, so a 95% target met 97.8% to 98.5% of demand.

## Findings

**1. The better forecast turns into less stock, not only a lower error.**

![Demand met against stock](figures/stock_curves.png)

Each line shows one ordering rule with its safety stock turned up. Higher and further left is better. The labels on the blue line are service targets. Weeks 246 to 265. The two dollar scales differ.

| Weeks | Products | Demand met by both | Stock the model saves | Likely range |
| --- | --- | --- | --- | --- |
| Weeks 246 to 265 | All | 98.4% | 9.6% | 6.6% to 12.5% |
| Weeks 246 to 265 | Fast sellers | 98.5% | 11.8% | 7.5% to 16.2% |
| Weeks 246 to 265 | Slow sellers | 98.1% | 9.3% | 7.7% to 11.1% |
| Weeks 266 to 277 | All | 98.7% | 11.9% | 9.3% to 14.7% |
| Weeks 266 to 277 | Fast sellers | 98.7% | 13.2% | 9.6% to 17.2% |
| Weeks 266 to 277 | Slow sellers | 98.6% | 11.0% | 8.9% to 13.3% |

Here both rules meet the same share of demand, the share the 4-week average meets with a 95% target. The range comes from resampling products 500 times. It covers the luck of which products we have, not other seasons or costs.

With the same 95% *target* the model holds less stock but also meets slightly less demand (97.8% against 98.4% in weeks 246 to 265). So always compare at the same demand met.

Stock needed to meet 97% of demand:

| Ordering rule | Weeks 246 to 265, fast sellers | Weeks 246 to 265, slow sellers | Weeks 266 to 277, fast sellers | Weeks 266 to 277, slow sellers |
| --- | --- | --- | --- | --- |
| Locked model | $353k | $314k | $292k | $277k |
| 4-week average | $396k | $349k | $356k | $315k |
| Busiest 3 weeks | $414k | $372k | $366k | $324k |
| Fixed weeks of cover | $616k | never reached | $687k | never reached |

*So:* use the forecast for orders. A fixed number of weeks of cover is by far the most expensive way to reach good service.

**2. Each step up in service costs more and earns less.**

![Margin earned and holding cost for each step](figures/stock_cost_of_service.png)

| Step in the target | Demand met after | Extra stock | Extra units sold a year | Extra margin a year | Extra holding cost a year | Stops paying above this holding cost |
| --- | --- | --- | --- | --- | --- | --- |
| 85% to 90% | 96.7% | $72,104 | 89,024 | $67,253 | $18,026 | 93% a year |
| 90% to 95% | 97.8% | $108,312 | 89,541 | $66,506 | $27,078 | 61% a year |
| 95% to 98% | 98.5% | $120,879 | 61,893 | $45,098 | $30,220 | 37% a year |
| 98% to 99% | 98.8% | $77,016 | 26,536 | $19,158 | $19,254 | 25% a year |

All products, weeks 246 to 265, middle costs. Does each step pay? The first word is for weeks 246 to 265 and the second for weeks 266 to 277:

| Costs | Products | Step to 90% | Step to 95% | Step to 98% | Step to 99% |
| --- | --- | --- | --- | --- | --- |
| Middle: 30% margin, 25% holding | Fast sellers | pays / pays | pays / pays | pays / pays | pays / does not |
| Middle: 30% margin, 25% holding | Slow sellers | pays / pays | pays / pays | pays / does not | does not / does not |
| Least favourable: 20% margin, 35% holding | Fast sellers | pays / pays | pays / does not | does not / does not | does not / does not |
| Least favourable: 20% margin, 35% holding | Slow sellers | pays / pays | does not / does not | does not / does not | does not / does not |

*So:* 90% is the target our rule picks, because it pays in every case. At middle costs, a 95% target would add $39,428 a year after holding costs. **Real margin and holding costs would settle this,** and spoilage is not included, which matters for fresh food.

**3. Simple minimum-stock rules do not beat the forecast for slow sellers.** The best simple rule keeps enough for the busiest 3 weeks of the past.

| Rule | Weeks | Demand met | Stock | Model's stock, same demand met | Extra stock needed |
| --- | --- | --- | --- | --- | --- |
| Busiest 3 weeks of the last 13 | Weeks 246 to 265 | 94.0% | $271,077 | $237,131 | +14.3% |
| Busiest 3 weeks of the last 26 | Weeks 246 to 265 | 96.1% | $327,351 | $281,301 | +16.4% |
| Busiest 3 weeks of the last 52 | Weeks 246 to 265 | 97.9% | $414,416 | $358,847 | +15.5% |
| 4-week average 90% | Weeks 246 to 265 | 97.0% | $348,546 | $314,058 | +11.0% |
| 4-week average 95% | Weeks 246 to 265 | 98.1% | $414,126 | $375,757 | +10.2% |
| Busiest 3 weeks of the last 13 | Weeks 266 to 277 | 94.9% | $261,464 | $223,226 | +17.1% |
| Busiest 3 weeks of the last 26 | Weeks 266 to 277 | 96.9% | $317,074 | $273,195 | +16.1% |
| Busiest 3 weeks of the last 52 | Weeks 266 to 277 | 98.1% | $383,873 | $328,203 | +17.0% |
| 4-week average 90% | Weeks 266 to 277 | 97.7% | $343,339 | $304,269 | +12.8% |
| 4-week average 95% | Weeks 266 to 277 | 98.6% | $411,301 | $366,155 | +12.3% |

*So:* keep one method for all products. If a store cannot use forecasts, the "busiest 3 weeks" rule is a workable backup. The same number of units for every slow product is not: 36 units each still met only 91.1% of demand.

**4. Faster delivery saves more stock than the better forecast.** With delivery in 1 week instead of 2, stock falls by 26% and demand met goes from 97.8% to 98.2%. With 3 weeks, stock rises by 29%. *So:* ask suppliers about delivery time before buying more safety stock.

**5. Offers need their own order.**

![Demand met in offer weeks](figures/stock_offers.png)

If nobody orders extra for a 30% to 40% discount, demand met in offer weeks drops to 88.1% to 92.0%. Ordering the expected lift in advance brings it back to 95.2% to 97.0%. The lift comes from fresh food in China, so it is a scenario and not an M5 result. *So:* send the offer calendar to whoever places orders.

**6. Shortages sit in few products.** 70% to 81% of units short come from 5% of products, and 69% to 83% of products were never short. WI_3 had the lowest share of demand met in weeks 246 to 265 (97.0%) and WI_2 in weeks 266 to 277 (97.8%). *So:* review a short list each week instead of raising every target.

| Product | Store | Speed | Units short | Weeks short, of 32 | Margin lost | Suggested action |
| --- | --- | --- | --- | --- | --- | --- |
| FOODS_3_120 | TX_2 | Fast sellers | 553 | 4 | $826 | Short in 4 or more weeks: raise its target |
| FOODS_1_096 | WI_2 | Fast sellers | 332 | 6 | $722 | Short in 4 or more weeks: raise its target |
| FOODS_3_090 | WI_3 | Fast sellers | 1,236 | 6 | $512 | Short in 4 or more weeks: raise its target |
| FOODS_2_352 | CA_3 | Slow sellers | 162 | 5 | $485 | Short in 4 or more weeks: raise its target |
| FOODS_2_029 | CA_3 | Slow sellers | 153 | 6 | $458 | Short in 4 or more weeks: raise its target |
| FOODS_3_090 | TX_1 | Fast sellers | 964 | 5 | $434 | Short in 4 or more weeks: raise its target |
| FOODS_3_382 | CA_3 | Fast sellers | 726 | 5 | $431 | Short in 4 or more weeks: raise its target |
| FOODS_3_282 | CA_3 | Fast sellers | 503 | 6 | $383 | Short in 4 or more weeks: raise its target |
| FOODS_3_120 | CA_2 | Fast sellers | 241 | 5 | $360 | Short in 4 or more weeks: raise its target |
| FOODS_2_115 | WI_2 | Slow sellers | 136 | 8 | $357 | Short in 4 or more weeks: raise its target |

95% target, all 32 scored weeks. The full list of 50 is in `stock_risk_lines.csv`.

## Scenarios

Locked model with a 95% target. Pairs show weeks 246 to 265, then weeks 266 to 277. Costs are for weeks 246 to 265, scaled to a year, with the low and high cost assumptions in brackets.

| Scenario | Demand met | Weeks of stock | Stock at cost | Holding cost a year | Margin lost a year |
| --- | --- | --- | --- | --- | --- |
| Normal: 2-week delivery, cases of 6 | 97.8% / 98.5% | 2.4 / 2.2 | $747k / $757k | $187k ($128k to $224k) | $147k ($98k to $392k) |
| Delivery in 1 week | 98.2% / 98.8% | 1.8 / 1.6 | $552k / $563k | $138k ($95k to $165k) | $117k ($78k to $313k) |
| Delivery in 3 weeks | 97.7% / 98.1% | 3.2 / 2.8 | $960k / $944k | $240k ($165k to $288k) | $158k ($105k to $420k) |
| Single units | 97.4% / 98.2% | 2.3 / 2.0 | $679k / $685k | $170k ($116k to $204k) | $179k ($119k to $478k) |
| Cases of 12 | 98.0% / 98.7% | 2.7 / 2.4 | $833k / $845k | $208k ($143k to $250k) | $125k ($83k to $334k) |
| Minimum order of 2 cases | 97.9% / 98.6% | 2.6 / 2.3 | $813k / $824k | $203k ($139k to $244k) | $132k ($88k to $353k) |
| Demand +20% | 93.7% / 95.6% | 1.6 / 1.4 | $605k / $593k | $151k ($104k to $181k) | $493k ($328k to $1,314k) |
| Demand -20% | 99.3% / 99.5% | 3.8 / 3.5 | $925k / $951k | $231k ($159k to $278k) | $39k ($26k to $103k) |
| Hidden demand | 97.5% / 98.3% | 2.3 / 2.1 | $725k / $732k | $181k ($124k to $218k) | $162k ($108k to $431k) |

- **Demand 20% higher than every forecast, with nobody reacting:** demand met falls to 93.7%. Safety stock takes the first hit but can't replace a corrected forecast.
- **Hidden demand** puts sales back in weeks that look like empty shelves. This is an assumption. It lowers demand met by about 0.2 points, so it does not change the conclusions.

## Does the safety stock cover the low forecast?

The forecast runs 4.2% low when products are on the shelf. Because the safety stock is built from real demand minus forecast, it should add that back. Share of cases in which the target was enough:

| Products | Weeks 246 to 265, target 90% | Weeks 246 to 265, target 95% | Weeks 266 to 277, target 90% | Weeks 266 to 277, target 95% |
| --- | --- | --- | --- | --- |
| Fast sellers | 90.8% | 93.9% | 92.1% | 95.2% |
| Slow sellers | 91.9% | 94.9% | 92.5% | 95.6% |

It came close to its target, and was a little short in weeks 246 to 265, which include Christmas.

## What changed after the first run

With our first safety stock method, the model seemed to need 58% to 67% less stock than the 4-week average at 97% of demand met. That was too good to be true. That method grouped products by forecast size, which gave the average huge safety stocks for products that had just paused. We replaced it with each product's own past errors, as PLAN.md had asked from the start. That needs less stock for both forecasts, and it makes the 4-week average a much stronger rival.

The change was made after seeing both periods, so weeks 266 to 277 are not a clean check of it. Both versions are in `stock_curves.csv`.

## Evidence and assumptions

| From data | Assumed |
| --- | --- |
| Weekly sales, prices, forecasts and their errors | Sales equal demand, and a missed sale is lost |
| Size of the lift from offers, from fresh food in China | Delivery time, cases of 6, weekly orders |
| | Margin 30%, holding cost 25% of stock value a year, no spoilage |

- 311 products were too new and 910 had stopped selling by week 241. They were left out. The rest hold 98.5% of units.
- Weeks 242 to 245 are a warm-up and are not scored.
- The 4-week average had up to 52 weeks of past errors and the model had 10 to 45, which favours the average a little.
- Not tested: limited shelf space, supplier shortages, spoilage, and customers switching to another product.

Queries: [sql/08_stock_kpis.sql](../sql/08_stock_kpis.sql). Numbers: `outputs/metrics/stock_*.csv`. Walkthrough: [notebooks/04_inventory_scenarios.ipynb](../notebooks/04_inventory_scenarios.ipynb).
