"""Where the forecast error comes from, at the levels a business plans at, and what lowers it. Validation weeks only.

python -m demand_forecast.levels          error by planning level and by type of product, mixes, chart and report
python -m demand_forecast.levels total    test a model trained on 4-week totals (2 stores, 2 windows)
python -m demand_forecast.levels split    test separate models for high and low velocity (2 stores, 2 windows)
"""
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.special import gammaln

from . import backtest, calibrate, report, train
from .config import METRICS, PROCESSED, last_validation_week, load_config, md_table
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



def try_split() -> None:
    """One model for each velocity group, against the single model."""
    cfg = load_config()
    last, stores, origins = last_validation_week(cfg), cfg["tuning"]["stores"], cfg["splits"]["tuning_origins"]
    weekly = pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", last)])
    sales, info = backtest.sales_matrix(weekly, last)
    panel = build_panel(weekly, last)
    panel.daily = load_daily(panel.keys, last)
    store, s = train.FeatureStore(panel), train.settings()[calibrate.FINAL]
    group = velocity_of(sales).to_numpy()
    here = sales.index.get_level_values("store_id").isin(stores)
    models = {v: train.forecaster(store, s, lines=here & (group == v)) for v in ("high", "low")}

    def both(history, dept, horizon):
        return np.where((group == "high")[:, None], models["high"](history, dept, horizon), models["low"](history, dept, horizon))

    r = backtest.run_backtest(sales, info, {"Separate models": both}, origins, 4)
    one = pd.read_parquet(train.FORECASTS / "model_wide_4.parquet")
    r = pd.concat([r[r["store_id"].isin(stores)], one[one["model"].isin([calibrate.FINAL, "4-week average"])]]).merge(
        velocity_of(sales).reset_index(), on=["item_id", "store_id"])
    t = pd.concat([backtest.score(r, ["model"]).assign(velocity="all"), backtest.score(r, ["model", "velocity"])])
    t.to_csv(METRICS / "split_model_test.csv", index=False)
    print(t[["model", "velocity", "wape", "bias", "forecasts"]].round(4))


def velocity_of(sales: pd.DataFrame) -> pd.Series:
    c = load_config()["segments"]
    return backtest.velocity(sales, c["high_velocity_units"], c["velocity_weeks"])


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


def velocity_levels(r: pd.DataFrame) -> pd.DataFrame:
    """Error at each level, for high and low velocity apart. The groups are fixed before validation."""
    last = last_validation_week(load_config())
    sales, _ = backtest.sales_matrix(pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", last)]), last)
    r = r.merge(velocity_of(sales).reset_index(), on=["item_id", "store_id"])
    parts = [by_level(g).assign(velocity=v, bias=(g["forecast"] - g["actual"]).sum() / g["actual"].sum(), share_of_units=g["actual"].sum() / r["actual"].sum(),
                                lines=len(g[["item_id", "store_id"]].drop_duplicates())) for v, g in r.groupby("velocity")]
    return pd.concat(parts, ignore_index=True)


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
    velocity_levels(r).to_csv(METRICS / "error_by_velocity.csv", index=False)
    sources(r).to_csv(METRICS / "error_sources.csv", index=False)
    mixes(r).to_csv(METRICS / "model_mixes.csv", index=False)
    write_report()


def write_report() -> None:
    """Every number in the text is read from outputs/metrics/."""
    level, source = pd.read_csv(METRICS / "error_by_level.csv"), pd.read_csv(METRICS / "error_sources.csv")
    log, mix, m5 = (pd.read_csv(METRICS / f"{n}.csv") for n in ("experiments", "model_mixes", "m5_by_level"))
    total = pd.read_csv(METRICS / "four_week_total_test.csv").set_index("method")["wape"]
    models = pd.read_csv(METRICS / "model_comparison.csv").set_index(["model", "demand_type"])
    wide, full = (log[log["stage"] == s].set_index("setting") for s in ("wide", "full"))
    pct = "{:.1%}".format
    old = backtest.score(calibrate.load_average([train.CHOSEN, "Scaled, seed 1", "Scaled, seed 2"]).assign(model="old"), ["model"])["wape"].iloc[0]
    at = level.set_index(["level", "period"])
    part = source.set_index(["segment", "value"])
    ours, chance = part.loc[("all", "all"), "wape"], part.loc[("all", "all"), "luck_wape"]
    report.level_chart(level, "error_by_level.png")
    levels = md_table(pd.DataFrame([{"What is forecast": n, "Error, one week": pct(at.loc[(n, "one week"), "model_wape"]), "4-week average, one week":
                                     pct(at.loc[(n, "one week"), "simple_wape"]), "Error, 4-week total": pct(at.loc[(n, "4 weeks"), "model_wape"]),
                                     "4-week average, 4-week total": pct(at.loc[(n, "4 weeks"), "simple_wape"])} for n in LEVELS]))
    names = {"steady": "Steady (fewer than 1 in 10 weeks at zero)", "medium": "In between", "slow": "Slow (half the weeks or more at zero)"}

    def split(segment, title, labels=None):
        rows = [(v, t) for v, t in part.loc[segment].iterrows() if v != "new"]
        order = {v: i for i, v in enumerate([*names, "under 1", "1 to 5", "5 to 10", "10 to 25", "25 to 50", "over 50"])}
        return md_table(pd.DataFrame([{title: (labels or {}).get(v, v), "Error": pct(t["wape"]), "Of which luck, at least": pct(t["luck_wape"]),
                                       "Share of all error": pct(t["share_of_error"]), "Share of units sold": pct(t["share_of_units"])}
                                      for v, t in sorted(rows, key=lambda x: order[x[0]])]))

    tried = md_table(pd.DataFrame([{"Change": label, "Error on 2 stores": pct(wide.loc[n, "wape"]), "Bias": "{:+.1%}".format(wide.loc[n, "bias"]), "Used?": used} for n, label, used in (
        (train.CHOSEN, "Before", ""), ("Daily sales", "Add daily sales", "Yes"), (WEEKLY, "Also add nearby stores", "Yes"),
        ("Finer training", "Slower, finer training", "Yes"), (calibrate.FINAL, "All three together", "**Yes**"),
        ("Trained for the typical miss", "Aim at the typical miss, not the average", "No, forecasts run too low"))]))
    better = md_table(pd.DataFrame([{"Level": r["level"], "How much the winner cut the error of the best simple method":
                                     f"{1 - r['winner_wrmsse'] / r['best_benchmark_wrmsse']:.0%}"} for _, r in m5.iterrows()]))
    best_mix = (mix["model_alone_wape"] - mix["mix_wape"]).max()
    dead = part.loc[("dead", "no sale in the last 13 weeks")]
    alive = part.loc[("dead", "sold in the last 13 weeks"), "wape"]
    groups = pd.read_csv(METRICS / "error_by_velocity.csv").set_index(["velocity", "level", "period"])
    high, low = groups.loc[("high", "One product in one store", "one week")], groups.loc[("low", "One product in one store", "one week")]
    velocity_table = md_table(pd.DataFrame([{"What is forecast": n, "High velocity": pct(groups.loc[("high", n, "one week"), "model_wape"]),
                                             "4-week average, high": pct(groups.loc[("high", n, "one week"), "simple_wape"]),
                                             "Low velocity": pct(groups.loc[("low", n, "one week"), "model_wape"]),
                                             "4-week average, low": pct(groups.loc[("low", n, "one week"), "simple_wape"])} for n in LEVELS]))
    cut, (first, end) = (load_config()["segments"][k] for k in ("high_velocity_units", "velocity_weeks"))
    test = pd.read_csv(METRICS / "split_model_test.csv").set_index(["model", "velocity"])
    gain = test.loc[(calibrate.FINAL, "all"), "wape"] - test.loc[("Separate models", "all"), "wape"]
    split_text = (f"Training a separate model for each group changed the error from {test.loc[(calibrate.FINAL, 'all'), 'wape']:.2%} to "
                  f"{test.loc[('Separate models', 'all'), 'wape']:.2%} on 2 stores. " + ("We use one model for both, because the rule asked for a gain of 0.1 points." if gain < 0.001
                  else "That passes the 0.1-point rule."))
    (report.REPORTS / "forecast_error.md").write_text(f"""# Where the forecast error comes from

17 December 2026. Scores cover weeks 242 to 265. The final test weeks (266 to 277) have not been used. Error is WAPE: the total miss as a share of units sold.

**The short answer:** the model misses by {pct(ours)} for one product in one store in one week, down from {pct(old)}. About half of that is ordinary luck in what customers buy. For the decisions made at higher levels, the same forecasts miss by {pct(at.loc[("One product, all stores", "one week"), "model_wape"])} (a product across all stores), {pct(at.loc[("One department in one store", "one week"), "model_wape"])} (a department in one store) and {pct(at.loc[("One store", "one week"), "model_wape"])} (a whole store).

## Error at the levels a business plans at

![Error by planning level](figures/error_by_level.png)

{levels}

Adding up does not make the model better. Misses in both directions cancel out, so the question gets easier. Use the level that matches the decision: product and store for weekly orders, product for buying, department or store for budgets and staffing.

## Which products cause it

{split("demand_type", "Type of product", names)}

{split("volume", "Units sold per week, recent average")}

- **The smaller the seller, the larger the error.** If a product sells 3 a week, a miss of 1 is already 33%.
- **But most of the total error comes from steady sellers**, because they make up most of the units.
- **Luck** is the miss we would expect even if the model knew each product's true average and customers bought at random. It is an estimate. Real sales jump around more than this, so the part no model can remove is probably larger.

## High and low velocity

High velocity means at least {cut} units a week in that store, on average over weeks {first} to {end}. The groups were fixed before validation and never change.

{velocity_table}

High-velocity lines are {high["lines"] / (high["lines"] + low["lines"]):.0%} of all lines and {high["share_of_units"]:.0%} of units. Targets by group: beat the 4-week average for one product in one store, and stay under 10% for department and store totals. {split_text}

## What we tried, to bring it down

Tested on 2 stores and 2 windows first. The rules were written before the tests ([docs/error_reduction_rules.md](../docs/error_reduction_rules.md)).

{tried}

On all 10 stores, the new version has {pct(full.loc[calibrate.FINAL, "wape"])} error, and the average of 3 copies has {ours:.2%}. The version before had {old:.2%}.

What did not help:

- **Special methods for slow sellers.** The best one, TSB, had {pct(models.loc[("TSB", "slow"), "wape"])} error on slow sellers, against {pct(models.loc[("TSB", "slow"), "final_model_wape"])} for our model.
- **Mixing the model with other methods.** The best mix gained {100 * max(best_mix, 0):.2f} points, below the 0.1 we asked for.
- **A model trained on 4-week totals.** It had {pct(total["Model trained on 4-week totals"])} error on 2 stores, against {pct(total["Weekly forecasts added up"])} for the weekly forecasts added up.
- **A separate model for each velocity group.** The gain was {100 * gain:.2f} points on 2 stores, and slow sellers' forecasts ran lower.
- **Leaving out products that have stopped selling.** Lines with no sale in 13 weeks hold {pct(dead["share_of_error"])} of the error. Without them the figure would be {pct(alive)}. We keep them in, because that only changes what is counted.

## How this compares

The M5 competition used the same Walmart data, with all product groups and daily forecasts. Its paper scores teams with a different measure (WRMSSE), so the numbers can't be set against our percentages. What can be compared is how much the winner improved on the best simple method at each level:

{better}

So the best of thousands of teams gained very little for one product in one store, and a lot for totals. The authors put this down to randomness at the lowest level. Our gain at that level is {1 - ours / at.loc[("One product in one store", "one week"), "simple_wape"]:.0%}, but against a simpler method, with weekly sales and food only. It does not mean our model is better than theirs.

Source: Makridakis, Spiliotis and Assimakopoulos, [M5 accuracy competition: results, findings and conclusions](https://statmodeling.stat.columbia.edu/wp-content/uploads/2021/10/M5_accuracy_competition.pdf), tables 3 and B.

## Limits

- The new version was chosen on the weeks scored here, so expect the final test to be slightly worse.
- Sales are not demand. A product that was out of stock shows as zero.
- Every number comes from `outputs/metrics/`: `error_by_level.csv`, `error_sources.csv`, `experiments.csv`, `model_mixes.csv`, `four_week_total_test.csv`, `model_comparison.csv` and `m5_by_level.csv`.
""", encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:] == ["total"]:
        try_totals()
    elif sys.argv[1:] == ["split"]:
        try_split()
    else:
        main()
