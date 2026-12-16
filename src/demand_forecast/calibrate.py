"""Phase 10: correct the low forecasts and add a likely range, both learned from past forecast errors.

A correction factor is actual units divided by forecast units. The range comes from how far past results landed from their
forecasts, among similar forecasts. Everything is judged on windows that were not used to set it.

python -m demand_forecast.calibrate    write the Phase 10 tables and config/frozen_model.json. Needs train.py "full" for
                                       the 3 seeds, and models.py
"""
import json

import numpy as np
import pandas as pd
from scipy.stats import nbinom

from . import backtest, report, train
from .config import METRICS, PROCESSED, ROOT, last_validation_week, load_config, md_table

FORECASTS = METRICS.parent / "forecasts"
POINTS = (0.1, 0.5, 0.9)
FACTOR_GROUPS = {"No correction": None, "One factor": [], "By demand type": ["demand_type"], "By weeks ahead": ["horizon"],
                 "By weeks ahead and demand type": ["horizon", "demand_type"]}
SLOW_ONLY = "Slow sellers only (tried afterwards)"      # not in the rules, so it can inform but not be chosen
SIZE_EDGES = [0.5, 1, 2, 4, 7, 12, 20, 40, 80]
RANGE_GROUPS = {"By demand type": ["horizon", "demand_type"], "By forecast size": ["horizon", "size"],
                "By forecast size and unsteadiness": ["horizon", "size", "unsteady"]}
FINAL = "Daily sales, nearby stores, finer training"                   # replaced the Phase 7 version, see docs/error_reduction_rules.md
SEEDS = [FINAL, f"{FINAL}, seed 1", f"{FINAL}, seed 2"]
# Choices made by the rules in docs/phase10_rules.md
FACTORS = "No correction"
RANGE = "By forecast size and unsteadiness"
FROZEN = ROOT / "config" / "frozen_model.json"
MIN_GROUP = 200                          # smaller groups borrow the spread of the whole horizon


# Correction factors
def fit_factors(past: pd.DataFrame, by: list[str] | None) -> pd.DataFrame | float:
    if by is None:
        return 1.0
    if not by:
        return past["actual"].sum() / past["forecast"].sum()
    g = past.groupby(by, observed=True)[["actual", "forecast"]].sum()
    return (g["actual"] / g["forecast"]).rename("factor").reset_index()


def apply_factors(rows: pd.DataFrame, factors) -> np.ndarray:
    """Forecast times factor. A group that was never seen keeps its forecast."""
    if np.isscalar(factors):
        return rows["forecast"].to_numpy() * factors
    by = [c for c in factors.columns if c != "factor"]
    return rows["forecast"].to_numpy() * rows[by].merge(factors, on=by, how="left")["factor"].fillna(1).to_numpy()


def splits(origins: list[int], how: str):
    """Pairs of (windows used to learn, window scored). "others" uses the other windows, "earlier" only those before it."""
    for o in origins:
        past = [x for x in origins if (x != o if how == "others" else x < o)]
        if past:
            yield past, o


def try_factors(r: pd.DataFrame, how: str) -> pd.DataFrame:
    """Forecasts of each window, corrected with factors from other windows."""
    parts = []
    for name, by in FACTOR_GROUPS.items():
        for past, o in splits(sorted(r["origin"].unique()), how):
            rows = r[r["origin"] == o]
            parts.append(rows.assign(model=name, forecast=apply_factors(rows, fit_factors(r[r["origin"].isin(past)], by))))
    return pd.concat(parts, ignore_index=True)


# Likely range
def add_groups(r: pd.DataFrame) -> pd.DataFrame:
    """Groups known when the forecast is made: its size, and how much the line's sales usually vary (`variation`)."""
    return r.assign(size=np.searchsorted(SIZE_EDGES, r["forecast"], side="right"),
                    unsteady=np.searchsorted([0.35, 0.6, 1.0], r["variation"].fillna(1), side="right"))


def fit_range(past: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """For each group, the 10%, 50% and 90% points of result divided by forecast."""
    ratio = past.assign(ratio=past["actual"] / past["forecast"].clip(lower=0.05))
    q = lambda g: g["ratio"].quantile(list(POINTS)).unstack().set_axis(["low", "middle", "high"], axis=1)
    g = ratio.groupby(by, observed=True)
    t = q(g).assign(rows=g.size()).reset_index()
    whole = q(ratio.groupby("horizon"))
    small = t["rows"] < MIN_GROUP
    t.loc[small, ["low", "middle", "high"]] = whole.loc[t.loc[small, "horizon"]].to_numpy()
    return t


def apply_range(rows: pd.DataFrame, table: pd.DataFrame) -> pd.DataFrame:
    """Low, middle and high points in units, rounded to whole units because sales are counts."""
    by = [c for c in table.columns if c not in ("low", "middle", "high", "rows")]
    spread = rows[by].merge(table, on=by, how="left")[["low", "middle", "high"]]
    spread = spread.fillna(table[["low", "middle", "high"]].mean())
    out = np.round(spread.to_numpy() * rows["forecast"].clip(lower=0.05).to_numpy()[:, None])
    return pd.DataFrame(out, index=rows.index, columns=["low", "middle", "high"])


def curve_range(past: pd.DataFrame, rows: pd.DataFrame) -> pd.DataFrame:
    """Negative binomial curve around the forecast. Its spread comes from past errors of similar forecasts."""
    by = RANGE_GROUPS["By forecast size and unsteadiness"]
    e = past.assign(sq=(past["actual"] - past["forecast"]) ** 2, mean_sq=past["forecast"] ** 2)
    g = e.groupby(by, observed=True)[["sq", "forecast", "mean_sq"]].mean()
    extra = ((g["sq"] - g["forecast"]) / g["mean_sq"]).clip(lower=0.01).rename("extra").reset_index()   # spread = mean + extra * mean^2
    k = 1 / rows[by].merge(extra, on=by, how="left")["extra"].fillna(extra["extra"].median()).to_numpy()
    m = rows["forecast"].clip(lower=0.05).to_numpy()
    return pd.DataFrame({n: nbinom.ppf(q, k, k / (k + m)) for n, q in zip(("low", "middle", "high"), POINTS)}, index=rows.index)


def try_ranges(r: pd.DataFrame, how: str, factor_by: list[str] | None) -> pd.DataFrame:
    """Ranges around corrected forecasts. The scored window plays no part in the factors or the range."""
    parts = []
    for past, o in splits(sorted(r["origin"].unique()), how):
        seen, rows = r[r["origin"].isin(past)], r[r["origin"] == o]
        factors = fit_factors(seen, factor_by)
        seen, rows = (add_groups(x.assign(forecast=apply_factors(x, factors))) for x in (seen, rows))
        for name, by in RANGE_GROUPS.items():
            parts.append(pd.concat([rows.assign(method=name), apply_range(rows, fit_range(seen, by))], axis=1))
        parts.append(pd.concat([rows.assign(method="Negative binomial curve"), curve_range(seen, rows)], axis=1))
    return pd.concat(parts, ignore_index=True)


def range_score(r: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Share of results inside the range, below it and above it, its width, and pinball loss as a share of units sold."""
    y = r["actual"]
    loss = sum(np.maximum(q * (y - r[c]), (q - 1) * (y - r[c])) for c, q in zip(("low", "middle", "high"), POINTS)) / len(POINTS)
    t = r.assign(inside=(y >= r["low"]) & (y <= r["high"]), below=y < r["low"], above=y > r["high"], width=r["high"] - r["low"], loss=loss)
    g = t.groupby(by, observed=True)
    out = g[["inside", "below", "above"]].mean()
    out["width"], out["pinball"] = g["width"].sum() / g["actual"].sum(), g["loss"].sum() / g["actual"].sum()
    return out.assign(forecasts=g.size()).reset_index()


def load_average(seeds: list[str]) -> pd.DataFrame:
    """Average forecast of the named versions, with what was known about each line at each origin."""
    r = pd.read_parquet(FORECASTS / "model_validation.parquet")
    r = r[r["model"].isin(seeds)]
    if r["model"].nunique() != len(seeds):
        raise SystemExit("Score every seed first: train.py full ...")
    keys = ["origin", "horizon", "week", "item_id", "store_id", "dept_id"]
    r = r.groupby(keys, observed=True).agg(forecast=("forecast", "mean"), actual=("actual", "first"), versions=("forecast", "size")).reset_index()
    if not (r["versions"] == len(seeds)).all():
        raise ValueError("Some forecasts are missing for a seed")
    last = last_validation_week(load_config())
    weekly = pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", last)])
    sales, _ = backtest.sales_matrix(weekly, last)
    return r.drop(columns="versions").merge(pd.concat([line_facts(sales, o) for o in sorted(r["origin"].unique())]), on=["origin", "item_id", "store_id"])


def line_facts(sales: pd.DataFrame, origin: int) -> pd.DataFrame:
    """Demand type and variation of each line, from the weeks up to the origin."""
    recent = sales.loc[:, origin - 25:origin]
    facts = pd.DataFrame({"demand_type": backtest.demand_type(sales.loc[:, :origin], origin), "variation": recent.std(axis=1, ddof=0) / recent.mean(axis=1)})
    return facts.reset_index().assign(origin=origin)


def compare_models(average: pd.DataFrame) -> pd.DataFrame:
    """Each method against the frozen model on exactly the same forecasts."""
    keys = ["origin", "horizon", "item_id", "store_id"]
    ours = average[[*keys, "forecast"]].rename(columns={"forecast": "ours"})
    saved = pd.read_parquet(FORECASTS / "model_validation.parquet")
    others = pd.concat([pd.read_parquet(FORECASTS / "other_models.parquet"), saved[saved["model"].isin(["4-week average", *SEEDS])]])
    r = others.merge(ours, on=keys)
    parts = []
    for by in (["model"], ["model", "demand_type"]):
        a, b = backtest.score(r, by), backtest.score(r.assign(forecast=r["ours"]), by)
        parts.append(a[[*by, "wape", "bias", "units", "forecasts"]].assign(final_model_wape=b["wape"], final_model_bias=b["bias"]))
    t = pd.read_parquet(FORECASTS / "department_totals.parquet")
    group = ["store_id", "dept_id", "origin", "horizon"]
    ours = average.groupby(group)["forecast"].sum().rename("ours").reset_index()
    simple = saved[saved["model"] == "4-week average"].groupby(group)["forecast"].sum().rename("simple").reset_index()
    t = t.merge(ours, on=group).merge(simple, on=group)
    for name, column in (("Seasonal ARIMA", "forecast"), ("4-week average", "simple")):
        a, b = (backtest.score(t.assign(model=name, forecast=t[c]), ["model"]) for c in (column, "ours"))
        parts.append(a[["model", "wape", "bias", "units", "forecasts"]].assign(demand_type="store and department totals",
                     final_model_wape=b["wape"], final_model_bias=b["bias"]))
    return pd.concat(parts, ignore_index=True).fillna({"demand_type": "all"})[
        ["model", "demand_type", "wape", "bias", "final_model_wape", "final_model_bias", "units", "forecasts"]]


def factor_table(r: pd.DataFrame) -> pd.DataFrame:
    parts = []
    slow = r[r["demand_type"] == "slow"].groupby("origin")[["forecast", "actual"]].sum()
    (slow["forecast"] / slow["actual"] - 1).rename("bias").reset_index().to_csv(METRICS / "slow_seller_bias.csv", index=False)
    for how in ("others", "earlier"):
        f = try_factors(r, how)
        kinds = f[f["model"] == "By demand type"]
        plain = f[f["model"] == "No correction"]["forecast"].to_numpy()          # same row order in both
        f = pd.concat([f, kinds.assign(model=SLOW_ONLY, forecast=np.where(kinds["demand_type"] == "slow", kinds["forecast"], plain))])
        t = backtest.score(f, ["model"]).set_index("model")[["wape", "bias"]]
        windows = backtest.score(f, ["model", "origin"]).pivot(index="model", columns="origin", values="bias")
        kinds = backtest.score(f, ["model", "demand_type"]).pivot(index="model", columns="demand_type", values="bias")
        t = t.assign(average_window_bias=windows.abs().mean(axis=1), worst_window_bias=windows.abs().max(axis=1))
        t = t.join(windows.add_prefix("bias_origin_")).join(kinds.add_prefix("bias_"))
        parts.append(t.reset_index().rename(columns={"model": "correction"}).assign(learned_from=how))
    return pd.concat(parts, ignore_index=True)


def main() -> None:
    r = load_average(SEEDS)
    compare_models(r).to_csv(METRICS / "model_comparison.csv", index=False)
    factor_table(r).to_csv(METRICS / "bias_correction.csv", index=False)
    by = FACTOR_GROUPS[FACTORS]
    tried = {how: try_ranges(r, how, by) for how in ("others", "earlier")}
    pd.concat([range_score(t, ["method"]).assign(learned_from=how) for how, t in tried.items()]).to_csv(METRICS / "range_methods.csv", index=False)
    chosen = tried["others"][tried["others"]["method"] == RANGE]
    chosen.drop(columns=["method"]).to_parquet(FORECASTS / "final_validation.parquet", index=False)
    chosen = chosen.assign(all="all", forecast_size=pd.cut(chosen["forecast"], [-1, 1, 4, 12, 40, 1e9], labels=["under 1", "1 to 4", "4 to 12", "12 to 40", "over 40"]))
    segments = [range_score(chosen, [c]).rename(columns={c: "value"}).assign(segment=c)
                for c in ("all", "horizon", "origin", "store_id", "dept_id", "demand_type", "forecast_size")]
    pd.concat(segments).to_csv(METRICS / "range_segments.csv", index=False)
    # The frozen version learns its factors and range from all 6 validation windows
    factors = fit_factors(r, by)
    table = fit_range(add_groups(r.assign(forecast=apply_factors(r, factors))), RANGE_GROUPS[RANGE])
    s = train.settings()[FINAL]
    versions = {m.__name__: m.__version__ for m in (train.lgb, np, pd)}
    FROZEN.write_text(json.dumps({
        "setting": s.name, "seeds": [train.settings()[n].seed for n in SEEDS], "features": list(s.columns), "gap_rule": s.rule,
        "lightgbm": {**train.PARAMS, **dict(s.params)}, "rounds": train.ROUNDS, "versions": versions, "correction": FACTORS,
        "factors": factors if np.isscalar(factors) else factors.to_dict("list"), "range_method": RANGE,
        "range": table.to_dict("list")}, indent=1), encoding="utf-8", newline="\n")
    write_report()


def write_report() -> None:
    """Every number in the text is read from outputs/metrics/."""
    m = pd.read_csv(METRICS / "model_comparison.csv").set_index(["model", "demand_type"])
    b = pd.read_csv(METRICS / "bias_correction.csv").set_index(["learned_from", "correction"])
    seg = pd.read_csv(METRICS / "range_segments.csv").set_index(["segment", "value"])
    ways = pd.read_csv(METRICS / "range_methods.csv").set_index(["learned_from", "method"])
    log = pd.read_csv(METRICS / "experiments.csv").set_index(["stage", "setting"])
    slow = pd.read_csv(METRICS / "slow_seller_bias.csv")["bias"]
    pct, signed = "{:.1%}".format, "{:+.1%}".format
    base, totals = m.loc[("4-week average", "all")], "store and department totals"
    rows = [("4-week average", "all", "All lines"), ("Ridge regression", "all", "All lines"), ("TSB", "all", "All lines"),
            ("SBA (Syntetos-Boylan)", "all", "All lines"), ("Croston", "all", "All lines"), ("Exponential smoothing", "all", "Steady sellers"),
            ("Random forest, sample", "all", "1,000 lines"), ("Seasonal ARIMA", totals, "30 store and department totals")]
    report.comparison_chart([(f"{a.replace(', sample', '')}\n({c.lower()})", m.loc[(a, k), "wape"], m.loc[(a, k), "final_model_wape"]) for a, k, c in rows],
                            "model_comparison.png")
    models = md_table(pd.DataFrame([{"Method": a, "Compared on": c, "Its error": pct(m.loc[(a, k), "wape"]), "Our model's error, same rows":
                                     pct(m.loc[(a, k), "final_model_wape"])} for a, k, c in rows]))
    fixes = md_table(pd.DataFrame([{"Correction": n, "Error": f"{t['wape']:.2%}", "Total bias": signed(t["bias"]), "Average size of window bias":
                                    pct(t["average_window_bias"]), "Same, learned from earlier weeks only (5 windows)": pct(b.loc[("earlier", n), "average_window_bias"])}
                                   for n, t in b.loc["others"].iterrows()]))
    sizes = md_table(pd.DataFrame([{"Forecast, units per week": v, "Results inside the range": pct(t["inside"]), "Below it": pct(t["below"]), "Above it":
                                    pct(t["above"]), "Forecasts": f"{int(t['forecasts']):,}"} for v, t in seg.loc["forecast_size"].iterrows()]))
    tune = md_table(pd.DataFrame([{"Version": n, "Error on 2 stores": f"{log.loc[('screen', n), 'wape']:.2%}"} for n in
                                  (train.CHOSEN, "Scaled, Tweedie power 1.1", "Scaled, Tweedie power 1.4", "Scaled, smaller trees")]))
    old = backtest.score(load_average([train.CHOSEN, "Scaled, seed 1", "Scaled, seed 2"]).assign(model="old"), ["model"])["wape"].iloc[0]
    none, inside = b.loc[("others", "No correction")], seg.loc[("all", "all"), "inside"]
    (report.REPORTS / "model_final_version.md").write_text(f"""# The final model

Phase 10, updated on 17 December 2026 after a round of work to lower the error. The model is now frozen, which means nothing about it may change before the final test. The rules for every choice below were written down first, in [docs/phase10_rules.md](../docs/phase10_rules.md) and [docs/error_reduction_rules.md](../docs/error_reduction_rules.md). Scores cover weeks 242 to 265. The final test weeks (266 to 277) have not been used.

**Error** (WAPE) is the total forecast error as a share of units sold. **Bias** shows whether forecasts run too low (minus) or too high (plus) overall.

## Result

| Goal | Result | Met? |
| --- | --- | --- |
| Beat the 4-week average | {pct(base['final_model_wape'])} error against {pct(base['wape'])} | Yes |
| Total bias within 5% | {signed(base['final_model_bias'])} | Yes |
| The likely range holds 75% to 85% of results | {pct(inside)} | No, the range is too cautious |

The final model is the average of 3 copies, each trained with a different random seed. Averaging lowered the error from {m.loc[(FINAL, "all"), "wape"]:.2%} to {base['final_model_wape']:.2%}.

This replaces the version frozen on 16 December, which had {old:.1%} error. The new version also sees daily sales and nearby stores, and it trains more slowly. [forecast_error.md](forecast_error.md) explains where the remaining error comes from.

## No other method was better

![Error of each method against the final model](figures/model_comparison.png)

{models}

Each method is compared on the same forecasts as our model. The random forest learned from only 1,000 product and store lines, because it is slow. LightGBM trained on those same lines had {pct(m.loc[("LightGBM trained on the same sample", "all"), "wape"])} error, so it still won. Croston, SBA and TSB are made for products that sell now and then. On slow sellers the best of them, TSB, had {pct(m.loc[("TSB", "slow"), "wape"])} error against {pct(m.loc[("TSB", "slow"), "final_model_wape"])} for our model.

Three settings were tried on 2 stores for the first version. None was better than it:

{tune}

## The low forecasts could not be fixed safely

The model forecasts {pct(-base['final_model_bias'])} too low overall, and {pct(-m.loc[("TSB", "slow"), "final_model_bias"])} too low for slow sellers. We tried multiplying the forecasts by a correction, learned on some windows and scored on another.

{fixes}

- The corrections removed the total bias but raised the error by {100 * (b.loc[("others", "One factor"), "wape"] - none["wape"]):.1f} to {100 * (b.loc["others"].drop(SLOW_ONLY)["wape"].max() - none["wape"]):.1f} points. The rule allowed 0.1.
- The bias is not steady. For slow sellers it moved between {signed(slow.min())} and {signed(slow.max())} from one window to the next, so a fixed correction is often wrong. Learned from earlier weeks only, as in real use, the corrections hardly helped.
- So the final model has no correction. People ordering stock should know that it leans low for slow sellers. The safety stock in Phase 12 has to cover that.

## The likely range

Each forecast comes with a low and a high point. They come from how far past results landed from similar forecasts. The aim is that 8 in 10 results fall between them.

**{pct(inside)} of results fell inside, more than the 75% to 85% we aimed for.** The main reason is that sales are whole units. If a forecast is 1 unit a week, the range is most often 0 to 3, and a result can't fall below 0. For larger forecasts the range works as planned:

{sizes}

Of the 4 ways we tried to build the range, this one had the best score ({ways.loc[("others", RANGE), "pinball"]:.4f} pinball loss, lower is better, against {ways.loc["others"].drop(RANGE)["pinball"].min():.4f} for the next one).

## Limits

- Choices were made on the same weeks that are scored here, so expect the final test to be slightly worse.
- The range assumes that future errors look like recent ones. A sudden change, such as CA_2's jump in sales, would break that.
- A range for one product and week can't be added up to get a range for several weeks. Phase 12 needs its own.
- The other methods ran with one sensible setting each. Our model had 26 versions tried, so it got more attention.
- We did not test models that learn the range directly, or matching product forecasts to store totals. Both are slow or heavy on memory.

Every number comes from `outputs/metrics/`: `model_comparison.csv`, `bias_correction.csv`, `slow_seller_bias.csv`, `range_methods.csv`, `range_segments.csv` and `experiments.csv`.
""", encoding="utf-8")


if __name__ == "__main__":
    main()
