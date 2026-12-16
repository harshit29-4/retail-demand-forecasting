"""Phase 6b: promotions and stockouts in FreshRetailNet-50K (fresh food, 18 Chinese cities, 90 days).

Reads data/raw/freshretailnet only, and never touches the M5 database. Sales are in scaled units: the publisher
multiplied them by a hidden number, so percentages are meaningful and unit totals are only relative.

python -m demand_forecast.fresh      (with src on the path) writes every table, chart and the report
"""
import argparse
import time

import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .config import METRICS, RAW, load_config, md_table
from .report import BLUE, GRAY, GRID, INK, MUTED, ORANGE, _save, write

DAYS = 90
HOURS = range(6, 22)                     # the hours behind the publisher's stock_hour6_22_cnt
DEPTHS = ["40% or more", "30% to 40%", "20% to 30%", "10% to 20%", "5% to 10%", "1% to 5%", "No discount"]
NO_DISCOUNT = len(DEPTHS) - 1
ORIGINS = [61, 68, 75, 82]               # last known day of each 7-day forecast test. Day 0 is 28 March 2024


def load() -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """One row per product, store and day, with hourly sales and out-of-stock flags from 6:00 to 22:00."""
    path = str(RAW / "freshretailnet" / "train.parquet").replace("'", "''")
    table = duckdb.connect().sql(f"""SELECT store_id, product_id, city_id, first_category_id AS category, dt::DATE AS date,
        sale_amount, discount, stock_hour6_22_cnt AS out_hours, hours_sale, hours_stock_status FROM '{path}'
        ORDER BY store_id, product_id, date""").to_arrow_table()
    d = table.drop(["hours_sale", "hours_stock_status"]).to_pandas()
    n = len(d)
    hourly = lambda c, t: table[c].combine_chunks().flatten().to_numpy(zero_copy_only=False).reshape(n, 24)[:, 6:22].astype(t)
    sales, out = hourly("hours_sale", "f4"), hourly("hours_stock_status", bool)
    d["day"] = np.arange(n) % DAYS
    d["series"] = np.arange(n) // DAYS
    if not (d.groupby("series")[["store_id", "product_id"]].nunique().eq(1).all().all()
            and (out.sum(1) == d["out_hours"]).all()):
        raise ValueError("The file is not 90 days per product and store, or the stock hours do not match")
    d["units"] = sales.sum(1)
    d["depth"] = depth(d["discount"])
    return d, sales, out


def depth(discount: pd.Series) -> np.ndarray:
    """Discount band, 0 to 6. -1 marks values that cannot be trusted: a recorded discount of 0, below 0.3 or above 1.

    The file stores the price share that is left, so 0.9 means 10% off.
    """
    v = discount.to_numpy(float)
    band = np.digitize(v, [0.6, 0.7, 0.8, 0.9, 0.95, 0.99])
    return np.where((v < 0.3) | (v > 1.0001), -1, band)


def fit(y: np.ndarray, exposure: np.ndarray, keys: list[np.ndarray], rounds: int = 80, tol: float = 1e-4,
        start: list | None = None) -> list[np.ndarray]:
    """Fit y = exposure x one factor per group in each key (Poisson regression, solved by repeated scaling)."""
    factors = [f.copy() for f in start] if start else [np.ones(k.max() + 1) for k in keys]
    mu = exposure * predict(factors, keys)
    for _ in range(rounds):
        change = 0.0
        for k, f in zip(keys, factors):
            top, bottom = np.bincount(k, y, len(f)), np.bincount(k, mu, len(f))
            step = np.divide(top, bottom, out=np.ones(len(f)), where=bottom > 0)
            f *= step
            mu *= step[k]
            change = max(change, float(np.quantile(np.abs(step - 1), 0.99)))
        if change < tol:
            break
    return factors


def predict(factors: list, keys: list) -> np.ndarray:
    return np.prod([f[k] for f, k in zip(factors, keys)], axis=0)


def codes(values) -> np.ndarray:
    return pd.factorize(values)[0]


# ---------- promotions ----------

def _promo_rows(d: pd.DataFrame) -> pd.DataFrame:
    return d[(d["out_hours"] == 0) & (d["depth"] >= 0)]


def _promo_keys(x: pd.DataFrame, strict: bool) -> list:
    keys = [x["series"].to_numpy(), codes(x["store_id"].to_numpy() * 100 + x["day"].to_numpy())]
    if strict:
        keys.append(codes(x["product_id"].to_numpy() * 100 + x["day"].to_numpy()))
    return keys + [x["depth"].to_numpy()]


def promo_uplift(d: pd.DataFrame, seed: int, repeats: int = 30) -> pd.DataFrame:
    """Sales at each discount depth against no discount, for the same product in the same store.

    simple:  average of discounted days over the average of full-price days, with no controls.
    main:    controls for the product-store level and for how busy that store was that day.
    strict:  also controls for how that product sold everywhere that day, so it only compares stores that
             discounted the product with stores that did not. Anything shared by all stores is removed.
    Only days with no out-of-stock hour from 6:00 to 22:00. Ranges resample products.
    """
    x = _promo_rows(d)
    y, product = x["sale_amount"].to_numpy(), codes(x["product_id"])
    simple = x.groupby("depth")["sale_amount"].mean()
    out = pd.DataFrame({"depth": DEPTHS, "days": x["depth"].value_counts().sort_index().to_numpy(),
                        "simple": (simple / simple.iloc[-1] - 1).to_numpy()})
    rng = np.random.default_rng(seed)
    draws = rng.multinomial(product.max() + 1, np.full(product.max() + 1, 1 / (product.max() + 1)), size=repeats)
    for name, strict in (("main", False), ("strict", True)):
        keys = _promo_keys(x, strict)
        effect = lambda f: f[-1] / f[-1][NO_DISCOUNT] - 1
        best = fit(y, np.ones(len(x)), keys)
        out[name] = effect(best)
        boot = np.array([effect(fit(y * w[product], w[product].astype(float), keys, tol=5e-4, start=best)) for w in draws])
        out[f"{name}_low"], out[f"{name}_high"] = np.quantile(boot, 0.025, axis=0), np.quantile(boot, 0.975, axis=0)
    return out


def promo_by_group(d: pd.DataFrame, by: str, minimum: int = 300) -> pd.DataFrame:
    """Uplift per product or category at each depth from 10% off, for groups with enough days on both sides."""
    x = _promo_rows(d)
    keys = _promo_keys(x, False)
    factors = fit(x["sale_amount"].to_numpy(), np.ones(len(x)), keys)
    base = predict(factors[:-1], keys[:-1])
    t = pd.DataFrame({by: x[by].to_numpy(), "depth": x["depth"].to_numpy(), "y": x["sale_amount"].to_numpy(), "base": base})
    t = t.groupby([by, "depth"]).agg(days=("y", "size"), y=("y", "sum"), base=("base", "sum")).reset_index()
    ref = t[t["depth"] == NO_DISCOUNT].set_index(by)
    t = t[(t["depth"] <= 3) & (t["days"] >= minimum) & t[by].map(ref["days"]).ge(minimum)]
    t["uplift"] = (t["y"] / t["base"]) / t[by].map(ref["y"] / ref["base"]) - 1
    return t[[by, "depth", "days", "uplift"]].assign(depth=lambda v: [DEPTHS[i] for i in v["depth"]])


def spread(groups: pd.DataFrame) -> pd.DataFrame:
    g = groups.groupby("depth")["uplift"]
    return pd.DataFrame({"groups": g.size(), "low_quarter": g.quantile(0.25), "middle": g.median(),
                         "high_quarter": g.quantile(0.75), "share_with_no_lift": g.apply(lambda v: (v <= 0).mean())}
                        ).reindex(DEPTHS[:4]).rename_axis("depth").reset_index()


def promo_timing(d: pd.DataFrame) -> pd.DataFrame:
    """Sales on each day before, during and after a discount of 10% or more, against quiet full-price days."""
    promo = (d["discount"] <= 0.9).to_numpy()
    new = d["day"].to_numpy() == 0
    change = new | np.r_[True, promo[1:] != promo[:-1]]
    run = np.cumsum(change) - 1
    start = np.flatnonzero(change)
    length = np.diff(np.r_[start, len(d)])
    position = np.arange(len(d)) - start[run]
    left = length[run] - 1 - position
    at_start, at_end = new[start][run], np.r_[new[start][1:], True][run]
    k = np.zeros(len(d), int)                                # 0 = full price, more than 7 days from any discount
    before, after = ~promo & (left < 7) & ~at_end, ~promo & (position < 7) & ~at_start
    k[before] = 1 + left[before]
    k[after] = 8 + position[after]
    k[before & after] = 23                                   # between two discounts
    k[promo] = 15 + np.minimum(position[promo], 7)
    k[promo & at_start] = 24                                 # already running on the first day of data
    ok = ((d["out_hours"] == 0) & (d["depth"] >= 0)).to_numpy()
    x = d[ok]
    f = fit(x["sale_amount"].to_numpy(), np.ones(len(x)), _promo_keys(x, False)[:2] + [k[ok]])[-1]
    count = np.bincount(k[ok], minlength=25)
    rows = [("before", -i, i) for i in range(7, 0, -1)] + [("during", i + 1, 15 + i) for i in range(8)]
    rows += [("after", i + 1, 8 + i) for i in range(7)]
    return pd.DataFrame([{"period": p, "day": day, "days": count[i], "effect": f[i] / f[0] - 1} for p, day, i in rows])


# ---------- stockouts ----------

def hour_shares(d: pd.DataFrame, sales: np.ndarray, out: np.ndarray) -> np.ndarray:
    """Share of a normal day's sales in each hour, per category, weekdays and weekends apart. Fully stocked days only."""
    group = d["category"].to_numpy() * 2 + (pd.to_datetime(d["date"]).dt.day_of_week >= 5).to_numpy()
    stocked = ~out.any(1)
    shares = np.zeros((group.max() + 1, len(HOURS)))
    for g in np.unique(group):
        total = sales[stocked & (group == g)].sum(0)
        shares[g] = total / total.sum()
    return shares[group]


def demand_keys(d: pd.DataFrame) -> list:
    band = np.where(d["depth"] < 0, len(DEPTHS), d["depth"])
    return [d["series"].to_numpy(), codes(d["store_id"].to_numpy() * 100 + d["day"].to_numpy()), band]


def lost_sales(sales: np.ndarray, out: np.ndarray, shares: np.ndarray, keys: list) -> dict[str, np.ndarray]:
    """Three estimates of sales lost in out-of-stock hours, per row.

    low:    demand on stockout days was like fully stocked days for that product, store day and discount.
    middle: the same model, fitted on the in-stock hours of every day. Busier days sell out more, so this is higher.
    high:   middle, moved part of the way towards how busy that day was before the shelf emptied.
    """
    hidden = np.where(out, shares, 0).sum(1)
    open_share = 1 - hidden
    sold = np.where(out, 0, sales).sum(1)
    stocked = ~out.any(1)
    usual = lambda y, w: predict(fit(y, w, keys), keys)
    quiet = usual(np.where(stocked, sold, 0), stocked.astype(float))
    middle = usual(sold, open_share)
    late = np.where(out, sales, 0).sum(1)                    # a few sales are recorded in flagged hours
    net = lambda demand: np.maximum(demand * hidden - late, 0)
    return {"low": net(quiet), "middle": net(middle), "high": net(middle * (sold + 1) / (middle * open_share + 1))}


def check_lost_sales(d, sales, out, shares, keys, seed: int) -> pd.DataFrame:
    """Hide hours on 10% of fully stocked days, copying real stockout patterns, and compare with the true sales."""
    rng = np.random.default_rng(seed)
    stocked = np.flatnonzero(~out.any(1))
    test = np.sort(rng.choice(stocked, len(stocked) // 10, replace=False))
    hidden = out.copy()
    hidden[test] = out[rng.choice(np.flatnonzero(out.any(1)), len(test))]
    truth = np.where(hidden[test], sales[test], 0).sum(1)
    visible = np.where(hidden, 0, sales)
    share = np.where(hidden[test], shares[test], 0).sum(1)
    s = d["series"].to_numpy()
    average = lambda keep: (np.bincount(s, np.where(keep, visible.sum(1), 0)) / np.maximum(np.bincount(s, keep), 1))[s[test]]
    full_day = average(~hidden.any(1))
    same_day = np.where(share < 0.9, visible[test].sum(1) / np.maximum(1 - share, 0.1), full_day)
    estimates = lost_sales(visible, hidden, shares, keys)
    guesses = {"No correction": np.zeros(len(test)),
               "Average of all days, stockouts included": average(np.ones(len(d), bool)) * share,
               "Average of fully stocked days": full_day * share, "Scale up the same day": same_day * share,
               "Model, low": estimates["low"][test], "Model, middle": estimates["middle"][test],
               "Model, high": estimates["high"][test]}
    return pd.DataFrame([{"method": m, "bias": g.sum() / truth.sum() - 1, "wape": np.abs(g - truth).sum() / truth.sum()}
                         for m, g in guesses.items()])


def exposure(d: pd.DataFrame, lost: dict, by=None) -> pd.DataFrame:
    """Lost units and share of demand unmet, for everything or per group."""
    t = pd.DataFrame({"segment": "All" if by is None else np.asarray(by), "sold": d["units"], "out": d["out_hours"] / len(HOURS),
                      "any": d["out_hours"] > 0, "all_day": d["out_hours"] == len(HOURS), **lost})
    g = t.groupby("segment", sort=True)
    r = pd.DataFrame({"days": g.size(), "share_of_hours_out": g["out"].mean(), "days_with_a_stockout": g["any"].mean(),
                      "days_out_all_day": g["all_day"].mean(), "units_sold": g["sold"].sum()})
    for k in lost:
        r[f"lost_units_{k}"] = g[k].sum()
    for k in lost:
        r[f"unmet_{k}"] = r[f"lost_units_{k}"] / (r[f"lost_units_{k}"] + r["units_sold"])
    return r.reset_index()


def stockouts_by_hour(sales, out) -> pd.DataFrame:
    return pd.DataFrame({"hour": list(HOURS), "share_out": out.mean(0),
                         "share_of_sales_when_stocked": sales[~out.any(1)].sum(0) / sales[~out.any(1)].sum()})


def promo_stockouts(d: pd.DataFrame) -> pd.DataFrame:
    """Do discounts empty shelves? Out-of-stock hours per depth, raw and for the same product and store day."""
    x = d[d["depth"] >= 0]
    f = fit(x["out_hours"].to_numpy(float), np.ones(len(x)), _promo_keys(x, False))[-1]
    return pd.DataFrame({"depth": DEPTHS, "share_of_hours_out": (x.groupby("depth")["out_hours"].mean() / len(HOURS)).to_numpy(),
                         "change_after_controls": f / f[NO_DISCOUNT] - 1})


# ---------- zero-sales runs ----------

def find_runs(flag: np.ndarray) -> pd.DataFrame:
    """Unbroken runs of True in each row of a series-by-day table."""
    edge = np.diff(np.pad(flag.astype(int), ((0, 0), (1, 1))), axis=1)
    series, start = np.nonzero(edge == 1)
    _, end = np.nonzero(edge == -1)
    return pd.DataFrame({"series": series, "start": start, "days": end - start})


def zero_runs(d: pd.DataFrame) -> pd.DataFrame:
    units = d["sale_amount"].to_numpy().reshape(-1, DAYS)
    hours = d["out_hours"].to_numpy().reshape(-1, DAYS)
    runs = find_runs(units == 0)
    total = lambda m: np.pad(np.cumsum(m, 1, dtype=float), ((0, 0), (1, 0)))
    u, h, a = total(units), total(hours), total(hours == len(HOURS))
    s, i = runs["series"].to_numpy(), runs["start"].to_numpy()
    j, k = i + runs["days"].to_numpy(), np.maximum(i - 28, 0)
    runs["out_share"] = (h[s, j] - h[s, i]) / (runs["days"] * len(HOURS))
    runs["days_out_all_day"] = (a[s, j] - a[s, i]).astype(int)
    runs["usual_units"] = np.where(i - k >= 7, (u[s, i] - u[s, k]) / np.maximum(i - k, 1), np.nan)
    runs["came_back"] = j < DAYS
    return runs


def run_lengths(runs: pd.DataFrame) -> pd.DataFrame:
    names = ["1 day", "2 to 3 days", "4 to 7 days", "8 days or more"]
    g = runs.assign(run_length=pd.cut(runs["days"], [0, 1, 3, 7, DAYS], labels=names)).groupby("run_length", observed=True)
    return pd.DataFrame({"runs": g.size(), "share_of_runs": g.size() / len(runs), "zero_days": g["days"].sum(),
                         "share_of_zero_days": g["days"].sum() / runs["days"].sum(),
                         "days_out_all_day": g["days_out_all_day"].sum() / g["days"].sum(),
                         "runs_mostly_out_of_stock": g["out_share"].apply(lambda v: (v >= 0.5).mean()),
                         "came_back": g["came_back"].mean()}).reset_index()


def run_frequency(runs: pd.DataFrame, series: int) -> pd.DataFrame:
    count = np.bincount(runs["series"], minlength=series)
    return pd.DataFrame({"zero_runs_in_90_days": ["0", "1", "2 to 3", "4 to 9", "10 or more"],
                         "share_of_series": [np.mean(count == 0), np.mean(count == 1), np.mean((count >= 2) & (count <= 3)),
                                             np.mean((count >= 4) & (count <= 9)), np.mean(count >= 10)]})


def zero_rule(runs: pd.DataFrame, units: np.ndarray) -> pd.DataFrame:
    """Test the kind of rule used on M5: a long enough run of zeros in a good enough seller is a possible stockout.

    right: flagged runs that really were out of stock for at least half of their hours.
    found: real zero-sales stockout runs that the rule catches.
    """
    known = runs[runs["usual_units"].notna()]
    real = known["out_share"] >= 0.5
    levels = {"Any product": 0.0, "Top half of sellers": np.median(units), "Top quarter of sellers": np.quantile(units, 0.75)}
    rows = []
    for days in (1, 2, 3):
        for name, level in levels.items():
            flag = (known["days"] >= days) & (known["usual_units"] >= level)
            rows.append({"minimum_days": days, "sellers": name, "flagged": int(flag.sum()),
                         "right": real[flag].mean(), "found": flag[real].mean()})
    return pd.DataFrame(rows)


# ---------- forecasts for occasional sellers ----------

def occasional(units: np.ndarray, stocked: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Average days between sales of 1.32 or more (the usual cut-off), from recorded sales and from stocked days only."""
    gap = lambda keep: keep.sum(1) / np.maximum(((units > 0) & keep).sum(1), 1)
    return gap(np.ones_like(stocked)) >= 1.32, gap(stocked) >= 1.32


def intermittent(history: np.ndarray, alpha: float = 0.1, beta: float = 0.1) -> dict[str, np.ndarray]:
    """Croston, Syntetos-Boylan (SBA) and TSB forecasts per day. Missing days (NaN) are skipped, not read as zero."""
    n = len(history)
    seen, sold = ~np.isnan(history), np.nan_to_num(history) > 0
    count = np.maximum(sold.sum(1), 1)
    size = np.where(sold, np.nan_to_num(history), 0).sum(1) / count          # start from the history average
    interval = np.maximum(seen.sum(1), 1) / count
    size_t, chance, waited = size.copy(), 1 / interval, np.ones(n)
    for t in range(history.shape[1]):
        s, v = sold[:, t], np.nan_to_num(history[:, t])
        size = np.where(s, size + alpha * (v - size), size)
        interval = np.where(s, interval + alpha * (waited - interval), interval)
        size_t = np.where(s, size_t + alpha * (v - size_t), size_t)
        chance = np.where(seen[:, t], chance + beta * (s - chance), chance)
        waited = np.where(s, 1, waited + seen[:, t])
    any_sale = sold.any(1)
    croston = np.where(any_sale, size / interval, 0)
    return {"Croston": croston, "SBA (Syntetos-Boylan)": croston * (1 - alpha / 2), "TSB": np.where(any_sale, size_t * chance, 0)}


def compare_methods(units: np.ndarray, out_hours: np.ndarray, group: np.ndarray, origins=ORIGINS) -> pd.DataFrame:
    """Forecast the next 7 days for the chosen series. Scored on fully stocked days only, where sales equal demand."""
    u, h, rows = units[group], out_hours[group], []
    for source in ("Recorded sales", "Fully out days removed"):
        totals = {}
        for o in origins:
            history = u[:, :o + 1].astype(float)
            if source != "Recorded sales":
                history = np.where(h[:, :o + 1] == len(HOURS), np.nan, history)
            with np.errstate(all="ignore"):
                mean = lambda k: np.nan_to_num(np.nansum(history[:, -k:], 1) / (~np.isnan(history[:, -k:])).sum(1))
                f = intermittent(history) | {"Average of last 7 days": mean(7), "Average of last 28 days": mean(28),
                                             "Always zero": np.zeros(len(history))}
            actual, ok = u[:, o + 1:o + 8], h[:, o + 1:o + 8] == 0
            for name, v in f.items():
                error = np.where(ok, v[:, None] - actual, 0)
                a = totals.setdefault(name, np.zeros(3))
                a += [np.abs(error).sum(), error.sum(), np.where(ok, actual, 0).sum()]
        rows += [{"history_used": source, "method": m, "wape": a[0] / a[2], "bias": a[1] / a[2]} for m, a in totals.items()]
    return pd.DataFrame(rows).sort_values(["history_used", "wape"], ignore_index=True)


# ---------- everything together ----------

def analyse() -> dict[str, pd.DataFrame]:
    began = time.time()
    say = lambda text: print(f"[{time.time() - began:4.0f}s] {text}", flush=True)
    seed = load_config()["project"]["random_seed"]
    d, sales, out = load()
    say("Data loaded. Estimating promotion effects")
    products = promo_by_group(d, "product_id")
    r = {"promo_uplift": promo_uplift(d, seed), "promo_by_product": products, "promo_product_spread": spread(products),
         "promo_by_category": promo_by_group(d, "category"), "promo_timing": promo_timing(d), "promo_stockouts": promo_stockouts(d)}
    say("Estimating lost sales")
    shares, keys = hour_shares(d, sales, out), demand_keys(d)
    lost = lost_sales(sales, out, shares, keys)
    r["stockout_exposure"] = exposure(d, lost)
    r["stockout_by_category"] = exposure(d, lost, d["category"]).sort_values("lost_units_middle", ascending=False)
    band = np.where(d["depth"] < 0, "Discount not usable", np.array(DEPTHS + [""])[d["depth"]])
    r["stockout_by_depth"] = exposure(d, lost, band).set_index("segment").reindex([*DEPTHS, "Discount not usable"]).reset_index()
    part_day = np.select([d["out_hours"] == 0, d["out_hours"] == len(HOURS)], ["In stock all day", "Out all day"], "Out part of the day")
    r["stockout_by_day_type"] = exposure(d, lost, part_day)
    per_series = np.sort(np.bincount(d["series"], lost["middle"]))[::-1]
    r["stockout_concentration"] = pd.DataFrame({"top_share_of_series": [0.1, 0.2, 0.5], "share_of_lost_units": [
        per_series[:int(len(per_series) * q)].sum() / per_series.sum() for q in (0.1, 0.2, 0.5)]})
    r["stockout_by_hour"] = stockouts_by_hour(sales, out)
    say("Checking the lost sales estimate on hidden days")
    r["lost_sales_check"] = check_lost_sales(d, sales, out, shares, keys, seed)
    say("Zero-sales runs and forecasts for occasional sellers")
    units, hours = d["sale_amount"].to_numpy().reshape(-1, DAYS), d["out_hours"].to_numpy().reshape(-1, DAYS)
    runs = zero_runs(d)
    r["zero_run_lengths"], r["zero_run_frequency"] = run_lengths(runs), run_frequency(runs, len(units))
    r["zero_rule"] = zero_rule(runs, units.mean(1))
    zero = units == 0
    r["zero_days"] = pd.DataFrame([{"share_of_days": zero.mean(), "out_all_day": (hours[zero] == 16).mean(),
                                    "out_part_of_day": ((hours[zero] > 0) & (hours[zero] < 16)).mean(), "in_stock_all_day": (hours[zero] == 0).mean()}])
    raw, true = occasional(units, hours < len(HOURS))
    # Chosen on days before the first test, so that the choice does not use the days being scored
    group, _ = occasional(units[:, :ORIGINS[0] + 1], hours[:, :ORIGINS[0] + 1] < len(HOURS))
    r["occasional_sellers"] = pd.DataFrame([{"series": len(units), "occasional_from_recorded_sales": raw.sum(),
                                             "still_occasional_on_stocked_days": (raw & true).sum(), "series_in_method_test": group.sum()}])
    r["method_test"] = compare_methods(units, hours, group)
    return r


# ---------- charts ----------

def _style(ax, axis="y"):
    ax.grid(True, axis=axis, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def _below(ax, columns: int, gap: float = -0.18):
    ax.legend(fontsize=9, loc="upper center", ncol=columns, bbox_to_anchor=(0.5, gap))


def chart_uplift(t: pd.DataFrame):
    t = t[t["depth"] != DEPTHS[NO_DISCOUNT]].iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    y = np.arange(len(t))
    for name, label, color, shift in (("main", "Same product and store, busy days allowed for", BLUE, 0.13),
                                      ("strict", "Also against stores not discounting it that day", ORANGE, -0.13)):
        ax.hlines(y + shift, t[f"{name}_low"] * 100, t[f"{name}_high"] * 100, color=color, lw=2)
        ax.plot(t[name] * 100, y + shift, "o", color=color, ms=8, label=label)
    ax.plot(t["simple"] * 100, y, "D", mfc="white", mec=MUTED, mew=1.5, ms=7, label="Simple average, no controls")
    ax.axvline(0, color=MUTED, lw=1)
    ax.set_yticks(y, [f"{d} off" for d in t["depth"]])
    ax.set_xlabel("Extra sales against full price (%)")
    _style(ax, "x")
    _below(ax, 2)
    _save(fig, "fresh_uplift.png")


def chart_timing(t: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(9, 3.8))
    x = np.arange(len(t))
    ax.bar(x, t["effect"] * 100, 0.75, color=[ORANGE if p == "during" else GRAY for p in t["period"]])
    ax.axhline(0, color=MUTED, lw=1)
    ax.set_xticks(x, [str(d) if p != "during" or d < 8 else "8+" for p, d in zip(t["period"], t["day"])])
    for p, label in (("before", "Days before the discount"), ("during", "Day of the discount"), ("after", "Days after it ended")):
        ax.text(x[t["period"] == p].mean(), t["effect"].max() * 112, label, ha="center", color=INK, fontsize=9)
    ax.set_ylim(min(t["effect"].min() * 130, -8), t["effect"].max() * 125)
    ax.set_ylabel("Sales against quiet full-price days (%)")
    _style(ax)
    _save(fig, "fresh_timing.png")


def chart_hours(t: pd.DataFrame):
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), sharex=True)
    for ax, col, title, color in ((axes[0], "share_out", "Products out of stock (%)", ORANGE),
                                  (axes[1], "share_of_sales_when_stocked", "Share of the day's sales on stocked days (%)", BLUE)):
        ax.bar(t["hour"], t[col] * 100, 0.8, color=color)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("Hour of the day")
        _style(ax)
    _save(fig, "fresh_hours.png")


def chart_unmet(t: pd.DataFrame, names: list):
    t = t.set_index("segment").reindex(names).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 0.34 * len(t) + 1.2))
    y = np.arange(len(t))
    ax.hlines(y, t["unmet_low"] * 100, t["unmet_high"] * 100, color=BLUE, lw=3, alpha=0.4, label="Low to high estimate")
    ax.plot(t["unmet_middle"] * 100, y, "o", color=BLUE, ms=8, label="Middle estimate")
    ax.set_yticks(y, [f"Category {n}" if n != "All" else "All products" for n in t.index])
    ax.set_xlim(0)
    ax.set_xlabel("Demand not met because the shelf was empty (%)")
    _style(ax, "x")
    _below(ax, 2, -0.16)
    _save(fig, "fresh_unmet.png")


def chart_zero_runs(t: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(8, 3.6))
    for i, (col, label, color) in enumerate((("share_of_runs", "Share of runs", GRAY), ("share_of_zero_days", "Share of zero-sales days", BLUE),
                                             ("days_out_all_day", "Zero days out of stock all day", ORANGE))):
        x = np.arange(len(t)) + (i - 1) * 0.27
        ax.bar(x, t[col] * 100, 0.25, color=color, label=label)
        for a, v in zip(x, t[col] * 100):
            ax.text(a, v + 1, f"{v:.0f}%", ha="center", fontsize=9)
    ax.set_xticks(range(len(t)), t["run_length"])
    ax.set_ylabel("Share (%)")
    ax.margins(y=0.12)
    _style(ax)
    _below(ax, 3, -0.1)
    _save(fig, "fresh_zero_runs.png")


def chart_methods(t: pd.DataFrame):
    t = t[t["method"] != "Always zero"]
    order = t[t["history_used"] == "Recorded sales"].sort_values("wape")["method"].tolist()[::-1]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True)
    for ax, col, title in ((axes[0], "wape", "Total error, WAPE (%)"), (axes[1], "bias", "Bias (%). Below zero is too low")):
        for source, color, shift in (("Recorded sales", GRAY, 0.19), ("Fully out days removed", BLUE, -0.19)):
            v = t[t["history_used"] == source].set_index("method")[col].reindex(order) * 100
            ax.barh(np.arange(len(v)) + shift, v, 0.36, color=color, label=f"History: {source.lower()}")
        ax.axvline(0, color=MUTED, lw=1)
        ax.set_yticks(range(len(order)), order)
        ax.set_title(title, fontsize=10)
        _style(ax, "x")
    _below(axes[0], 2, -0.1)
    _save(fig, "fresh_methods.png")


def charts(r: dict) -> None:
    chart_uplift(r["promo_uplift"])
    chart_timing(r["promo_timing"])
    chart_hours(r["stockout_by_hour"])
    top = r["stockout_by_category"].sort_values("units_sold", ascending=False).head(10).sort_values("unmet_middle", ascending=False)
    both = pd.concat([r["stockout_exposure"], r["stockout_by_category"]])
    chart_unmet(both, ["All", *top["segment"]])
    chart_zero_runs(r["zero_run_lengths"])
    chart_methods(r["method_test"])


def save(r: dict) -> None:
    METRICS.mkdir(parents=True, exist_ok=True)
    for name, t in r.items():
        t.to_csv(METRICS / f"fresh_{name}.csv", index=False)


def load_saved() -> dict[str, pd.DataFrame]:
    return {f.stem.removeprefix("fresh_"): pd.read_csv(f) for f in sorted(METRICS.glob("fresh_*.csv"))}


def findings(r: dict) -> list[dict]:
    """The written findings. Every number is read from the tables, so the text cannot drift from the data."""
    up, sp = r["promo_uplift"].set_index("depth"), r["promo_product_spread"].set_index("depth")
    tm = r["promo_timing"].set_index(["period", "day"])["effect"]
    ps, al = r["promo_stockouts"].set_index("depth"), r["stockout_exposure"].iloc[0]
    dt = r["stockout_by_day_type"].set_index("segment")
    hr = r["stockout_by_hour"].set_index("hour")["share_out"]
    ck = r["lost_sales_check"].set_index("method")
    zd, zl = r["zero_days"].iloc[0], r["zero_run_lengths"].set_index("run_length")
    zf = r["zero_run_frequency"].set_index("zero_runs_in_90_days")["share_of_series"]
    rule = r["zero_rule"].set_index(["minimum_days", "sellers"])
    oc, mt = r["occasional_sellers"].iloc[0], r["method_test"].set_index(["history_used", "method"])
    top = r["stockout_concentration"].set_index("top_share_of_series")["share_of_lost_units"]
    whole, signed, one = "{:.0%}".format, "{:+.0%}".format, "{:.1%}".format
    a, b, c = "10% to 20%", "20% to 30%", "30% to 40%"
    both = lambda k: f"{signed(up.loc[k, 'strict'])} to {signed(up.loc[k, 'main'])}"
    raw, clean = "Recorded sales", "Fully out days removed"
    sba = "SBA (Syntetos-Boylan)"
    return [
        {"title": "Deeper discounts go with clearly higher sales", "chart": "fresh_uplift.png",
         "text": f"On fully stocked days, 10% to 20% off goes with {both(a)} sales, 20% to 30% off with {both(b)}, and 30% to 40% off with {both(c)}. "
                 "The lower figure compares stores that discounted a product with stores that did not on the same day. The higher one compares "
                 f"the same product and store over time. A simple average would show only {signed(up.loc[a, 'simple'])} for 10% to 20% off, because "
                 "slower products are discounted more often. Discounts above 40% show the largest effect but also the widest range.",
         "use": "Use these ranges for the promotion scenario in Phase 12. They come from fresh food in China, so call them a scenario, never a Walmart result."},
        {"title": "The effect differs a lot between products", "chart": "fresh_uplift.png", "repeat": True,
         "text": f"At 20% to 30% off, the middle half of {sp.loc[b, 'groups']:.0f} products gained between {whole(sp.loc[b, 'low_quarter'])} and "
                 f"{whole(sp.loc[b, 'high_quarter'])}. About {whole(sp.loc[b, 'share_with_no_lift'])} of them gained nothing.",
         "use": "Test a low, middle and high uplift. One average would hide most of the risk."},
        {"title": "Sales rise on the first day and do not dip afterwards", "chart": "fresh_timing.png",
         "text": f"Sales are {signed(tm['during', 1])} on the first day of a discount of 10% or more and {signed(tm['during', 5])} by the fifth. In the week after "
                 f"it ends they stay {signed(tm['after'].min())} to {signed(tm['after'].max())} against quiet days, so there is no sign that shoppers stocked up. "
                 f"Sales were already {whole(abs(tm['before'].mean()))} below normal in the week before, so stores may pick slow moments to discount.",
         "use": "No pay-back week is needed for fresh food. Food that keeps may behave differently, so test one for M5."},
        {"title": "About a fifth of demand was not met because shelves were empty", "chart": "fresh_unmet.png",
         "text": f"Products were out of stock for {whole(al['share_of_hours_out'])} of opening hours, and {whole(al['days_with_a_stockout'])} of days had at least one empty hour. "
                 f"I estimate that {whole(al['unmet_low'])} to {whole(al['unmet_high'])} of demand was lost, or {al['lost_units_low']:,.0f} to {al['lost_units_high']:,.0f} scaled units "
                 f"against {al['units_sold']:,.0f} sold. Most of it ({whole(dt.loc['Out part of the day', 'lost_units_middle'] / al['lost_units_middle'])}) was lost on days that were only partly "
                 f"out of stock, which daily sales figures do not show. The worst 10% of product-store lines make up {whole(top[0.1])} of the loss.",
         "use": "Report lost units and percentage unmet the same way in Phase 12. Sales records understate demand, so a model trained on them will too."},
        {"title": "Shelves empty through the day, and more often during discounts", "chart": "fresh_hours.png",
         "text": f"Out-of-stock products rise from {whole(hr[7])} at 7:00 to {whole(hr[21])} at 21:00. For the same product and store day, discounts of 10% or more go with "
                 f"{whole(ps.loc[[a, b, c, '40% or more'], 'change_after_controls'].min())} to {whole(ps.loc[[a, b, c, '40% or more'], 'change_after_controls'].max())} more out-of-stock hours.",
         "use": "A promotion scenario without extra stock should show more stockouts. Measure promotion effects on stocked days only, or they look too small."},
        {"title": "Most zero-sales days are empty shelves, not missing demand", "chart": "fresh_zero_runs.png",
         "text": f"Only {one(zd['share_of_days'])} of days had no sales, and {whole(zd['out_all_day'])} of those were out of stock all day. The longer the run, the surer it is: "
                 f"{whole(zl.loc['1 day', 'days_out_all_day'])} of days in 1-day runs against {whole(zl.loc['4 to 7 days', 'days_out_all_day'])} in runs of 4 to 7 days. "
                 f"{whole(zl.loc['1 day', 'share_of_runs'])} of runs last one day, and {whole(1 - zf['0'])} of product-store lines had at least one run in 90 days. "
                 f"A rule that flags runs of 3 days or more is right {whole(rule.loc[(3, 'Any product'), 'right'])} of the time, but finds only "
                 f"{whole(rule.loc[(3, 'Any product'), 'found'])} of the zero-sales stockouts.",
         "use": "This supports flagging long zero runs in M5 as possible stockouts. It also shows that such a flag misses most of them. M5 counts weeks, not days, so the percentages do not carry over."},
        {"title": "Most 'occasional sellers' here were just out of stock", "chart": "fresh_methods.png",
         "text": f"From recorded sales, {oc['occasional_from_recorded_sales']:,.0f} of {oc['series']:,.0f} lines look like occasional sellers. Without the days that were fully out of stock, "
                 f"only {oc['still_occasional_on_stocked_days']:,.0f} do. In a 7-day forecast test on {oc['series_in_method_test']:,.0f} such lines, scored on fully stocked days, leaving those days out of the history helped every "
                 f"method: TSB went from {one(mt.loc[(raw, 'TSB'), 'wape'])} to {one(mt.loc[(clean, 'TSB'), 'wape'])} error (WAPE) and from {signed(mt.loc[(raw, 'TSB'), 'bias'])} to "
                 f"{signed(mt.loc[(clean, 'TSB'), 'bias'])} bias. TSB, Croston ({one(mt.loc[(clean, 'Croston'), 'wape'])}) and Syntetos-Boylan ({one(mt.loc[(clean, sba), 'wape'])}) are nearly tied. "
                 f"Syntetos-Boylan forecasts lowest ({signed(mt.loc[(clean, sba), 'bias'])} bias).",
         "use": "Cleaning the history mattered more than the choice of method. In Phase 10, test whether leaving long zero runs out of the training history reduces the low bias for slow sellers."},
    ]


def imputation_table(r: dict) -> str:
    t = r["lost_sales_check"]
    return md_table(pd.DataFrame({"Method": t["method"], "Bias": [f"{round(v, 3) + 0:+.1%}" for v in t["bias"]], "Error (WAPE)": t["wape"].map("{:.1%}".format)}))


def report(r: dict) -> None:
    parts = []
    for i, f in enumerate(findings(r), 1):
        image = "" if f.get("repeat") else f"\n![{f['title']}](figures/{f['chart']})\n"
        parts.append(f"## {i}. {f['title']}\n\n{f['text']}\n\n**What to do with it:** {f['use']}\n{image}")
    body = "\n".join(parts)
    write(f"""# Promotions and stockouts in fresh food

Created by `src/demand_forecast/fresh.py` from FreshRetailNet-50K: 50,000 product-store lines over 90 days (28 March to 25 June 2024) in 18 Chinese cities. Tables are in `outputs/metrics/fresh_*.csv`.

This data is separate from the Walmart (M5) data and is never merged with it. These are patterns, not proof of cause: stores choose what to discount and when. Sales are in scaled units, so percentages mean more than totals.

{body}
## How lost sales were estimated

For each product, store and day, the model estimates normal sales from the product-store level, how busy the store was that day and the discount. It then counts the share of a normal day's sales that falls in the out-of-stock hours.

- **Low:** assumes stockout days were like fully stocked days.
- **Middle:** learns from the in-stock hours of every day. Busy days sell out more, so this is higher.
- **High:** also moves towards how busy that day was before the shelf emptied.

To check the method, I hid hours on 10% of fully stocked days, copying real stockout patterns, and compared each estimate with the true sales:

{imputation_table(r)}

The low estimate has almost no bias on these hidden days. They are quieter than real stockout days, so the truth for real stockouts is probably above the low figure. That cannot be proved here. Any single day's estimate is rough (about half the true amount off, on average), so use totals and not single days.

**Limits:** the estimate covers 6:00 to 22:00 only. Some lost sales probably moved to another product or day, so the retailer lost less than this. The 90 days say nothing about yearly seasons. The publisher chose which 50,000 lines to include, so the shares may not describe all its products.
""", "promotions_and_stockouts.md")


def main() -> None:
    parser = argparse.ArgumentParser(description="Promotion and stockout study on FreshRetailNet-50K")
    parser.add_argument("--from-saved", action="store_true", help="redo charts and report from outputs/metrics/fresh_*.csv")
    if parser.parse_args().from_saved:
        r = load_saved()
    else:
        r = analyse()
        save(r)
    charts(r)
    report(r)
    print("Finished. See reports/promotions_and_stockouts.md")


if __name__ == "__main__":
    main()
