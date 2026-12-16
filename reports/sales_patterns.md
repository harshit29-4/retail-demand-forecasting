# Sales patterns in M5 food data

Created by `src/demand_forecast/patterns.py`. Uses training weeks 1 to 241 only, for all 10 stores. The validation and final test weeks were not used. Tables are in `outputs/metrics/patterns_*.csv`.

These are patterns, not proof of cause. A zero-sales week may mean no stock or no demand, and M5 cannot tell which.

## 1. Food sales stopped growing in 2013. Only the range kept growing

Weekly units rose from 131,303 in year 1 to 172,778 in year 3, then stayed level (173,098 in the part of year 5 seen). Over the same time the number of product-store lines on sale went from 7,084 to 14,117, so each line sells less: 12.3 units a week against 18.5.

**For the model:** Do not add a general growth trend. Use each line's recent level and its weeks since launch.

![Food sales stopped growing in 2013. Only the range kept growing](figures/patterns_growth.png)

## 2. 4 of 10 stores had a sudden, lasting jump in sales

Comparing the 13 weeks after with the 13 weeks before: WI_1 +101% (week 92), WI_2 +91% (week 71), CA_2 +81% (week 228), WI_3 -21% (week 116). New products are only part of it. In CA_2, products already on sale rose 67%. The data does not say why. A store refit or extension is a guess.

**For the model:** CA_2 matters most: it jumped 14 weeks before the validation weeks, so its sales from a year ago are far too low. Let recent weeks outweigh last year's, and check CA_2's bias separately.

![4 of 10 stores had a sudden, lasting jump in sales](figures/patterns_stores.png)

## 3. Yearly seasons are clear for a department and almost invisible for one product

This year's swings match last year's with a correlation of 0.64 for a whole department, but 0.05 for one product in one store (1 is a perfect match, 0 is none). FOODS_3 peaks in June (+11%) and is lowest in December (-7%). FOODS_2 is lowest in April (-9%). Each month rests on only 3 or 4 years.

**For the model:** Let the model learn week-of-year by department. Expect little from the same week last year for a single product.

![Yearly seasons are clear for a department and almost invisible for one product](figures/patterns_yearly_signal.png)

## 4. Food assistance (SNAP) days are the strongest calendar effect

After removing the normal start-of-month rise, food sales on SNAP days are 5% higher in California, 11% in Texas and 22% in Wisconsin. A simple comparison overstates this (9%, 16% and 27%). Non-food sales, which SNAP cannot pay for, barely move (-1% to +1%), which supports SNAP as the reason. Each extra SNAP day in a week goes with 1.2%, 2.0% and 4.2% more weekly food sales.

**For the model:** SNAP days per week is a must-have feature, and it must be allowed to differ by state. The dates are known in advance.

![Food assistance (SNAP) days are the strongest calendar effect](figures/patterns_snap.png)

## 5. Most holiday swings are really the time of month

Super Bowl week looks 10% busier than the weeks around it, but 3% once SNAP days and time of month are removed. Memorial Day goes from -12% to -2%. What remains: Christmas week -8%, the week before Christmas +5% and the week before Easter +6%. The weeks before Presidents' Day, Father's Day and Labor Day also look about 5% higher, with wider ranges. Each event has only 4 or 5 years behind it.

**For the model:** Use flags for Christmas week, the week before Christmas and the week before Easter. Weeks start on Saturday, so shopping for a Sunday event falls mostly in the week before. Treat the other events as optional.

![Most holiday swings are really the time of month](figures/patterns_events.png)

## 6. Half of all zero-sales weeks sit inside gaps of 13 weeks or more

Gaps that long are 9% of the runs but 52% of the zero weeks, and 91% ended with sales returning by week 241. When a fast seller stops for 3 weeks or more, on average 74% of the other stores selling it also show zero, against 21% in a normal week. That points to causes shared by stores, such as supply, season or range decisions, more than an empty shelf in one store. After a gap, sales restart at about 81% to 86% of their old level.

**For the model:** Add weeks since last sale, the share of other stores with zero sales, and the sales level before the gap, all known at the forecast date. Otherwise a 4-week average forecasts zero when the product comes back.

![Half of all zero-sales weeks sit inside gaps of 13 weeks or more](figures/patterns_zero_runs.png)

## 7. Many 'slow sellers' are steady products with long gaps

56% of lines are smooth and bring 76% of units. Intermittent and lumpy lines are 37% of lines and 16% of units, and 73% of the intermittent ones had a gap of 13 weeks or more. The top 20% of lines make 66% of units.

**For the model:** Croston-type methods assume sales that come and go at random, so expect them to fit many of these lines poorly. Score lines with long gaps separately from truly irregular ones.

![Many 'slow sellers' are steady products with long gaps](figures/patterns_classes.png)

## 8. Prices rarely move, and only small and medium cuts go with clearly higher sales

Prices move in 1.7% of product-store weeks, usually in one or a few stores. Against stores that kept their price, cuts under 10% go with +13% units and cuts of 10% to 20% with +21%. Cuts of 20% or more go with only +4%. Those are mostly short markdowns: 82% were reversed within 8 weeks, and 64% were in Texas. Small price rises also go with +4%, so treat differences of about 5% as noise.

**For the model:** Keep the price features but expect a small gain. Let the effect bend rather than follow a straight line, and do not read any of this as a promotion effect.

![Prices rarely move, and only small and medium cuts go with clearly higher sales](figures/patterns_prices.png)

## How the main comparisons work

- **SNAP:** the three states pay SNAP on different dates. The method compares the same date across states, after allowing for each store's usual level that month and its weekday pattern. As a check using only days 1 to 15 within one state, see `notebooks/02_business_drivers.ipynb`.
- **Events:** a regression on weekly sales per state, with SNAP days and time of month included. The ranges rest on 4 or 5 years per event, so they are rough.
- **Prices:** each change is compared with the same product in the same week in at least 2 stores whose price did not move. Changes without such a match are left out.
- **Zero runs:** rebuilt from training weeks only. The pipeline's `zero_runs` table looks past them.
