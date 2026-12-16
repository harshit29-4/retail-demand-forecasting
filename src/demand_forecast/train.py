"""Phases 7 and 10: train LightGBM on the features and log every experiment.

One model per week ahead (direct forecasts). Scores use the shared backtest and validation weeks only.

python -m demand_forecast.train screen                    try feature sets on 2 stores and 2 windows
python -m demand_forecast.train wide "setting name" ...   like screen, but the features can see all 10 stores
python -m demand_forecast.train full "setting name" ...   score settings on every store and window
                                                          add origins=241,245,249 to score only some windows per run
python -m demand_forecast.train tables                    split the saved forecasts by segment (run "full" first)
python -m demand_forecast.train report                    rewrite reports/model_first_version.md from the saved tables
"""
import json
import sys
import time
from dataclasses import asdict, dataclass, replace

import lightgbm as lgb
import numpy as np
import pandas as pd

from . import backtest, report
from .baselines import BASELINES
from .config import METRICS, PROCESSED, last_validation_week, load_config, md_table
from .features import (CATEGORICAL, DAILY, FIRST_ORIGIN, NEARBY, build_panel, cut, daily_features, gap_weeks, line_scale, load_daily,
                       nearby_features, origin_features, ratio, target_features)

EXPERIMENTS = METRICS / "experiments.csv"
# 63 bins and a rate of 0.1 train about 3 times faster than 255 and 0.05, for almost the same error
PARAMS = dict(objective="tweedie", tweedie_variance_power=1.2, learning_rate=0.1, num_leaves=127, max_bin=63, min_data_in_leaf=100,
              feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, verbose=-1, deterministic=True, force_row_wise=True,
              num_threads=8)
ROUNDS = 200
CHOSEN = "All features, scaled"          # Phase 7 choice. Phase 10 tunes it and freezes the final model
UNLEARNED = "All features, scaled, gaps not learned"
FORECASTS = METRICS.parent / "forecasts"

# Feature groups. "trial" repeats the early trial, so that each idea is measured against it
TRIAL = ["dept", "store", "age", "week_of_year", "lag_1", "lag_2", "lag_3", "lag_4", "lag_8", "lag_13", "lag_52",
         *[f"{s}_{n}" for n in (4, 13, 26) for s in ("mean", "std", "zero_share")], "price", "price_gap_to_high"]
CALENDAR = ["state", "month", "day_of_month", "snap_days", "snap_vs_last_4", "snap_vs_last_week", "christmas_week",
            "week_before_christmas", "week_before_easter", "event_count", "season_last_year"]
PRICE = ["weeks_since_price_change", "last_price_cut", "last_price_rise", "price_vs_department"]
SHIFT = ["mean_52", "shift_line", "shift_line_13_52", *[f"{g}_{n}" for g in ("item", "store_dept") for n in ("mean_4", "mean_13")],
         "shift_item", "shift_item_13_52", "shift_store_dept", "shift_store_dept_13_52"]
GAPS = ["clean_mean_4", "clean_mean_13", "clean_mean_26", "clean_mean_52", "weeks_without_sale", "level_before_gap",
        "gap_share_26", "other_stores_at_zero"]
FUTURE = ["target_price", "target_price_change"]
LEVELS = ["lag_1", "lag_2", "lag_3", "lag_4", "lag_8", "lag_13", "lag_52", "mean_4", "mean_13", "mean_26", "mean_52", "std_4",
          "std_13", "std_26", "clean_mean_4", "clean_mean_13", "clean_mean_26", "clean_mean_52", "level_before_gap",
          "item_mean_4", "item_mean_13", *[f"day_{i}" for i in range(1, 8)], "state_mean_1", "state_mean_4", "others_mean_1", "others_mean_4"]


@dataclass(frozen=True)
class Setting:
    name: str
    columns: tuple
    rule: str = "unlikely"               # which zero runs count as gaps, see features.py
    scaled: bool = False                 # learn sales relative to each line's usual level
    drop_gaps: bool = False              # leave gap weeks out of the sales being learned
    half_life: int = 0                   # weeks after which a training week counts half. 0 means all weeks count the same
    seed: int = 42
    params: tuple = ()                   # LightGBM settings that differ from PARAMS, as (name, value) pairs


FINE = (("max_bin", 255), ("learning_rate", 0.04), ("num_iterations", 600))
TYPICAL = (("objective", "l1"),)


def settings() -> dict[str, Setting]:
    known = TRIAL + CALENDAR + PRICE
    all_features = known + SHIFT + GAPS
    s = [
        Setting("Trial features, price of the forecast week", tuple(TRIAL + ["item"] + FUTURE)),
        Setting("Trial features, price known today", tuple(TRIAL + ["item"])),
        Setting("No product ID", tuple(TRIAL)),
        Setting("Add calendar and price history", tuple(known)),
        Setting("Add level shifts", tuple(known + SHIFT)),
        Setting("Add gaps, 4 weeks or more", tuple(all_features), rule="long"),
        Setting("Add gaps, unlikely zeros", tuple(all_features)),
        Setting("All features, scaled", tuple(all_features), scaled=True),
        Setting("All features, scaled, gaps not learned", tuple(all_features), scaled=True, drop_gaps=True),
        Setting("All features, gaps not learned", tuple(all_features), drop_gaps=True),
        Setting("All features and price of the forecast week", tuple(all_features + FUTURE)),
        Setting("Scaled, seed 1", tuple(all_features), scaled=True, seed=1),
        Setting("Scaled, seed 2", tuple(all_features), scaled=True, seed=2),
        Setting("Scaled, gaps of 4 weeks or more", tuple(all_features), rule="long", scaled=True),
        Setting("Scaled, no gap features", tuple(known + SHIFT), scaled=True),
        Setting("Scaled, no level shifts", tuple(known + GAPS), scaled=True),
        Setting("Scaled, recent weeks count more", tuple(all_features), scaled=True, half_life=52),
        Setting("Scaled, Tweedie power 1.1", tuple(all_features), scaled=True, params=(("tweedie_variance_power", 1.1),)),
        Setting("Scaled, Tweedie power 1.4", tuple(all_features), scaled=True, params=(("tweedie_variance_power", 1.4),)),
        Setting("Scaled, smaller trees", tuple(all_features), scaled=True, params=(("num_leaves", 63), ("min_data_in_leaf", 300))),
        # Error reduction round, see docs/error_reduction_rules.md
        Setting("Daily sales", tuple(all_features + DAILY), scaled=True),
        Setting("Daily sales and nearby stores", tuple(all_features + DAILY + NEARBY), scaled=True),
        Setting("Finer training", tuple(all_features), scaled=True, params=FINE),
        Setting("Daily sales, nearby stores, finer training, seed 1", tuple(all_features + DAILY + NEARBY), scaled=True, params=FINE, seed=1),
        Setting("Daily sales, nearby stores, finer training, seed 2", tuple(all_features + DAILY + NEARBY), scaled=True, params=FINE, seed=2),
        Setting("Trained for the typical miss", tuple(all_features), scaled=True, params=TYPICAL),
        Setting("Daily sales, nearby stores, finer training", tuple(all_features + DAILY + NEARBY), scaled=True, params=FINE),
        Setting("Daily sales, nearby stores, typical miss", tuple(all_features + DAILY + NEARBY), scaled=True, params=TYPICAL),
    ]
    return {x.name: x for x in s}


class FeatureStore:
    """Builds each origin's features once and keeps them. Each block is made from data cut at its own origin."""

    def __init__(self, panel, future_price: bool = True):
        self.panel, self._origin, self._target, self._future_price, self._extra = panel, {}, {}, future_price, {}

    def extra(self, origin: int) -> pd.DataFrame:
        """Daily and nearby-store features, built only for versions that use them."""
        if origin not in self._extra:
            self._extra[origin] = pd.concat([daily_features(self.panel, origin), nearby_features(self.panel, origin)], axis=1)
        return self._extra[origin]

    def get(self, origin: int, horizon: int, rule: str) -> pd.DataFrame:
        if (origin, rule) not in self._origin:
            self._origin[origin, rule] = origin_features(self.panel, origin, rule)
        if (origin, horizon) not in self._target:
            self._target[origin, horizon] = target_features(self.panel, origin, horizon, future_price=self._future_price)
        return pd.concat([self._origin[origin, rule], self._target[origin, horizon]], axis=1)


def design(store: FeatureStore, s: Setting, origin: int, horizon: int) -> tuple[np.ndarray, np.ndarray]:
    """Model inputs for one origin, and each line's scale."""
    f = store.get(origin, horizon, s.rule)
    if set(s.columns) & set(DAILY + NEARBY):
        f = pd.concat([f, store.extra(origin)], axis=1)
    scale = line_scale(f)
    x = f[list(s.columns)].to_numpy(np.float32)
    if s.scaled:
        level = np.isin(s.columns, LEVELS)
        x[:, level] = x[:, level] / scale[:, None]
        x = np.column_stack([x, scale]).astype(np.float32)
    return x, scale


def training_blocks(store: FeatureStore, s: Setting, origin: int, horizon: int, lines: np.ndarray | None = None):
    """Inputs, sales, scale and weight, one block per earlier origin whose target week had already happened by `origin`."""
    sales = store.panel.sales
    gaps = None
    if s.drop_gaps:                      # judged with what is known at this origin
        gaps = gap_weeks(cut(store.panel, origin), origin, s.rule)
    for o in range(FIRST_ORIGIN, origin - horizon + 1):
        y = sales[:, o + horizon - 1]
        use = ~np.isnan(y) & ~np.isnan(sales[:, o - 1])              # on sale at both ends
        if gaps is not None:
            use &= ~gaps[:, o + horizon - 1]
        if lines is not None:
            use &= lines
        x, scale = design(store, s, o, horizon)
        yield x[use], y[use], scale[use], np.full(use.sum(), 0.5 ** ((origin - horizon - o) / s.half_life) if s.half_life else 1.0)


def input_names(s: Setting) -> list[str]:
    return list(s.columns) + (["scale"] if s.scaled else [])


def fit(store: FeatureStore, s: Setting, origin: int, horizon: int, rounds: int = ROUNDS, lines: np.ndarray | None = None) -> lgb.Booster:
    xs, ys, scales, weights = map(list, zip(*training_blocks(store, s, origin, horizon, lines)))
    names = input_names(s)
    if dict(s.params).get("objective") == "l1":                       # works on sales relative to the scale, weighted so that units count
        x, y, scale, weight = (np.concatenate(v) for v in (xs, ys, scales, weights))
        data = lgb.Dataset(x, y / scale, weight=weight * scale, feature_name=names, categorical_feature=[c for c in CATEGORICAL if c in names])
        return lgb.train({**PARAMS, **dict(s.params), "seed": s.seed}, data, rounds)
    data = lgb.Dataset(np.concatenate(xs), np.concatenate(ys), feature_name=names,
                       categorical_feature=[c for c in CATEGORICAL if c in names],
                       weight=np.concatenate(weights) if s.half_life else None,
                       init_score=np.log(np.concatenate(scales)) if s.scaled else None)
    del xs
    return lgb.train({**PARAMS, **dict(s.params), "seed": s.seed}, data, rounds)


def forecaster(store: FeatureStore, s: Setting, keep: dict | None = None, lines: np.ndarray | None = None):
    """A model for backtest.run_backtest. It takes the origin from the history it is given."""
    def model(history, dept, horizon):
        origin = int(history.columns[-1])
        out = []
        for h in range(1, horizon + 1):
            booster = fit(store, s, origin, h, lines=lines)
            x, scale = design(store, s, origin, h)
            p = np.maximum(booster.predict(x), 0) * (scale if s.scaled else 1)       # predict leaves the starting level out
            out.append(np.where(np.isnan(history.iloc[:, -1]), np.nan, p))
            if keep is not None:
                keep[origin, h] = booster
        return np.column_stack(out)
    return model


def log_experiment(s: Setting, results: pd.DataFrame, stage: str, seconds: float) -> dict:
    """Add one row to experiments.csv. A repeated run replaces its old row."""
    total = backtest.score(results, ["model"]).iloc[0]
    kinds = backtest.score(results, ["demand_type"]).set_index("demand_type")
    row = {"stage": stage, "setting": s.name, "wape": total["wape"], "bias": total["bias"], "rmse": total["rmse"],
           **{f"wape_{k}": kinds["wape"].get(k) for k in ("steady", "medium", "slow")},
           **{f"bias_{k}": kinds["bias"].get(k) for k in ("steady", "medium", "slow")},
           "origins": " ".join(map(str, sorted(results["origin"].unique()))), "stores": results["store_id"].nunique(),
           "seconds": round(seconds), "features": len(s.columns),
           "details": json.dumps({k: v for k, v in asdict(s).items() if k not in ("name", "columns", "params")} | PARAMS | dict(s.params) | {"rounds": ROUNDS}),
           "versions": f"lightgbm {lgb.__version__}, numpy {np.__version__}, pandas {pd.__version__}"}
    old = pd.read_csv(EXPERIMENTS) if EXPERIMENTS.exists() else pd.DataFrame(columns=list(row))
    old = old[~((old["stage"] == stage) & (old["setting"] == s.name))]
    pd.concat([old, pd.DataFrame([row])] if len(old) else [pd.DataFrame([row])], ignore_index=True).to_csv(EXPERIMENTS, index=False)
    return row


def save_validation(r: pd.DataFrame) -> pd.DataFrame:
    """Add scored windows to model_validation.parquet. A repeated version and window replaces its old rows."""
    path = FORECASTS / "model_validation.parquet"
    if path.exists():
        old = pd.read_parquet(path)
        new = pd.MultiIndex.from_frame(r[["model", "origin"]].drop_duplicates())
        r = pd.concat([old[~pd.MultiIndex.from_frame(old[["model", "origin"]]).isin(new)], r], ignore_index=True)
    r.to_parquet(path.with_suffix(".part"), index=False)              # a cut-off write cannot damage the saved file
    path.with_suffix(".part").replace(path)
    return r


def run(stage: str, chosen: list[Setting], stores: list[str] | None, origins: list[int], keep: dict | None = None) -> pd.DataFrame:
    cfg = load_config()
    last = last_validation_week(cfg)                                  # the test weeks never enter memory
    weekly = pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", last)])
    if stores and stage != "wide":
        weekly = weekly[weekly["store_id"].isin(stores)]
    elif weekly["store_id"].nunique() < len(cfg["scope"]["stores"]):
        raise SystemExit("The weekly dataset does not hold all stores. Run: run_pipeline.py --all-stores")
    sales, info = backtest.sales_matrix(weekly, last)
    panel = build_panel(weekly, last)
    if any(set(s.columns) & set(DAILY) for s in chosen):
        panel.daily = load_daily(panel.keys, last)
    store = FeatureStore(panel)
    lines = sales.index.get_level_values("store_id").isin(stores) if stage == "wide" else None
    # Demand type is always judged at the first validation window, whichever windows this run covers
    kind = backtest.demand_type(sales, min(cfg["splits"]["validation_origins"]))
    typed = lambda r: r.assign(demand_type=kind.loc[pd.MultiIndex.from_frame(r[["item_id", "store_id"]])].to_numpy())
    scored = lambda r: typed(r if lines is None else r[r["store_id"].isin(stores)])
    parts = [backtest.run_backtest(sales, info, {"4-week average": BASELINES["4-week average"]}, origins, 4)]
    parts[0] = scored(parts[0])
    b = backtest.score(parts[0], ["model"]).iloc[0]
    print(f"{'4-week average':48s} WAPE {b['wape']:.4f}  bias {b['bias']:+.4f}", flush=True)
    for s in chosen:
        start = time.time()
        done = []
        for o in origins:
            begin = time.time()
            w = scored(backtest.run_backtest(sales, info, {s.name: forecaster(store, s, keep, lines)}, [o], 4))
            w["seconds"] = time.time() - begin
            if stage == "full":                                       # saved window by window, so a cut-off run loses little
                save_validation(w)
                print(f"  window {o} saved", flush=True)
            done.append(w)
        r = pd.concat(done, ignore_index=True)
        seconds = time.time() - start
        if stage != "full":
            log_experiment(s, r, stage, seconds)
        t = backtest.score(r, ["model"]).iloc[0]
        print(f"{s.name:48s} WAPE {t['wape']:.4f}  bias {t['bias']:+.4f}  {seconds:.0f}s", flush=True)
        parts.append(r)
    return pd.concat(parts, ignore_index=True)


def segment_table(results: pd.DataFrame, panel) -> pd.DataFrame:
    """Scores overall and by segment, in one long table."""
    first = int(results["origin"].min())
    long_gap = panel.keys.assign(long_gap=np.where((panel.zero_run[:, :first] >= 13).any(1), "had a 13+ week gap", "no long gap"))
    r = results.merge(long_gap[["item_id", "store_id", "long_gap"]], on=["item_id", "store_id"])
    parts = [backtest.score(r, ["model"]).assign(segment="all", value="all")]
    for by in ("horizon", "origin", "store_id", "dept_id", "demand_type", "long_gap"):
        parts.append(backtest.score(r, ["model", by]).rename(columns={by: "value"}).assign(segment=by))
    t = pd.concat(parts, ignore_index=True)
    return t[["segment", "value", "model", "wape", "bias", "mae", "rmse", "units", "forecasts"]]


def gap_table(results: pd.DataFrame, panel) -> pd.DataFrame:
    """Scores with and without target weeks that look like gaps. Uses hindsight, so it is for judging only, never for forecasting."""
    gap = pd.DataFrame(gap_weeks(panel, panel.last_week, "unlikely"), columns=range(1, panel.last_week + 1))
    gap = pd.concat([panel.keys[["item_id", "store_id"]], gap], axis=1).melt(["item_id", "store_id"], var_name="week", value_name="gap")
    r = results.merge(gap.astype({"week": int}), on=["item_id", "store_id", "week"])
    parts = []
    for label, rows in (("all weeks", r), ("weeks that do not look like gaps", r[~r["gap"]]), ("weeks that look like gaps", r[r["gap"]])):
        for by in (["model"], ["model", "demand_type"]):
            t = rows.groupby(by).agg(units=("actual", "sum"), forecast_units=("forecast", "sum"), forecasts=("actual", "size"),
                                     abs_error=("actual", lambda a: (rows.loc[a.index, "forecast"] - a).abs().sum())).reset_index()
            t["wape"], t["bias"] = ratio(t["abs_error"], t["units"]), ratio(t["forecast_units"] - t["units"], t["units"])
            parts.append(t.drop(columns="abs_error").assign(weeks=label))
    return pd.concat(parts, ignore_index=True).fillna({"demand_type": "all"})


def tables() -> None:
    """Segment scores, the gap check and feature importance for the chosen setting."""
    cfg, s = load_config(), settings()
    last = last_validation_week(cfg)
    weekly = pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", last)])
    panel = build_panel(weekly, last)
    segment_table(pd.read_parquet(FORECASTS / "model_validation.parquet"), panel).to_csv(METRICS / "model_segments.csv", index=False)
    check = run("screen", [s[CHOSEN], s[UNLEARNED]], cfg["tuning"]["stores"], cfg["splits"]["tuning_origins"])
    gap_table(check, panel).to_csv(METRICS / "model_gap_check.csv", index=False)
    store, origin, parts = FeatureStore(panel), max(cfg["splits"]["validation_origins"]), []
    for h in range(1, 5):
        b = fit(store, s[CHOSEN], origin, h)
        gain = b.feature_importance("gain")
        parts.append(pd.DataFrame({"horizon": h, "feature": b.feature_name(), "share_of_gain": gain / gain.sum()}))
    pd.concat(parts).sort_values(["horizon", "share_of_gain"], ascending=[True, False]).to_csv(METRICS / "model_importance.csv", index=False)
    write_report()


def write_report() -> None:
    """Every number in the text is read from outputs/metrics/."""
    seg, gap = pd.read_csv(METRICS / "model_segments.csv"), pd.read_csv(METRICS / "model_gap_check.csv")
    log = pd.read_csv(EXPERIMENTS).set_index(["stage", "setting"])
    pct, bias = "{:.1%}".format, "{:+.1%}".format
    get = lambda segment, value, model, column: seg[(seg["segment"] == segment) & (seg["value"].astype(str) == str(value))
                                                    & (seg["model"] == model)][column].iloc[0]
    base = "4-week average"
    report.model_chart(seg, CHOSEN, "model_first_version.png")

    def compare(segment, title, names=None):
        values = seg[(seg["segment"] == segment) & (seg["model"] == CHOSEN)]["value"].astype(str)
        return md_table(pd.DataFrame([{title: (names or {}).get(v, v), "Error, 4-week average": pct(get(segment, v, base, "wape")),
                                       "Error, model": pct(get(segment, v, CHOSEN, "wape")),
                                       "Bias, 4-week average": bias(get(segment, v, base, "bias")),
                                       "Bias, model": bias(get(segment, v, CHOSEN, "bias"))} for v in values]))

    def screen(name, change):
        r = log.loc[("screen", name)]
        return {"Version": change, "Error": pct(r["wape"]), "Bias": bias(r["bias"]), "Bias, slow sellers": bias(r["bias_slow"])}

    trials = md_table(pd.DataFrame([
        screen("Trial features, price of the forecast week", "Early trial's features, with the future price"),
        screen("Trial features, price known today", "The same, with only today's price"),
        screen("No product ID", "Product ID removed"), screen("Add calendar and price history", "Calendar and price history added"),
        screen("Add level shifts", "Sudden changes of level added"), screen("Add gaps, unlikely zeros", "Likely empty-shelf signals added"),
        screen(CHOSEN, "Each product measured against its own usual sales (**chosen**)"),
        screen(UNLEARNED, "Likely empty-shelf weeks left out of training")]))
    g = lambda weeks, model, column, kind="all": gap[(gap["weeks"] == weeks) & (gap["model"] == model) & (gap["demand_type"] == kind)][column].iloc[0]
    clean = "weeks that do not look like gaps"
    seeds = [log.loc[("screen", n), "wape"] for n in (CHOSEN, "Scaled, seed 1", "Scaled, seed 2")]
    future = log.loc[("screen", "Trial features, price known today"), "wape"] - log.loc[("screen", "Trial features, price of the forecast week"), "wape"]
    w, b = get("all", "all", CHOSEN, "wape"), get("all", "all", base, "wape")
    (report.REPORTS / "model_first_version.md").write_text(f"""# First machine learning model

Phase 7. The model is LightGBM, which combines many small decision trees. It forecasts weekly units for each food product in each of the 10 stores, 1 to 4 weeks ahead. The scores cover weeks 242 to 265. The final test weeks (266 to 277) have not been used.

**Error** (WAPE) is the total forecast error as a share of units sold. **Bias** shows whether forecasts run too low (minus) or too high (plus) overall.

## Result

**The model's error is {pct(w)}, against {pct(b)} for the best simple method**, the average of the last 4 weeks. That is {pct(1 - w / b)} less error. It was better in every store, every department, every 4-week window and at every distance ahead. It uses only facts known on the day of the forecast.

**It runs a little low.** Total bias is {bias(get("all", "all", CHOSEN, "bias"))}, inside the 5% limit. For slow sellers it is {bias(get("demand_type", "slow", CHOSEN, "bias"))}. Phase 10 will try to correct this.

![Error by weeks ahead and by store](figures/model_first_version.png)

{compare("horizon", "Weeks ahead")}

{compare("demand_type", "Type of product", {"steady": "Steady sellers", "medium": "Medium sellers", "slow": "Slow sellers", "new": "New products"})}

## What we tried

Versions were compared on 2 stores and 2 windows, so these numbers do not match the ones above.

{trials}

- **Knowing the future price barely matters.** It lowered the error by {100 * future:.1f} points. The model does not use it.
- **Some differences are too small to trust.** Training the chosen version 3 times with different random seeds gave errors from {min(seeds):.2%} to {max(seeds):.2%}. The empty-shelf and change-of-level signals are within or close to that range. They stay in because they cost little. The change-of-level signals also kept store CA_2 less biased: {bias(get("store_id", "CA_2", CHOSEN, "bias"))} with them and {bias(get("store_id", "CA_2", "Scaled, no level shifts", "bias"))} without.
- **Leaving likely empty-shelf weeks out of training made the score much worse**, because the model then expects sales in weeks that recorded none. In weeks that do not look like empty shelves, it did better: {pct(g(clean, UNLEARNED, "wape"))} error against {pct(g(clean, CHOSEN, "wape"))}, and {bias(g(clean, UNLEARNED, "bias"))} bias against {bias(g(clean, CHOSEN, "bias"))}. This comparison picks the weeks with hindsight and removes only weeks with no sales, which favours higher forecasts. Treat it as a hint. It may be a better guide for how much stock to order, so Phase 12 should test it.

## Limits

- The versions were chosen on the same weeks that are scored here, so expect the final test to be slightly worse.
- Two windows on their own are outside the 5% bias limit: the ones starting after week 241 ({bias(get("origin", 241, CHOSEN, "bias"))}) and week 261 ({bias(get("origin", 261, CHOSEN, "bias"))}).
- M5 has no stock records. "Likely empty shelf" is a guess from runs of zero sales.
- Sales are not demand: a product that was out of stock shows as zero.

Every number comes from `outputs/metrics/model_segments.csv`, `model_gap_check.csv` and `experiments.csv`.
""", encoding="utf-8")


def main() -> None:
    cfg, known = load_config(), settings()
    stage, names = (sys.argv[1] if len(sys.argv) > 1 else ""), [a for a in sys.argv[2:] if not a.startswith("origins=")]
    every = cfg["splits"]["validation_origins"]
    some = [int(o) for a in sys.argv[2:] if a.startswith("origins=") for o in a[8:].split(",")] or every
    if not set(some) <= set(every):
        raise SystemExit(f"Only validation origins are allowed here: {every}")
    if stage in ("tables", "report") and not names:
        return tables() if stage == "tables" else write_report()
    if stage not in ("screen", "wide", "full") or any(n not in known for n in names) or (stage != "screen" and not names):
        raise SystemExit(__doc__ + "\nSettings:\n  " + "\n  ".join(known))
    chosen = [known[n] for n in names] or list(known.values())
    if stage != "full":
        r = run(stage, chosen, cfg["tuning"]["stores"], cfg["splits"]["tuning_origins"])
        r.to_parquet(FORECASTS / f"model_{stage}_{len(chosen)}.parquet", index=False)
    else:
        r = run("full", chosen, None, some)
        r = save_validation(r)
        for s in chosen:                                              # logged once every window is in
            mine = r[r["model"] == s.name]
            if set(mine["origin"]) == set(every):
                log_experiment(s, mine, "full", mine.groupby("origin")["seconds"].first().sum())


if __name__ == "__main__":
    main()
