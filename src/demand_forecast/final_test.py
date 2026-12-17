"""Phase 11: the one-time final test on weeks 266 to 277. The rules are in docs/final_test_rules.md.

python -m demand_forecast.final_test rehearse    run the scoring on validation weeks, to check the code. Reads no test week
python -m demand_forecast.final_test forecast    make and save every forecast, without scoring. Finished windows are skipped
python -m demand_forecast.final_test score       score once. Refuses to run again
"""
import hashlib
import json
import sys

import duckdb
import numpy as np
import pandas as pd

from . import backtest, final, levels, matching, segments
from .baselines import average_4_weeks
from .config import METRICS, PROCESSED, ROOT, load_config
from .models import TOTALS
from .train import FORECASTS

SQL = ROOT / "sql" / "06_final_test.sql"
KEYS = ["origin", "horizon", "week", "item_id", "store_id", "dept_id"]
SEALED = METRICS / "final_test_fingerprints.json"
DONE = METRICS / "final_test_levels.csv"


def window_file(origin: int):
    return FORECASTS / f"final_test_origin{origin}.parquet"


def weeks_up_to(last: int) -> pd.DataFrame:
    return pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", last)])


def sales_of(weekly: pd.DataFrame) -> pd.DataFrame:
    return weekly[["item_id", "store_id", "week", "units_sold"]].rename(columns={"units_sold": "actual"}).astype({"actual": float})


def make_forecasts() -> None:
    cfg = load_config()
    frozen, origins = final.load_frozen(), cfg["splits"]["test_origins"]
    checked = pd.read_parquet(FORECASTS / "final_validation.parquet")[[*KEYS, "forecast", "actual"]]
    dept, shop = pd.read_parquet(TOTALS), pd.read_parquet(FORECASTS / "store_totals.parquet")
    for o in origins:
        weekly = weeks_up_to(o)                                       # nothing after the origin is in memory
        sales, info = backtest.sales_matrix(weekly, o)
        if sales[o].isna().any():
            raise SystemExit(f"Some lines were not on sale yet at week {o}. Decide how to forecast them first.")
        d, s = matching.total_forecasts(sales, info, [o])
        dept, shop = pd.concat([dept, d]), pd.concat([shop, s])
        if not window_file(o).exists():
            f = final.forecast(weekly, o, frozen, saved=final.model_file(o, frozen["seeds"][-1], 4).exists(), save=True)
            simple = pd.Series(average_4_weeks(sales, info["dept_id"], 4)[:, 0], index=sales.index, name="average")
            f = f.assign(origin=o).join(simple, on=["item_id", "store_id"])
            f["matched"] = matching.match(f, dept, shop, checked)     # learns from windows that are over by this origin
            f = f.rename(columns={"forecast": "locked"})[[*KEYS, "locked", "matched", "average", "low", "middle", "high"]]
            if len(f) != 4 * len(sales) or f.isna().any().any():
                raise SystemExit("A forecast is missing")
            f.to_parquet(window_file(o), index=False)
        f = pd.read_parquet(window_file(o))
        print(f"window {o}: {len(f):,} forecasts saved", flush=True)
        if o != origins[-1]:                                          # this window is over by the next origin
            seen = f.rename(columns={"locked": "forecast"})[[*KEYS, "forecast"]].merge(sales_of(weeks_up_to(o + 4)), on=["item_id", "store_id", "week"], validate="1:1")
            checked = pd.concat([checked, seen], ignore_index=True)
    SEALED.write_text(json.dumps({window_file(o).name: hashlib.sha256(window_file(o).read_bytes()).hexdigest() for o in origins}, indent=1), encoding="utf-8")


def score(f: pd.DataFrame, weekly: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Every table, from forecasts that already carry `actual` and `velocity`."""
    con = duckdb.connect()
    con.register("forecasts", f)
    out = {}
    for name, body in segments.blocks(SQL.read_text(encoding="utf-8")):
        if name:
            out[name] = con.execute(body).df()
        else:
            con.execute(body)
    con.close()
    r = f.rename(columns={"locked": "forecast", "average": "simple"}).assign(luck=levels.luck(f["locked"].to_numpy()))
    errors = segments.analyse(r[[*KEYS, "forecast", "simple", "actual", "luck"]], weekly, load_config()["segments"]["high_velocity_units"])
    out |= {f"error_{n}": errors[n] for n in ("segments", "pairs", "concentration", "top_lines")}
    return out


def complete(f: pd.DataFrame, weekly: pd.DataFrame, last: int) -> pd.DataFrame:
    n = len(f)
    f = f.merge(sales_of(weekly), on=["item_id", "store_id", "week"], validate="1:1")
    f = f.merge(levels.velocity_of(backtest.sales_matrix(weekly, last)[0]).reset_index(), on=["item_id", "store_id"], validate="m:1")
    if len(f) != n:
        raise SystemExit("Some forecasts have no sales record")
    return f


def rehearse() -> None:
    f = pd.read_parquet(FORECASTS / "final_validation.parquet")[[*KEYS, "forecast", "low", "middle", "high"]].rename(columns={"forecast": "locked"})
    m = pd.read_parquet(FORECASTS / "matched_validation.parquet")[[*KEYS, "matched"]]
    v = pd.read_parquet(FORECASTS / "model_validation.parquet")
    v = v[v["model"] == "4-week average"][[*KEYS, "forecast"]].rename(columns={"forecast": "average"})
    weekly = weeks_up_to(265)
    f = complete(f.merge(m, on=KEYS).merge(v, on=KEYS), weekly, 265)
    for name, t in score(f, weekly).items():
        print(f"\n{name}\n{t.round(4).head(45).to_string()}")


def main() -> None:
    if sys.argv[1:] == ["rehearse"]:
        rehearse()
    elif sys.argv[1:] == ["forecast"]:
        make_forecasts()
    elif sys.argv[1:] == ["score"]:
        if DONE.exists():
            raise SystemExit("The final test has already been scored. It runs once.")
        origins = load_config()["splits"]["test_origins"]
        sealed = json.loads(SEALED.read_text(encoding="utf-8"))
        for o in origins:
            if hashlib.sha256(window_file(o).read_bytes()).hexdigest() != sealed[window_file(o).name]:
                raise SystemExit(f"The forecasts of window {o} changed after they were sealed")
        last = max(origins) + 4
        weekly = weeks_up_to(last)
        f = complete(pd.concat([pd.read_parquet(window_file(o)) for o in origins], ignore_index=True), weekly, last)
        for name, t in score(f, weekly).items():
            t.to_csv(METRICS / f"final_test_{name}.csv", index=False)
        f.to_parquet(FORECASTS / "final_test_scored.parquet", index=False)
        print("Scored once and saved")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
