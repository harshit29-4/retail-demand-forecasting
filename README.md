# Retail Demand Forecasting

Weekly product demand forecasts for 10 Walmart stores, and a simulation of how better forecasts change stockouts and inventory cost.

**Status:** plan version 2 is ready. The environment is set up, and both datasets are downloaded and checked. The one-store version runs from raw data to a stock simulation, using simple forecasts. The sales patterns analysis (all 10 stores) and the promotion and stockout study are done. The forecasting model is chosen and frozen. The one-time final test is done. On 12 unseen weeks, the model had 33.2% error for one product in one store in one week, against 36.9% for the best simple forecast. For a department in a store the error was 5.7%. An add-on called matching totals was chosen before the test, scored 6.0%, and was dropped afterwards. In a stock simulation, ordering from the model needed about 10% to 12% less stock than ordering from the 4-week average, for the same share of demand met. The KPIs, the dashboard, the executive summary and the final report are done. Next is a clean rebuild of the whole project.

## Start here

- [reports/executive_summary.md](reports/executive_summary.md): **the answer on one page**
- `app/`: **the dashboard**. Start it with `python -m streamlit run app/streamlit_app.py`
- `dashboard/index.html`: an older one-file version of the dashboard that opens with a double-click
- [reports/final_report.md](reports/final_report.md): the full story, with evidence and assumptions kept apart
- [docs/kpi_definitions.md](docs/kpi_definitions.md) and [sql/05_kpis.sql](sql/05_kpis.sql): every KPI, its owner and its SQL
- [HANDOFF.md](HANDOFF.md): current state, numbers so far and known traps
- [PLAN.md](PLAN.md): the full plan, phase by phase
- [reports/one_store_report.md](reports/one_store_report.md): first results
- [reports/sales_patterns.md](reports/sales_patterns.md): 8 findings about how sales behave, with charts
- [reports/promotions_and_stockouts.md](reports/promotions_and_stockouts.md): 7 findings from the fresh food data
- [reports/model_first_version.md](reports/model_first_version.md): the first machine learning model
- [reports/model_final_version.md](reports/model_final_version.md): the final model, the methods it beat, and its likely range
- [reports/forecast_error.md](reports/forecast_error.md): how large the error is at each planning level, and what lowered it
- [reports/final_test.md](reports/final_test.md): **the final test**, what the misses cost, and where to trust the forecast
- [reports/stock_simulation.md](reports/stock_simulation.md): **how much to order**, and what better service costs (simulated)
- [reports/error_analysis.md](reports/error_analysis.md): which products, stores and weeks the forecast misses, and why
- [docs/problem_statement.md](docs/problem_statement.md) and [docs/data_dictionary.md](docs/data_dictionary.md)
- [docs/research_findings.md](docs/research_findings.md): research, trial results and sources
- [docs/roadmap_checklist.md](docs/roadmap_checklist.md): all 168 roadmap topics, to tick off
- [docs/data_sources.md](docs/data_sources.md): the dataset, license and version record
- [docs/assumptions.md](docs/assumptions.md): what we assume and why
- [config/config.yaml](config/config.yaml): scope, splits and settings

## Folders

| Folder | Contents |
|---|---|
| `config/` | Project settings |
| `data/raw/` | Original files, never edited |
| `data/interim/` | DuckDB database and partly processed tables |
| `data/processed/` | Final weekly dataset |
| `docs/` | Sources, assumptions, data dictionary |
| `sql/` | Table definitions and checks |
| `src/demand_forecast/` | Python code |
| `notebooks/` | Analysis notebooks |
| `models/` | Saved models |
| `outputs/forecasts/`, `outputs/metrics/` | Forecasts and scores |
| `reports/`, `reports/figures/` | Reports and charts |
| `app/` | The Streamlit dashboard and the small summary tables it reads |
| `dashboard/` | The older one-file dashboard and its template |
| `tests/` | Automated tests |

Git ignores the contents of `data/`, `models/` and `outputs/forecasts/`.

## Setup (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock.txt
```

## Run

```powershell
python run_pipeline.py
```

This downloads the data if needed, checks it, and rebuilds every table and chart for store CA_1. Add `--all-stores` for all 10 stores. Each run replaces the database and weekly dataset with the stores it covers.

Run the tests with:

```powershell
python -m pytest
```

## Data credit

FreshRetailNet-50K by Dingdong-Inc, [Hugging Face](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K), CC BY 4.0.

M5 Forecasting Accuracy dataset, [Zenodo record 12636070](https://zenodo.org/records/12636070), taken from the Kaggle M5 competition. Used here for non-commercial learning. The raw files are not included in this repository.
