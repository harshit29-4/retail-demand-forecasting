# Retail demand forecasting

**How much should 10 Walmart stores order each week, and where should managers look first?** A data analyst project that goes from 5 years of daily sales to an ordering recommendation, with SQL, Python and a Streamlit dashboard.

**[Open the live dashboard](https://walmart-demand-forecasts.streamlit.app/)**. It sleeps after 12 hours without visitors, so the first visit may take a minute to wake it.

![The Overview page of the dashboard](docs/images/dashboard.png)

**Contents:** [Answer](#the-answer) · [Key findings](#key-findings) · [Dashboard](#the-dashboard) · [How it works](#how-it-works) · [How it was made](#how-it-was-made) · [Limits](#what-to-keep-in-mind) · [Run it yourself](#run-the-full-pipeline) · [Data and licence](#data-and-licence)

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

Each page opens with its answer in one sentence. The state, store, department and sales speed filters work on every page but About, and the answer changes with them.

| Page | Question it answers | What it does |
|---|---|---|
| Overview | Where should I look first? | Shows five key numbers and ranks the 30 store departments by how many limits they pass |
| Sales | What changed, and why? | Splits the yearly change by product group, and shows the effect of food assistance days, holidays and prices |
| Forecast | Can I trust the forecast? | Compares units sold with the forecast and with a 4-week average, by store, department and product |
| Stock planner | How much stock do we need? | Lets you set a service target, margin and holding cost, and shows what better service costs |
| About | How does it work? | Explains each page, the forecast, the stock simulation and the limits |

| Forecast | Stock planner |
|---|---|
| ![The Forecast page](docs/images/forecast.png) | ![The Stock planner page](docs/images/stock_planner.png) |

It runs from the small summary tables in `app/data/`, so you do not need the raw data. With Python 3.13:

```
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

## How it works

```mermaid
flowchart LR
    A[Raw daily sales<br>5 years, 10 stores] --> B[SQL database<br>11 quality checks]
    B --> C[Weekly sales<br>3.1 million rows]
    C --> D[Forecast<br>1 to 4 weeks ahead]
    D --> E[Stock simulation<br>weekly orders]
    C --> F[KPIs in SQL<br>18 checks]
    D --> F
    E --> F
    F --> G[Dashboard<br>and reports]
```

**The forecast.** For each of 14,370 lines (one product in one store), a LightGBM model gets 72 facts known at that moment, such as recent sales, price, holidays and sales in other stores. There is one model for each week ahead, and each is the average of three runs. It was compared with simple averages, methods for slow sellers, exponential smoothing, ridge regression, random forest and seasonal ARIMA on past weeks, some of them on a sample because they are slow. The comparison with a 4-week average stays visible everywhere, because a model is only useful if it beats something simple.

**The stock simulation.** Every week each store orders up to a level: the forecast for the next 3 weeks plus safety stock. The safety stock comes from how far past forecasts missed. Running the same weeks with both methods shows what the better forecast is worth in stock and lost sales.

**How mistakes are caught.** One test scrambles all future sales and checks that no forecast moves. The final test rules were written before the result was known. Automated tests also compare the dashboard with the KPI tables.

## How it was made

| Step | What was done | Skills | Where |
|---|---|---|---|
| Clean | Star schema in DuckDB, 11 data quality checks | SQL, data modelling | [sql/](sql), [data quality report](reports/data_quality_report.md) |
| Explore | What moves sales: stores, food assistance days, holidays, prices | SQL, pandas, statistics | [sales patterns](reports/sales_patterns.md), [notebooks/](notebooks) |
| Add a second dataset | Promotions and empty shelves, from fresh food in China | Causal comparison | [promotions and stockouts](reports/promotions_and_stockouts.md) |
| Forecast | LightGBM against simple and classic methods, on past weeks only | Machine learning, backtesting | [model report](reports/model_final_version.md) |
| Test | One final test, with its rules written before the result | Error analysis | [rules](docs/final_test_rules.md), [final test](reports/final_test.md), [error analysis](reports/error_analysis.md) |
| Simulate | Weekly ordering, safety stock and the cost of better service | NumPy, inventory planning | [stock simulation](reports/stock_simulation.md) |
| Report | KPIs, executive summary and dashboard | SQL, Streamlit, writing | [KPI SQL](sql/05_kpis.sql), [KPI definitions](docs/kpi_definitions.md), [app/](app) |

**Tools:** SQL (DuckDB), Python (pandas, LightGBM, statsmodels), Streamlit, pytest, GitHub Actions. Built with Claude as a coding assistant.

## What to keep in mind

- **Sales are not demand.** An empty shelf looks like zero demand in this data.
- **Stock results are simulated.** The data has no stock, margin or cost records, so costs are [assumptions](docs/assumptions.md).
- **Two choices were made after seeing results.** One forecast step was dropped after the final test, and the safety stock method changed after the first simulation. No weeks are a fully clean check of the stock saving.
- **The likely range around each forecast is too wide.** It was meant to hold sales in 75% to 85% of weeks, and held them in 88.6%.
- The final test covers 12 spring weeks and says nothing about Christmas. The data ends in May 2016.

## Run the full pipeline

Needs Python 3.13. The first run downloads the two datasets.

```
python -m venv .venv
.venv\Scripts\activate            # Windows. On Mac or Linux: source .venv/bin/activate
pip install -r requirements.txt
$env:PYTHONPATH = "src"           # Windows PowerShell. On Mac or Linux: export PYTHONPATH=src
python -m demand_forecast.rebuild
```

This runs all 24 steps, from the raw files to the reports, the app data and the tests, and then compares every result with the published one. It takes about 6 hours, mostly to train the model at 10 points in time, and can be started again where it stopped. On 18 December a run in a new folder and a new environment gave the same results. `python run_pipeline.py --all-stores` runs only the first part: the database, the weekly dataset and the simple forecasts. Tests that need the raw data are skipped if it is missing. [requirements.lock.txt](requirements.lock.txt) has the exact versions used on Windows.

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
