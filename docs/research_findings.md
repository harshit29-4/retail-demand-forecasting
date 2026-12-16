# Research findings

16 December 2026. This is the evidence behind version 2 of [PLAN.md](../PLAN.md). Trial numbers come from quick test scripts on the real M5 food data. They are a guide, not project results. The model and simulation trials did not use the final test weeks (266 to 277).

## 1. Is M5 the right main dataset?

Yes, with a companion. I found no free dataset that has real products, several years, prices, promotions and inventory together. M5 has the long history, and FreshRetailNet-50K has real promotions and stockouts. The full comparison is in [data_sources.md](data_sources.md).

### Checks that passed

| Check | Result |
|---|---|
| Download checksum | Matches Zenodo |
| Calendar | 1,969 days with no gaps |
| Products and stores | 3,049 products, 10 stores, 30,490 series. FOODS has 1,437 products and 14,370 series |
| Units after reshaping | 45,922,427 in both the raw file and the long table |
| Prices | No duplicates or blanks, and no gaps after a product's first week on sale |
| Units sold in weeks with no price | 0, so "no price means not on sale" holds |
| Memory and time | All checks ran in under a minute with DuckDB |

### Problems found

| Finding | Number | What it means |
|---|---|---|
| Very few short price cuts | 0.6% of product-store weeks (cut of 5% or more, back up within 8 weeks) | M5 cannot support a promotion study |
| No sales lift from those cuts | Median sales were 0.89 times the previous 4 weeks | Some cuts may be clearance, or the product may be running out. Another reason not to call them promotions |
| Lasting price cuts look like promotions | Half of the cuts found by the version 1 rule lasted 11 weeks or more | The rule was dropped |
| Zero-sales weeks | 20% of active weeks | Slow sellers need their own methods and reporting |
| Long runs of zeros | 28,733 runs of 4 weeks or more. Sales came back after 26,863 of them | Many could be stockouts or seasonal gaps. The data cannot tell which |
| Fast sellers that stop | 4,293 series averaged 10 or more units a week and then sold nothing for 3 weeks or more | Treating these zeros as "no demand" would teach the model to forecast too low |
| Possibly discontinued | 913 series sold nothing in the 13 weeks up to week 241 | Keep them, but report them separately |
| Short history | 889 series launched after week 190 | Less than a year of data, so no yearly features |
| Odd prices | Lowest is $0.01. 34 food series have a price below 20% of their usual level | Review before building price features |
| Christmas Day | 11 to 20 units in all 10 stores together | Stores are effectively closed. Expect a dip that week |

## 2. Forecasting trial

Scores cover the 6 validation windows (weeks 242 to 265) and all 14,370 series. Lower WAPE is better. Bias below zero means the forecast is too low.

| Method | WAPE | Bias |
|---|---|---|
| **4-week average** | **43.2%** | -1.5% |
| TSB | 45.7% | -1.0% |
| Last week | 46.8% | -1.7% |
| 13-week average | 47.4% | -0.2% |
| SBA | 50.4% | -1.4% |
| Croston | 50.8% | +3.8% |
| Average of all history | 59.5% | +8.7% |
| Same week last year | 63.1% | -5.0% |
| Always zero | 100% | -100% |

The 4-week average is the simple method to beat. Croston's upward bias and SBA's correction both show up here, as the research says they should. "Same week last year" is weak at product level, so yearly patterns are better learned across many products.

### LightGBM against the best simple method

This was one untuned LightGBM model per horizon, with Tweedie objective and basic features. It used the target week's actual price, under the plan's assumption that prices are known 4 weeks ahead.

| Segment | LightGBM WAPE | 4-week average WAPE | LightGBM bias |
|---|---|---|---|
| **All** | **38.5%** | **43.2%** | **-4.5%** |
| 1 week ahead | 33.6% | 37.7% | -1.3% |
| 2 weeks ahead | 37.1% | 41.3% | -5.7% |
| 3 weeks ahead | 41.1% | 46.5% | -6.6% |
| 4 weeks ahead | 42.6% | 47.6% | -4.3% |
| Steady sellers (zero in under 10% of weeks) | 32.2% | 36.0% | -2.7% |
| Medium (10% to 50%) | 49.7% | 56.5% | -5.4% |
| Slow sellers (50% or more) | 51.3% | 55.1% | -18.8% |

- LightGBM was ahead in all 6 windows. The smallest lead was in the last one, 38.7% against 39.0%.
- The 4-week average was also too low for slow sellers (-17.6%), so this is not only a model problem.
- Training for the median instead of the average gave the same WAPE in the first 2 windows (38.0%), but bias went from -1.2% to -5.2%. WAPE alone would have hidden that.
- One full fit took about 90 seconds and memory peaked at 1.4 GB. Memory is not a concern, but time is: one setting across all windows took about 37 minutes.

## 3. Companion data trial

FreshRetailNet-50K was downloaded, and both files match the published checksums.

| Check | Result |
|---|---|
| Training rows | 4,500,000, which is 50,000 series of exactly 90 days, with no duplicates |
| Stores, products, cities | 898, 865, 18 |
| Days discounted by 5% or more | 45% |
| Days with at least one out-of-stock hour | 44% |
| Sales on days discounted by 10% or more | Median 1.49 times near-full-price days, for the same product and store, fully stocked days only |
| Days with zero sales | 74% were out of stock all day. Only 23% were fully in stock |
| Discount recorded as 0 | 16,039 rows. Probably errors or free items, so review them |

It has enough promotions and stockouts for both topics. The zero-sales result matters most: in this data, a zero usually meant an empty shelf, not a lack of demand. That may not carry over to Walmart's range, but it supports treating M5 zeros with care. The 1.49 figure is a rough comparison, not proof that discounts caused the increase.

## 4. Inventory trial

Set-up: 11,998 series with full history, a 2-week lead time, weekly ordering, the 4-week average forecast, and a target of 95% of weeks without a stockout.

| Safety stock method | All products | Slow sellers (zero in at least half of weeks) | Average stock, in weeks of demand |
|---|---|---|---|
| One-week error scaled up | 93.7% | 89.8% | 2.0 |
| Total error over the whole period | 96.3% | 92.6% | 2.7 |
| 95th percentile of past total errors | 96.0% | 92.6% | 2.8 |

- The common shortcut misses the target. The total-error method meets it overall, but holds more stock.
- No method reached 95% for slow sellers.
- My first run had orders arriving a week early, and showed about 99% for every method. This is why the plan now has a timing test.

## 5. What published work says

| Finding | Effect on the plan |
|---|---|
| In M5, the top 50 teams beat the best standard benchmark by 40% at the total level, but by only about 3% at product and product-store level [1] | Compare against strong simple methods, and value the gain through stock results. Our trial used a different measure and weekly data, so the figures cannot be compared directly |
| The top M5 methods did not hold their ranking across other time periods [2] | Use 6 validation windows, not one |
| On four retail datasets, LightGBM did well on fast sellers, promoted lines and long histories. Slow lines were close to even between methods [3] | LightGBM is the main candidate, with separate results for slow sellers |
| Better accuracy does not always mean better stock results. This study covered spare parts, not groceries [4] | Compare policies in the simulation, not only accuracy scores |
| Absolute-error measures reward the median, which can be zero for slow sellers [5] | Use a bias limit beside WAPE, and train for the average |
| SBA has good evidence as a correction to Croston. TSB handles products that stop selling [6] | Include all three |
| Adding up one-week error variance ignores that errors within a lead time are related [7] | Use total error over the period |

Newer pretrained forecasting models such as Chronos-2 gave mixed results against LightGBM in the projects I found. They are left as an optional extra.

## 6. Not confirmed

- The roadmap topic names and six topic explanations were reviewed while signed in. The rest of the explanations were not opened.
- I read the M5 paper's results section [1] and the summaries of [3] and [4]. For [2], [5], [6] and [7] I relied on search summaries.

## Sources

1. Makridakis, Spiliotis and Assimakopoulos, [M5 accuracy competition: results, findings and conclusions](https://statmodeling.stat.columbia.edu/wp-content/uploads/2021/10/M5_accuracy_competition.pdf)
2. Ma and Fildes, [The performance of the global bottom-up approach in the M5 accuracy competition](https://eprints.lancs.ac.uk/id/eprint/159736)
3. Iyer and Dabbeeru, [Forecasting Retail Sales at Every Grain](https://arxiv.org/abs/2610.25170) (preprint)
4. Fukuhara and others, [Bridging Forecast Accuracy and Inventory KPIs](https://arxiv.org/abs/2601.21844) (preprint)
5. Hewamalage and others, [Forecast Evaluation for Data Scientists](https://arxiv.org/pdf/2203.10716)
6. Babai, Syntetos and Teunter, [Intermittent demand forecasting study](https://orca.cardiff.ac.uk/id/eprint/73482/1/2%20Babai%20et%20al%20%282014%20-%20IJPE%29.pdf)
7. Prak, Teunter and Syntetos, [On the calculation of safety stocks when demand is forecasted](https://orca.cardiff.ac.uk/id/eprint/92130/1/OnTheCalculationOfSafetyStocks.pdf)
8. Wang and others, [FreshRetailNet-50K](https://arxiv.org/abs/2505.16319)
