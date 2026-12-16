# Promotions and stockouts in fresh food

Created by `src/demand_forecast/fresh.py` from FreshRetailNet-50K: 50,000 product-store lines over 90 days (28 March to 25 June 2024) in 18 Chinese cities. Tables are in `outputs/metrics/fresh_*.csv`.

This data is separate from the Walmart (M5) data and is never merged with it. These are patterns, not proof of cause: stores choose what to discount and when. Sales are in scaled units, so percentages mean more than totals.

## 1. Deeper discounts go with clearly higher sales

On fully stocked days, 10% to 20% off goes with +29% to +35% sales, 20% to 30% off with +45% to +60%, and 30% to 40% off with +62% to +90%. The lower figure compares stores that discounted a product with stores that did not on the same day. The higher one compares the same product and store over time. A simple average would show only +3% for 10% to 20% off, because slower products are discounted more often. Discounts above 40% show the largest effect but also the widest range.

**What to do with it:** Use these ranges for the promotion scenario in Phase 12. They come from fresh food in China, so call them a scenario, never a Walmart result.

![Deeper discounts go with clearly higher sales](figures/fresh_uplift.png)

## 2. The effect differs a lot between products

At 20% to 30% off, the middle half of 101 products gained between 42% and 84%. About 4% of them gained nothing.

**What to do with it:** Test a low, middle and high uplift. One average would hide most of the risk.

## 3. Sales rise on the first day and do not dip afterwards

Sales are +31% on the first day of a discount of 10% or more and +48% by the fifth. In the week after it ends they stay +2% to +9% against quiet days, so there is no sign that shoppers stocked up. Sales were already 5% below normal in the week before, so stores may pick slow moments to discount.

**What to do with it:** No pay-back week is needed for fresh food. Food that keeps may behave differently, so test one for M5.

![Sales rise on the first day and do not dip afterwards](figures/fresh_timing.png)

## 4. About a fifth of demand was not met because shelves were empty

Products were out of stock for 20% of opening hours, and 44% of days had at least one empty hour. I estimate that 17% to 20% of demand was lost, or 891,384 to 1,091,050 scaled units against 4,277,534 sold. Most of it (79%) was lost on days that were only partly out of stock, which daily sales figures do not show. The worst 10% of product-store lines make up 43% of the loss.

**What to do with it:** Report lost units and percentage unmet the same way in Phase 12. Sales records understate demand, so a model trained on them will too.

![About a fifth of demand was not met because shelves were empty](figures/fresh_unmet.png)

## 5. Shelves empty through the day, and more often during discounts

Out-of-stock products rise from 5% at 7:00 to 41% at 21:00. For the same product and store day, discounts of 10% or more go with 18% to 42% more out-of-stock hours.

**What to do with it:** A promotion scenario without extra stock should show more stockouts. Measure promotion effects on stocked days only, or they look too small.

![Shelves empty through the day, and more often during discounts](figures/fresh_hours.png)

## 6. Most zero-sales days are empty shelves, not missing demand

Only 4.5% of days had no sales, and 74% of those were out of stock all day. The longer the run, the surer it is: 60% of days in 1-day runs against 93% in runs of 4 to 7 days. 75% of runs last one day, and 71% of product-store lines had at least one run in 90 days. A rule that flags runs of 3 days or more is right 91% of the time, but finds only 14% of the zero-sales stockouts.

**What to do with it:** This supports flagging long zero runs in M5 as possible stockouts. It also shows that such a flag misses most of them. M5 counts weeks, not days, so the percentages do not carry over.

![Most zero-sales days are empty shelves, not missing demand](figures/fresh_zero_runs.png)

## 7. Most 'occasional sellers' here were just out of stock

From recorded sales, 1,564 of 50,000 lines look like occasional sellers. Without the days that were fully out of stock, only 176 do. In a 7-day forecast test on 2,004 such lines, scored on fully stocked days, leaving those days out of the history helped every method: TSB went from 45.0% to 42.3% error (WAPE) and from -16% to -4% bias. TSB, Croston (42.3%) and Syntetos-Boylan (42.4%) are nearly tied. Syntetos-Boylan forecasts lowest (-9% bias).

**What to do with it:** Cleaning the history mattered more than the choice of method. In Phase 10, test whether leaving long zero runs out of the training history reduces the low bias for slow sellers.

![Most 'occasional sellers' here were just out of stock](figures/fresh_methods.png)

## How lost sales were estimated

For each product, store and day, the model estimates normal sales from the product-store level, how busy the store was that day and the discount. It then counts the share of a normal day's sales that falls in the out-of-stock hours.

- **Low:** assumes stockout days were like fully stocked days.
- **Middle:** learns from the in-stock hours of every day. Busy days sell out more, so this is higher.
- **High:** also moves towards how busy that day was before the shelf emptied.

To check the method, I hid hours on 10% of fully stocked days, copying real stockout patterns, and compared each estimate with the true sales:

| Method | Bias | Error (WAPE) |
| --- | --- | --- |
| No correction | -100.0% | 100.0% |
| Average of all days, stockouts included | -8.3% | 50.6% |
| Average of fully stocked days | +0.4% | 49.6% |
| Scale up the same day | -0.5% | 61.3% |
| Model, low | +0.0% | 47.0% |
| Model, middle | +11.8% | 50.0% |
| Model, high | +8.9% | 50.4% |

The low estimate has almost no bias on these hidden days. They are quieter than real stockout days, so the truth for real stockouts is probably above the low figure. That cannot be proved here. Any single day's estimate is rough (about half the true amount off, on average), so use totals and not single days.

**Limits:** the estimate covers 6:00 to 22:00 only. Some lost sales probably moved to another product or day, so the retailer lost less than this. The 90 days say nothing about yearly seasons. The publisher chose which 50,000 lines to include, so the shares may not describe all its products.
