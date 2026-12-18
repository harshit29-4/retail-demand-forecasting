# KPI definitions

Every KPI on the [dashboard](../README.md#the-dashboard) and in the [final report](../reports/final_report.md). The SQL is in [sql/05_kpis.sql](../sql/05_kpis.sql). Files are in `outputs/metrics/`.

An **owner** is the role that should act when the number moves. These are the three roles in [problem_statement.md](problem_statement.md), not real people.

**Periods.** Weeks run Saturday to Friday. "This year" is weeks 226 to 277 (23 May 2015 to 20 May 2016). "Last year" is the 52 weeks before. **A line** is one product in one store.

## Sales

| KPI | Definition | Owner | File |
|---|---|---|---|
| Units sold | Units in full weeks | Category manager | `kpi_weekly.csv` |
| Sales value | Units x that week's shelf price | Category manager | `kpi_weekly.csv` |
| Growth on last year | This year / last year - 1 | Category manager | `kpi_growth.csv` |
| Share of sales | Sales value of the store or department / all food | Category manager | `kpi_growth.csv` |
| Product-weeks with no sales | Weeks in which a line on sale sold nothing / all weeks lines were on sale. It may be an empty shelf or no demand | Replenishment planner | `kpi_growth.csv` |
| Price changes | Product-weeks in which the price moved by more than 0.5% / all product-weeks | Category manager | `kpi_growth.csv` |
| Source of growth | Each line sits in one group: new this year, launched last year, 13 or more weeks without a sale in either year, or sold steadily | Category manager | `kpi_growth_sources.csv` |
| From prices, from quantities | Price part: this year's units x change in average price, for lines sold in both years. The rest is the quantity part, with new and stopped lines | Category manager | `kpi_price_and_volume.csv` |

## Forecast

Scored on the final test, weeks 266 to 277.

| KPI | Definition | Owner | File |
|---|---|---|---|
| Forecast error (WAPE) | Sum of misses, ignoring plus or minus / units sold. Always name the level. Misses cancel out when products are added up, so a department has a lower error than a product | Replenishment planner | `kpi_forecast_levels.csv` |
| Forecast bias | Forecast / sold - 1. Below 0 means the forecast is too low | Replenishment planner | `kpi_forecast_levels.csv` |
| Range holds | Share of weeks in which sales fell inside the likely range. The goal is 75% to 85% | Replenishment planner | `kpi_forecast.csv` |

## Stock (simulated)

M5 has no stock or cost records. These come from the Phase 12 simulation, and the costs are assumptions ([assumptions.md](assumptions.md)).

| KPI | Definition | Owner | File |
|---|---|---|---|
| Demand met | 1 - units short / units wanted. Sales stand in for units wanted | Operations lead | `kpi_stock.csv` |
| Service target | The setting we choose: how often the stock should be enough. It is not the same as demand met | Operations lead | `kpi_stock.csv` |
| Weeks of stock | Stock at the end of each week, added up / units wanted | Operations lead | `kpi_stock.csv` |
| Stock at cost | Average stock x shelf price x (1 - margin) | Operations lead | `kpi_stock.csv` |
| Margin lost | Units short x shelf price x margin, scaled to a year | Operations lead | `kpi_attention.csv` |

## Which department needs attention

`kpi_attention.csv` has one row for each of the 30 store departments. A department is marked when it passes a limit:

| Check | Limit | Where the limit comes from |
|---|---|---|
| Units falling | More than 5% down on last year | Our choice |
| Forecast error | Above 10% | The target for department totals in the project plan |
| Forecast bias | More than 5% too high or too low | The bias target in the project plan |
| Often short | Demand met more than 0.5 points below all food, at a 95% target | Our choice |

The limits were written down before the table was first seen, and were not changed. Departments are sorted by the number of limits passed, then by margin lost.

The list says where to look, not what is wrong. One extra limit passed is a small difference, because each check covers only 12 to 52 weeks.

## Checks

`kpi_checks.csv` holds 18 checks: units against raw daily sales, parts against totals, forecast error against the final test, and demand met against Phase 12. `kpis.py` stops if one fails.
