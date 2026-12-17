"""Phase 12: a fresh forecast for every order week, from the locked model. The rules are in docs/stock_simulation_rules.md.

python -m demand_forecast.stock_forecasts train 241 245    refit the locked model at these weeks and save it. Finished weeks are skipped
python -m demand_forecast.stock_forecasts weekly           forecast 1 to 4 weeks ahead from every order week

The model is refitted every 4 weeks, as in the final test, and used for the 4 order weeks from then on. The refit at week 229
only supplies past errors for the first safety stocks, so it stays in use until week 240. No setting is chosen here.
"""
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd

from . import backtest, final, train
from .config import PROCESSED, load_config
from .features import build_panel, load_daily

WARMUP = 229
WEEKLY = train.FORECASTS / "stock_weekly_forecasts.parquet"
HORIZONS = ["week_1", "week_2", "week_3", "week_4"]


def refit_weeks(cfg: dict) -> list[int]:
    return [WARMUP, *cfg["splits"]["validation_origins"], *cfg["splits"]["test_origins"]]


def refit_for(order_week: int, refits: list[int]) -> int:
    """The latest refit that already existed in this order week."""
    return max(r for r in refits if r <= order_week)


def make_models(origins: list[int]) -> None:
    frozen = final.load_frozen()
    for o in origins:
        if final.model_file(o, frozen["seeds"][-1], 4).exists():
            print(f"week {o}: already trained", flush=True)
            continue
        weekly = pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", o)])     # nothing later is in memory
        final.forecast(weekly, o, frozen, save=True)
        print(f"week {o}: trained", flush=True)


def weekly_forecasts() -> pd.DataFrame:
    cfg, frozen = load_config(), final.load_frozen()
    refits, last = refit_weeks(cfg), cfg["inventory"]["simulation_weeks"][1]
    weekly = pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", last)])
    sales, _ = backtest.sales_matrix(weekly, last)
    panel = build_panel(weekly, last)
    panel.daily = load_daily(panel.keys, last)
    store = train.FeatureStore(panel, future_price=False)             # features for an order week are cut at that week
    seeds, parts, loaded, models = final.seed_settings(frozen), [], None, {}
    for t in range(WARMUP, last):
        o = refit_for(t, refits)
        if o != loaded:
            models = {(s.seed, h): lgb.Booster(model_file=str(final.model_file(o, s.seed, h))) for s in seeds for h in range(1, 5)}
            loaded = o
        out = panel.keys[["item_id", "store_id"]].assign(order_week=t, refit_week=o)
        for h, name in enumerate(HORIZONS, 1):
            each = []
            for s in seeds:
                x, scale = train.design(store, s, t, h)
                each.append(models[s.seed, h].predict(x) * scale)
            out[name] = np.mean(each, axis=0)
        parts.append(out[sales[t].notna().to_numpy()])                # only lines on sale by then
        store._origin.clear(), store._target.clear(), store._extra.clear()
        print(f"order week {t}: forecast with the model of week {o}", flush=True)
    r = pd.concat(parts, ignore_index=True)
    check(r, cfg)
    r.to_parquet(WEEKLY, index=False)
    return r


def check(r: pd.DataFrame, cfg: dict) -> None:
    """In refit weeks, the forecasts must equal the ones already scored in validation and in the final test."""
    if r[HORIZONS].isna().any().any() or (r[HORIZONS] < 0).any().any():
        raise SystemExit("A forecast is missing or negative")
    v = pd.read_parquet(train.FORECASTS / "final_validation.parquet")[["origin", "horizon", "item_id", "store_id", "forecast"]]
    t = pd.concat([pd.read_parquet(train.FORECASTS / f"final_test_origin{o}.parquet") for o in cfg["splits"]["test_origins"]])
    known = pd.concat([v, t.rename(columns={"locked": "forecast"})[v.columns]])
    long = r.rename(columns={"order_week": "origin"}).melt(["origin", "item_id", "store_id"], HORIZONS, "horizon", "again")
    long["horizon"] = long["horizon"].str[-1].astype(int)
    both = known.merge(long, on=["origin", "horizon", "item_id", "store_id"])
    gap = (both["forecast"] - both["again"]).abs()
    print(f"Compared with {len(both):,} scored forecasts. Largest difference: {gap.max():.6f} units")
    if gap.max() > 0.001:
        raise SystemExit("The weekly forecasts do not match the scored ones")


if __name__ == "__main__":
    if sys.argv[1:2] == ["train"]:
        make_models([int(x) for x in sys.argv[2:]] or refit_weeks(load_config()))
    elif sys.argv[1:] == ["weekly"]:
        weekly_forecasts()
    else:
        raise SystemExit(__doc__)
