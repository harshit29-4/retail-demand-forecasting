# Results tables: 10 stores

Created by `run_pipeline.py`. All scores use validation weeks 242 to 265. The final test weeks are unused.

## Data

- 14,370 product-store series and 43,444,185 units up to week 265.
- 118,618 runs of zero-sales weeks started by week 241. Of these, 8,407 lasted 3 weeks or more in products that had been selling 10 or more units a week. They are possible stockouts, not confirmed ones.

## Simple forecasts

| Method | WAPE | Bias | MAE (units) | RMSE (units) |
| --- | --- | --- | --- | --- |
| 4-week average | 43.1% | -1.5% | 5.36 | 14.29 |
| Last week | 46.8% | -1.6% | 5.81 | 14.43 |
| Product-store average | 59.5% | +8.7% | 7.38 | 17.19 |
| Same week last year | 63.1% | -5.0% | 7.84 | 17.85 |
| Department median | 85.6% | -54.3% | 10.63 | 28.46 |
| Always zero | 100.0% | -100.0% | 12.42 | 30.34 |

![Forecast error by method](figures/all_stores_baselines.png)

### 4-week average, by weeks ahead

| Weeks ahead | WAPE | Bias | MAE (units) | RMSE (units) |
| --- | --- | --- | --- | --- |
| 1 | 37.7% | -4.0% | 4.81 | 12.47 |
| 2 | 41.3% | -4.7% | 5.30 | 14.29 |
| 3 | 46.5% | +1.7% | 5.59 | 14.86 |
| 4 | 47.5% | +1.3% | 5.74 | 15.36 |

### 4-week average, by type of product

| Type | WAPE | Bias | MAE (units) | RMSE (units) |
| --- | --- | --- | --- | --- |
| steady | 36.0% | -0.1% | 6.37 | 15.24 |
| new | 49.7% | -2.8% | 3.00 | 4.23 |
| slow | 55.1% | -17.6% | 3.61 | 10.32 |
| medium | 56.5% | -1.2% | 4.78 | 14.22 |

Steady products had zero sales in under 10% of weeks in the year before the test windows, medium in 10% to 50%, and slow in 50% or more. "New" products had no sales history at week 241.

### 4-week average, by department

| Department | WAPE | Bias | MAE (units) | RMSE (units) |
| --- | --- | --- | --- | --- |
| FOODS_3 | 42.1% | -1.3% | 6.13 | 17.37 |
| FOODS_2 | 43.9% | -2.9% | 4.14 | 8.17 |
| FOODS_1 | 47.7% | -0.2% | 4.66 | 9.18 |

### 4-week average, by validation window

| Last known week | WAPE | Bias | MAE (units) | RMSE (units) |
| --- | --- | --- | --- | --- |
| 241 | 41.4% | -4.4% | 5.41 | 13.62 |
| 245 | 45.0% | +6.1% | 5.54 | 13.48 |
| 249 | 43.6% | +6.2% | 5.05 | 12.56 |
| 253 | 45.0% | +1.4% | 5.14 | 16.52 |
| 257 | 45.6% | -9.3% | 5.73 | 16.55 |
| 261 | 38.9% | -7.4% | 5.29 | 12.36 |

![Actual against forecast](figures/all_stores_forecasts.png)

## Stock simulation, 2-week lead time

12,289 of 14,370 series were simulated. 1,229 were too new to measure forecast error, and 852 had stopped selling. Costs cover 21 weeks and rest on placeholder assumptions, so use them only to compare policies.

| Policy | Setting | Units short | Demand not met | Weeks without a stockout | Average stock (weeks of demand) | Holding cost | Lost margin |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4-week average | 90% target | 99,889 | 2.9% | 96.4% | 2.4 | $70,860 | $78,746 |
| 4-week average | 95% target | 65,849 | 1.9% | 97.8% | 2.9 | $84,000 | $52,277 |
| 4-week average | 98% target | 41,654 | 1.2% | 98.7% | 3.4 | $99,711 | $32,693 |
| Fixed rule | 3.5 weeks of cover | 512,934 | 15.1% | 81.0% | 1.3 | $36,504 | $414,792 |
| Fixed rule | 4 weeks of cover | 375,604 | 11.0% | 85.7% | 1.6 | $46,626 | $307,285 |
| Fixed rule | 5 weeks of cover | 212,153 | 6.2% | 91.9% | 2.4 | $70,477 | $177,747 |
| Fixed rule | 6 weeks of cover | 132,808 | 3.9% | 95.0% | 3.3 | $96,790 | $113,954 |

![Stock against missed demand](figures/all_stores_stock_policies.png)

### By lead time, 4-week average at the 95% target

| Policy | Setting | Units short | Demand not met | Weeks without a stockout | Average stock (weeks of demand) | Holding cost | Lost margin |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4-week average | lead time 1 | 60,993 | 1.7% | 97.7% | 2.0 | $63,123 | $48,228 |
| 4-week average | lead time 2 | 65,849 | 1.9% | 97.8% | 2.9 | $84,000 | $52,277 |
| 4-week average | lead time 3 | 65,148 | 2.0% | 97.9% | 3.8 | $104,103 | $50,637 |

### By type of product, 4-week average at the 95% target

| Policy | Setting | Units short | Demand not met | Weeks without a stockout | Average stock (weeks of demand) | Holding cost | Lost margin |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4-week average | steady | 43,544 | 1.9% | 97.4% | 2.1 | $41,561 | $30,792 |
| 4-week average | medium | 17,874 | 1.8% | 98.2% | 4.7 | $37,921 | $15,736 |
| 4-week average | slow | 4,431 | 4.3% | 97.3% | 4.1 | $4,518 | $5,750 |
