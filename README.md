# Retail demand forecasting

**How much should 10 Walmart stores order each week, and where should managers look first?** A data analyst project that goes from 5 years of daily sales to an ordering recommendation, with SQL, Python and a Streamlit dashboard.

![The Overview page of the dashboard](docs/images/dashboard.png)

## The answer

**Order from the weekly forecast, and start with a 90% service target.** In a simulation, ordering from the forecast needed about 10% to 12% less stock than ordering from a 4-week average, with the same share of demand met.

| Measure | Result | Compared with |
|---|---|---|
| Forecast error, one product in one store | 33.2% | 36.9% with a 4-week average |
| Forecast error, one department in one store | 5.7% | 7.5% with a 4-week average |
| Stock needed for the same demand met (simulated) | 10% to 12% less | ordering from a 4-week average |

Error is the total miss as a share of units sold, for one week. It was measured once, on 12 weeks kept aside until the end. The 5.7% belongs to the version kept after that test. The version picked before it scored 6.0%.

## Key findings

1. **The growth is narrow.** Units grew 8.1% in a year, and one store, CA_2, brought 55% of that. Without it, growth was 3.9%.
2. **Two stores need attention first.** WI_2 and CA_2 are the only stores where every department is past at least one limit for sales, forecast or stock. In CA_2, the simple average still beats the forecast for department and store totals.
3. **The largest misses are about communication, not the model.** Paused and returning products caused 14 of the 20 largest. Buyers could tell planners about these in advance.

Read more: [executive summary](reports/executive_summary.md) (1 page) or [final report](reports/final_report.md).

## The dashboard

Five pages, each opening with the answer in one sentence: Overview, Sales, Forecast, Stock planner and About. In the Stock planner you can try your own service target, margin and holding cost.

It runs from the small summary tables in `app/data/`, so you do not need the raw data:

```
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

## How it was made

| Step | What was done | Where |
|---|---|---|
| Clean | Star schema in DuckDB, 11 data quality checks | [sql/](sql), [data quality report](reports/data_quality_report.md) |
| Explore | What moves sales: stores, food assistance days, holidays, prices | [sales patterns](reports/sales_patterns.md), [notebooks/](notebooks) |
| Compare datasets | Promotions and empty shelves in a second dataset, from China | [promotions and stockouts](reports/promotions_and_stockouts.md) |
| Forecast | LightGBM against simple forecasts, on past weeks only | [model report](reports/model_final_version.md) |
| Test | One final test, with its rules written before the result | [rules](docs/final_test_rules.md), [final test](reports/final_test.md), [error analysis](reports/error_analysis.md) |
| Simulate | Weekly ordering, safety stock and the cost of better service | [stock simulation](reports/stock_simulation.md) |
| Report | KPIs in SQL, with 18 checks against the raw data and earlier results | [KPI SQL](sql/05_kpis.sql), [KPI definitions](docs/kpi_definitions.md) |

**Tools:** SQL (DuckDB), Python (pandas, LightGBM, statsmodels), Streamlit, pytest, GitHub Actions. Built with Claude as a coding assistant.

## What to keep in mind

- **Sales are not demand.** An empty shelf looks like zero demand in this data.
- **Stock results are simulated.** The data has no stock, margin or cost records, so costs are [assumptions](docs/assumptions.md).
- **Two choices were made after seeing results.** One forecast step was dropped after the final test, and the safety stock method changed after the first simulation. No weeks are a fully clean check of the stock saving.
- The final test covers 12 spring weeks and says nothing about Christmas. The data ends in May 2016.

## Run the full pipeline

Needs Python 3.13. The first run downloads the two datasets.

```
python -m venv .venv
.venv\Scripts\activate            # Windows. On Mac or Linux: source .venv/bin/activate
pip install -r requirements.txt
python run_pipeline.py --all-stores
python -m pytest
```

This rebuilds the database, the weekly dataset and the simple forecasts. The model, the stock simulation and the KPIs are separate steps in `src/demand_forecast/`. Tests that need the raw data are skipped if it is missing. [requirements.lock.txt](requirements.lock.txt) has the exact versions used on Windows.

| Folder | Contents |
|---|---|
| `app/` | Streamlit dashboard and its summary tables |
| `sql/` | Data model, error analysis, stock measures and KPIs |
| `src/demand_forecast/` | Python code |
| `notebooks/` | Analysis notebooks |
| `reports/` | Reports and charts |
| `outputs/metrics/` | Result tables that the reports are built from |
| `docs/` | Data sources, assumptions, KPI definitions, test rules |
| `tests/` | Automated tests |

[PLAN.md](PLAN.md) has the full plan. It follows the roadmap.sh [Data Analyst Project](https://roadmap.sh/ai/roadmap/data-analyst-project?fl=0), and the [checklist](docs/roadmap_checklist.md) shows how each topic is covered.

## Data and licence

- **M5 Forecasting Accuracy:** Walmart sales data from the [Kaggle competition](https://www.kaggle.com/competitions/m5-forecasting-accuracy), downloaded from [Zenodo](https://zenodo.org/records/12636070). Used here for non-commercial learning only. The original files are not in this repository, and Walmart did not make or check this project.
- **FreshRetailNet-50K:** by Dingdong-Inc, from [Hugging Face](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K), CC BY 4.0.

The code is under the [MIT licence](LICENSE). The licence does not cover the data.
