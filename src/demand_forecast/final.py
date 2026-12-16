"""Phase 10: the frozen model. Phase 11 calls `forecast` at origins 265, 269 and 273 and changes nothing else.

python -m demand_forecast.final freeze    train on weeks up to 265 and save the 12 models in models/

config/frozen_model.json holds the version, seeds, LightGBM settings, correction factors and range. calibrate.py writes it.
"""
import json
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd

from . import backtest, calibrate, train
from .config import PROCESSED, ROOT, last_validation_week, load_config
from .features import DAILY, build_panel, load_daily

MODELS = ROOT / "models"


def load_frozen() -> dict:
    f = json.loads(calibrate.FROZEN.read_text(encoding="utf-8"))
    f["factors"] = f["factors"] if np.isscalar(f["factors"]) else pd.DataFrame(f["factors"])
    f["range"] = pd.DataFrame(f["range"])
    return f


def seed_settings(frozen: dict) -> list[train.Setting]:
    """One setting per seed. Stops if the code no longer matches what was frozen."""
    s = train.settings()[frozen["setting"]]
    if list(s.columns) != frozen["features"] or {**train.PARAMS, **dict(s.params)} != frozen["lightgbm"] or train.ROUNDS != frozen["rounds"]:
        raise SystemExit("The code has changed since the model was frozen. Restore it, or freeze again and say so.")
    return [train.replace(s, seed=x) for x in frozen["seeds"]]


def model_file(origin: int, seed: int, horizon: int):
    return MODELS / f"origin{origin}_seed{seed}_week{horizon}.txt"


def forecast(weekly: pd.DataFrame, origin: int, frozen: dict, saved: bool = False, save: bool = False,
             daily: np.ndarray | None = None) -> pd.DataFrame:
    """Forecast 1 to 4 weeks after `origin`, with a likely range. Only weeks up to the origin are used. `daily` is for tests."""
    sales, info = backtest.sales_matrix(weekly, origin)
    panel = build_panel(weekly, origin)
    if set(frozen["features"]) & set(DAILY):
        panel.daily = load_daily(panel.keys, origin) if daily is None else daily[:, :7 * origin]
    store, on_sale = train.FeatureStore(panel, future_price=False), sales.iloc[:, -1].notna().to_numpy()
    facts = calibrate.line_facts(sales, origin).set_index(["item_id", "store_id"]).loc[sales.index].reset_index()
    parts = []
    for h in range(1, 5):
        each = []
        for s in seed_settings(frozen):
            path = model_file(origin, s.seed, h)
            booster = lgb.Booster(model_file=str(path)) if saved else train.fit(store, s, origin, h)
            if save:
                MODELS.mkdir(exist_ok=True)
                booster.save_model(str(path))
            x, scale = train.design(store, s, origin, h)
            each.append(booster.predict(x) * (scale if s.scaled else 1))
        rows = facts.assign(dept_id=info["dept_id"].to_numpy(), horizon=h, week=origin + h, forecast=np.mean(each, axis=0))
        parts.append(rows[on_sale])
    r = pd.concat(parts, ignore_index=True)
    r["forecast"] = calibrate.apply_factors(r, frozen["factors"])
    return pd.concat([r, calibrate.apply_range(calibrate.add_groups(r), frozen["range"])], axis=1)


def main() -> None:
    if sys.argv[1:] != ["freeze"]:
        raise SystemExit(__doc__)
    last = last_validation_week(load_config())                        # 265, so no test week is read
    weekly = pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", last)])
    frozen = load_frozen()
    made = forecast(weekly, last, frozen, save=True)
    again = forecast(weekly, last, frozen, saved=True)
    pd.testing.assert_frame_equal(made, again)
    print(f"Saved {4 * len(frozen['seeds'])} models. Reloading them gives the same {len(made):,} forecasts.")


if __name__ == "__main__":
    main()
