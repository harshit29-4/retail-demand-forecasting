# Results tables: store CA_1

Created by `run_pipeline.py`. All scores use validation weeks 242 to 265. The final test weeks are unused.

## Data

- 1,437 product-store series and 5,205,247 units up to week 265.
- 9,690 runs of zero-sales weeks started by week 241. Of these, 1,133 lasted 3 weeks or more in products that had been selling 10 or more units a week. They are possible stockouts, not confirmed ones.

## Simple forecasts

| Method | WAPE | Bias | MAE (units) | RMSE (units) |
| --- | --- | --- | --- | --- |
| 4-week average | 42.0% | +0.4% | 5.63 | 14.12 |
| Last week | 44.8% | +0.0% | 6.01 | 13.56 |
| Product-store average | 60.2% | +19.5% | 8.08 | 17.54 |
| Same week last year | 63.1% | +8.5% | 8.47 | 17.92 |
| Department median | 83.1% | -48.4% | 11.14 | 26.68 |
| Always zero | 100.0% | -100.0% | 13.41 | 29.25 |

![Forecast error by method](figures/one_store_baselines.png)

### 4-week average, by weeks ahead

| Weeks ahead | WAPE | Bias | MAE (units) | RMSE (units) |
| --- | --- | --- | --- | --- |
| 1 | 36.9% | -1.6% | 5.05 | 12.42 |
| 2 | 41.0% | -1.1% | 5.58 | 13.76 |
| 3 | 45.2% | +1.2% | 6.00 | 15.41 |
| 4 | 45.2% | +3.0% | 5.90 | 14.72 |

### 4-week average, by type of product

| Type | WAPE | Bias | MAE (units) | RMSE (units) |
| --- | --- | --- | --- | --- |
| steady | 34.4% | +0.9% | 5.92 | 12.58 |
| slow | 51.7% | -17.4% | 4.07 | 11.92 |
| new | 56.2% | +13.7% | 2.27 | 2.91 |
| medium | 56.4% | +1.6% | 5.58 | 16.10 |

Steady products had zero sales in under 10% of weeks in the year before the test windows, medium in 10% to 50%, and slow in 50% or more. "New" products had no sales history at week 241.

### 4-week average, by department

| Department | WAPE | Bias | MAE (units) | RMSE (units) |
| --- | --- | --- | --- | --- |
| FOODS_3 | 40.5% | +0.5% | 6.70 | 17.48 |
| FOODS_2 | 43.4% | +0.2% | 3.92 | 7.16 |
| FOODS_1 | 49.8% | -0.1% | 4.75 | 8.26 |

### 4-week average, by validation window

| Last known week | WAPE | Bias | MAE (units) | RMSE (units) |
| --- | --- | --- | --- | --- |
| 241 | 40.2% | -3.3% | 5.95 | 14.26 |
| 245 | 45.1% | +7.5% | 6.20 | 16.10 |
| 249 | 43.5% | +10.0% | 5.44 | 13.35 |
| 253 | 43.5% | +1.8% | 5.34 | 15.93 |
| 257 | 43.8% | -6.5% | 5.75 | 14.02 |
| 261 | 36.6% | -6.1% | 5.12 | 10.30 |

![Actual against forecast](figures/one_store_forecasts.png)

## Stock simulation, 2-week lead time

1,258 of 1,437 series were simulated. 95 were too new to measure forecast error, and 84 had stopped selling. Costs cover 21 weeks and rest on placeholder assumptions, so use them only to compare policies.

| Policy | Setting | Units short | Demand not met | Weeks without a stockout | Average stock (weeks of demand) | Holding cost | Lost margin |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4-week average | 90% target | 9,211 | 2.5% | 96.5% | 2.6 | $8,391 | $6,807 |
| 4-week average | 95% target | 5,999 | 1.6% | 98.0% | 3.1 | $9,950 | $4,158 |
| 4-week average | 98% target | 3,820 | 1.0% | 98.9% | 3.7 | $11,837 | $2,455 |
| Fixed rule | 3.5 weeks of cover | 38,868 | 10.4% | 84.0% | 1.5 | $4,857 | $31,681 |
| Fixed rule | 4 weeks of cover | 27,491 | 7.4% | 88.7% | 1.9 | $6,258 | $22,747 |
| Fixed rule | 5 weeks of cover | 14,992 | 4.0% | 94.0% | 2.9 | $9,426 | $13,023 |
| Fixed rule | 6 weeks of cover | 8,921 | 2.4% | 96.6% | 3.9 | $12,795 | $8,238 |

![Stock against missed demand](figures/one_store_stock_policies.png)

### By lead time, 4-week average at the 95% target

| Policy | Setting | Units short | Demand not met | Weeks without a stockout | Average stock (weeks of demand) | Holding cost | Lost margin |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4-week average | lead time 1 | 5,420 | 1.4% | 98.0% | 2.1 | $7,342 | $3,912 |
| 4-week average | lead time 2 | 5,999 | 1.6% | 98.0% | 3.1 | $9,950 | $4,158 |
| 4-week average | lead time 3 | 6,111 | 1.7% | 98.1% | 4.2 | $12,487 | $4,128 |

### By type of product, 4-week average at the 95% target

| Policy | Setting | Units short | Demand not met | Weeks without a stockout | Average stock (weeks of demand) | Holding cost | Lost margin |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4-week average | steady | 4,196 | 1.7% | 97.7% | 2.2 | $4,894 | $2,513 |
| 4-week average | medium | 1,563 | 1.4% | 98.3% | 5.2 | $4,725 | $1,386 |
| 4-week average | slow | 240 | 2.9% | 97.7% | 3.6 | $331 | $259 |
