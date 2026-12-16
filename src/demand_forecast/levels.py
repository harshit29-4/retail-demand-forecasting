"""Where the forecast error comes from, at the levels a business plans at, and what lowers it. Validation weeks only.

python -m demand_forecast.levels          error by planning level and by type of product, mixes, chart and report
python -m demand_forecast.levels total    test a model trained on 4-week totals (2 stores, 2 windows)
"""
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.special import gammaln

from . import backtest, calibrate, train
from .config import METRICS, PROCESSED, last_validation_week, load_config
from .features import CATEGORICAL, build_panel, load_daily

WEEKLY = "Daily sales and nearby stores"
CALENDAR = ["snap_days", "christmas_week", "week_before_christmas", "week_before_easter", "event_count", "lag_52"]


def total_inputs(store, s, origin: int) -> tuple[np.ndarray, np.ndarray]:
    """The usual inputs, plus the calendar and last year's sales for all 4 weeks."""
    x, scale = train.design(store, s, origin, 1)
    extra = []
    for h in (2, 3, 4):
        f = store.get(origin, h, s.rule)[CALENDAR].to_numpy(np.float32, copy=True)
        f[:, -1] /= scale
        extra.append(f)
    return np.column_stack([x, *extra]).astype(np.float32), scale


def total_forecast(store, s, origin: int, lines: np.ndarray) -> np.ndarray:
    sales, xs, ys, scales = store.panel.sales, [], [], []
    for o in range(train.FIRST_ORIGIN, origin - 3):                   # all 4 target weeks are over by the origin
        y = sales[:, o:o + 4].sum(1)
        use = ~np.isnan(y) & ~np.isnan(sales[:, o - 1]) & lines
        x, scale = total_inputs(store, s, o)
        xs.append(x[use]), ys.append(y[use]), scales.append(scale[use] * 4)
    names = train.input_names(s) + [f"{c}_week{h}" for h in (2, 3, 4) for c in CALENDAR]
    data = lgb.Dataset(np.concatenate(xs), np.concatenate(ys), init_score=np.log(np.concatenate(scales)), feature_name=names,
                       categorical_feature=[c for c in CATEGORICAL if c in names])
    x, scale = total_inputs(store, s, origin)
    return lgb.train({**train.PARAMS, "seed": s.seed}, data, train.ROUNDS).predict(x) * scale * 4


def try_totals() -> None:
    """One model for the 4-week total against weekly forecasts added up, on the same lines."""
    cfg = load_config()
    last, stores, origins = last_validation_week(cfg), cfg["tuning"]["stores"], cfg["splits"]["tuning_origins"]
    weekly = pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", last)])
    sales, _ = backtest.sales_matrix(weekly, last)
    panel = build_panel(weekly, last)
    panel.daily = load_daily(panel.keys, last)
    store, s = train.FeatureStore(panel), train.settings()[WEEKLY]
    lines = sales.index.get_level_values("store_id").isin(stores)
    saved = pd.read_parquet(train.FORECASTS / "model_wide_3.parquet")
    added = saved[saved["model"].isin([WEEKLY, "4-week average"])].groupby(["model", "origin", "item_id", "store_id"])[["forecast", "actual"]].sum()
    parts = []
    for o in origins:
        f = pd.DataFrame({"direct": total_forecast(store, s, o, lines)}, index=sales.index)[lines & sales[o].notna().to_numpy()]
        a = added.xs(WEEKLY).xs(o).join(added.xs("4-week average").xs(o)["forecast"].rename("simple")).join(f, how="inner")
        parts.append(a)
    a = pd.concat(parts)
    rows = [{"method": m, "wape": (a[c] - a["actual"]).abs().sum() / a["actual"].sum(), "bias": (a[c] - a["actual"]).sum() / a["actual"].sum(), "lines": len(a)}
            for m, c in (("4-week average", "simple"), ("Weekly forecasts added up", "forecast"), ("Model trained on 4-week totals", "direct"))]
    t = pd.DataFrame(rows)
    t.to_csv(METRICS / "four_week_total_test.csv", index=False)
    print(t)



LEVELS = {"One product in one store": ["item_id", "store_id"], "One product, all stores": ["item_id"], "One department in one store": ["dept_id", "store_id"],
          "One store": ["store_id"], "All food sales": []}
KEYS = ["origin", "horizon", "item_id", "store_id"]


def with_simple(r: pd.DataFrame) -> pd.DataFrame:
    saved = pd.read_parquet(train.FORECASTS / "model_validation.parquet")
    return r.merge(saved[saved["model"] == "4-week average"][[*KEYS, "forecast"]].rename(columns={"forecast": "simple"}), on=KEYS)


def by_level(r: pd.DataFrame) -> pd.DataFrame:
    """The same forecasts added up to each level. Adding up makes the question easier, not the forecast better."""
    rows = []
    for name, by in LEVELS.items():
        for period, column in (("one week", "week"), ("4 weeks", "origin")):
            g = r.groupby([*by, column])[["forecast", "simple", "actual"]].sum()
            error = lambda c: (g[c] - g["actual"]).abs().sum() / g["actual"].sum()
            rows.append({"level": name, "period": period, "model_wape": error("forecast"), "simple_wape": error("simple"), "forecasts": len(g)})
    return pd.DataFrame(rows)


def luck(mean: np.ndarray) -> np.ndarray:
    """Average miss if the forecast were exactly right on average and customers bought at random (Poisson). Real sales vary more than this."""
    m = np.maximum(mean, 1e-6)
    k = np.floor(m)
    return 2 * np.exp(-m + (k + 1) * np.log(m) - gammaln(k + 1))


def sources(r: pd.DataFrame) -> pd.DataFrame:
    """Which products the error comes from. Volume and dead lines are judged at each origin."""
    last = last_validation_week(load_config())
    sales, _ = backtest.sales_matrix(pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", last)]), last)
    facts = [pd.DataFrame({"volume": sales.loc[:, o - 25:o].mean(axis=1), "dead": sales.loc[:, o - 12:o].fillna(0).sum(axis=1).eq(0)})
             .reset_index().assign(origin=o) for o in sorted(r["origin"].unique())]
    r = r.merge(pd.concat(facts), on=["origin", "item_id", "store_id"])
    r["volume"] = pd.cut(r["volume"].fillna(0), [-1, 1, 5, 10, 25, 50, 1e9], labels=["under 1", "1 to 5", "5 to 10", "10 to 25", "25 to 50", "over 50"]).astype(str)
    r["dead"] = np.where(r["dead"], "no sale in the last 13 weeks", "sold in the last 13 weeks")
    r = r.assign(all="all", error=(r["forecast"] - r["actual"]).abs(), luck=luck(r["forecast"].to_numpy()))
    parts = []
    for c in ("all", "demand_type", "volume", "dead"):
        g = r.groupby(c, sort=False).agg(error=("error", "sum"), units=("actual", "sum"), expected=("forecast", "sum"), luck=("luck", "sum"), n=("error", "size"))
        parts.append(pd.DataFrame({"segment": c, "value": g.index, "wape": g["error"] / g["units"], "luck_wape": g["luck"] / g["expected"],
                                   "share_of_error": g["error"] / r["error"].sum(), "share_of_units": g["units"] / r["actual"].sum(), "forecasts": g["n"]}))
    return pd.concat(parts, ignore_index=True)


def mixes(r: pd.DataFrame) -> pd.DataFrame:
    """Mix the model with one other method. The share for each window is the one with the lowest error on the other 5."""
    others = pd.read_parquet(train.FORECASTS / "other_models.parquet")
    r = r.merge(others.pivot_table(index=KEYS, columns="model", values="forecast").reset_index(), on=KEYS)
    rows = []
    for name, column in {"Ridge regression": "Ridge regression", "4-week average": "simple", "TSB": "TSB",
                         "Exponential smoothing (steady sellers)": "Exponential smoothing"}.items():
        d = r.dropna(subset=[column])
        shares = np.arange(0, 0.55, 0.05)
        forecast = np.column_stack([(1 - w) * d["forecast"] + w * d[column] for w in shares])
        miss = pd.DataFrame(np.abs(forecast - d["actual"].to_numpy()[:, None])).groupby(d["origin"].to_numpy()).sum()
        pick = {o: int(miss.drop(index=o).sum().to_numpy().argmin()) for o in miss.index}
        mixed = forecast[np.arange(len(d)), d["origin"].map(pick).to_numpy()]
        units = d["actual"].sum()
        rows.append({"mixed_with": name, "model_alone_wape": (d["forecast"] - d["actual"]).abs().sum() / units, "mix_wape": np.abs(mixed - d["actual"]).sum() / units,
                     "mix_bias": (mixed - d["actual"]).sum() / units, "average_share": np.mean([shares[i] for i in pick.values()]), "forecasts": len(d)})
    return pd.DataFrame(rows)


def main() -> None:
    r = with_simple(calibrate.load_average(calibrate.SEEDS))
    by_level(r).to_csv(METRICS / "error_by_level.csv", index=False)
    sources(r).to_csv(METRICS / "error_sources.csv", index=False)
    mixes(r).to_csv(METRICS / "model_mixes.csv", index=False)


if __name__ == "__main__":
    if sys.argv[1:] == ["total"]:
        try_totals()
    else:
        main()
