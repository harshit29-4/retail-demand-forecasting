"""Run the project from raw data to results.

python run_pipeline.py              one store (dev_stores in config.yaml)
python run_pipeline.py --all-stores every store

Only validation weeks are scored. The final test weeks are never loaded into the backtest.
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import pandas as pd

from demand_forecast import backtest, download, policies, prepare, quality, report
from demand_forecast.baselines import BASELINES
from demand_forecast.build_db import build
from demand_forecast.config import METRICS, PROCESSED, last_validation_week, load_config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all-stores", action="store_true")
    cfg = load_config()
    all_stores = parser.parse_args().all_stores
    stores = cfg["scope"]["stores"] if all_stores else cfg["scope"]["dev_stores"]
    tag = "all_stores" if all_stores else "one_store"
    label = f"{len(stores)} stores" if len(stores) > 1 else f"store {stores[0]}"
    start = time.time()
    step = lambda text: print(f"[{time.time() - start:4.0f}s] {text}", flush=True)

    step("Checking raw files")
    download.main()
    step(f"Building the database for {label}")
    con = build(cfg, stores)
    step("Checking data quality")
    checks = quality.run(con, cfg, stores)
    step(f"All {len(checks)} checks passed. Building the weekly dataset")
    weekly = prepare.prepare(con, cfg)
    dates = con.execute("SELECT week, week_start FROM dim_week").df().set_index("week")["week_start"]
    con.close()

    last_week = last_validation_week(cfg)
    origins, horizon = cfg["splits"]["validation_origins"], cfg["forecast"]["horizon_weeks"]
    step(f"Backtesting {len(BASELINES)} simple methods on weeks {min(origins) + 1} to {last_week}")
    sales, info = backtest.sales_matrix(weekly, last_week)
    results = backtest.run_backtest(sales, info, BASELINES, origins, horizon)
    METRICS.mkdir(parents=True, exist_ok=True)
    scores = {by: backtest.score(results, ["model", by] if by != "model" else ["model"])
              for by in ("model", "horizon", "demand_type", "dept_id", "store_id", "origin")}
    pd.concat([s.rename(columns={by: "segment"}).assign(segment_type=by) if by != "model"
               else s.assign(segment_type="overall", segment="all") for by, s in scores.items()]
              ).to_csv(METRICS / f"baselines_{tag}.csv", index=False)
    overall = scores["model"]
    best = overall.loc[overall["wape"].idxmin(), "model"]

    step(f"Best simple method: {best}. Simulating stock")
    price = (weekly[weekly["week"] <= min(origins)].groupby(backtest.KEYS)["sell_price"].last()
             .reindex(sales.index))
    types = backtest.demand_type(sales, min(origins))
    tables, segments = [], []
    for lead in cfg["inventory"]["lead_time_weeks"]["test"]:
        t, s, counts = policies.compare(sales, price, types, cfg, lead, last_week)
        tables.append(t), segments.append(s)
    policy, segment = pd.concat(tables), pd.concat(segments)
    policy.to_csv(METRICS / f"inventory_{tag}.csv", index=False)
    segment.to_csv(METRICS / f"inventory_segments_{tag}.csv", index=False)
    results.to_parquet(METRICS.parent / "forecasts" / f"baselines_{tag}.parquet", index=False)

    step("Writing charts and tables")
    lead = cfg["inventory"]["lead_time_weeks"]["base"]
    base = policy[policy["lead_time"] == lead]
    report.baseline_chart(overall, f"{tag}_baselines.png", label)
    # Example products: the median seller by volume within each demand type
    volume = sales.loc[:, min(origins) - 51:min(origins)].sum(axis=1)
    examples = []
    for kind in ("steady", "medium", "slow"):
        v = volume[(types == kind) & (volume > 0)].sort_values()
        examples.append((*v.index[len(v) // 2], kind))
    report.forecast_chart(results, best, dates, examples, f"{tag}_forecasts.png")
    report.policy_chart(base, f"{tag}_stock_policies.png", label)
    pick = lambda by: scores[by][scores[by]["model"] == best]
    zero = pd.read_parquet(PROCESSED / "zero_runs.parquet")
    zero = zero[zero["start_week"] <= min(origins)]
    suspicious = zero[(zero["weeks"] >= 3) & (zero["avg_units_8w_before"] >= 10)]
    body = f"""# Results tables: {label}

Created by `run_pipeline.py`. All scores use validation weeks {min(origins) + 1} to {last_week}. The final test weeks are unused.

## Data

- {len(sales):,} product-store series and {int(sales.sum().sum()):,} units up to week {last_week}.
- {len(zero):,} runs of zero-sales weeks started by week {min(origins)}. Of these, {len(suspicious):,} lasted 3 weeks or more in products that had been selling 10 or more units a week. They are possible stockouts, not confirmed ones.

## Simple forecasts

{report.score_table(overall, "model", "Method")}

![Forecast error by method](figures/{tag}_baselines.png)

### {best}, by weeks ahead

{report.score_table(pick("horizon"), "horizon", "Weeks ahead")}

### {best}, by type of product

{report.score_table(pick("demand_type"), "demand_type", "Type")}

Steady products had zero sales in under 10% of weeks in the year before the test windows, medium in 10% to 50%, and slow in 50% or more. "New" products had no sales history at week {min(origins)}.

### {best}, by department

{report.score_table(pick("dept_id"), "dept_id", "Department")}

### {best}, by validation window

{report.score_table(pick("origin"), "origin", "Last known week")}

![Actual against forecast](figures/{tag}_forecasts.png)

## Stock simulation, {lead}-week lead time

{counts["simulated"]:,} of {counts["all"]:,} series were simulated. {counts["too_new"]:,} were too new to measure forecast error, and {counts["stopped_selling"]:,} had stopped selling. Costs cover {last_week - min(origins) - lead - 1} weeks and rest on placeholder assumptions, so use them only to compare policies.

{report.policy_table(base)}

![Stock against missed demand](figures/{tag}_stock_policies.png)

### By lead time, 4-week average at the 95% target

{report.policy_table(policy[policy["setting"] == "95% target"].assign(setting=lambda d: "lead time " + d["lead_time"].astype(str)))}

### By type of product, 4-week average at the 95% target

{report.policy_table(segment[(segment["setting"] == "95% target") & (segment["lead_time"] == lead)].assign(setting=lambda d: d["demand_type"]))}
"""
    report.write(body, f"{tag}_tables.md")
    step(f"Finished. See reports/{tag}_tables.md")


if __name__ == "__main__":
    main()
