"""Matching totals: nudge the product forecasts so that they agree with separate forecasts of each department and store.

Merged on 17 December 2026 from the branch addon-empty-shelves-and-matching-totals, weighted least squares version only.
The frozen model is not changed. This step runs after it.
NOT IN USE: dropped on 17 December 2026, after the final test showed no gain. Kept so that the test can be repeated.

python -m demand_forecast.matching    repeat the validation test and save the results
"""
import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from . import backtest, train
from .config import METRICS, PROCESSED, last_validation_week, load_config
from .models import TOTALS, seasonal_arima

JOBS = 3
DEPT = ["origin", "horizon", "store_id", "dept_id"]
SHOP = DEPT[:3]
LEVELS = {"One product in one store": ["item_id", "store_id"], "One product, all stores": ["item_id"],
          "One department in one store": ["store_id", "dept_id"], "One store": ["store_id"], "All food sales": []}


def total_forecasts(sales: pd.DataFrame, info: pd.DataFrame, origins: list[int], by: str = "both") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Seasonal ARIMA for each department in each store, and for each store. Each forecast sees weeks up to its origin only."""
    shops = sales.index.get_level_values("store_id")
    dept = sales.groupby([shops, info["dept_id"].to_numpy()]).sum()
    shop = sales.groupby(shops).sum()
    out = []
    for totals, names in ((dept, DEPT[2:]), (shop, SHOP[2:])):
        if by == "store" and len(names) == 2:
            out.append(pd.DataFrame())
            continue
        jobs = [(k, o) for k in totals.index for o in origins]
        done = Parallel(JOBS)(delayed(seasonal_arima)(totals.loc[k, :o].to_numpy(), 4) for k, o in jobs)
        out.append(pd.DataFrame([{**dict(zip(names, k if isinstance(k, tuple) else (k,))), "origin": o, "horizon": h + 1, "week": o + h + 1, "forecast": f[h]}
                                 for (k, o), f in zip(jobs, done) for h in range(4)]))
    return tuple(out)


def least_squares(b: np.ndarray, var_b: np.ndarray, groups: np.ndarray, u: np.ndarray, var_u: np.ndarray) -> np.ndarray:
    """Smallest weighted change to products `b` and totals `u` after which they agree. `groups` has one row per total.

    `var_b` and `var_u` say how far each forecast usually is from the truth, squared. Less certain forecasts move more.
    """
    wa = groups * var_b                                              # totals x products
    move = wa.T @ np.linalg.solve(wa @ groups.T + np.diag(var_u), u - groups @ b)
    return np.maximum(b + move, 0)


def match(now: pd.DataFrame, dept: pd.DataFrame, shop: pd.DataFrame, past: pd.DataFrame) -> np.ndarray:
    """Matched forecasts for the rows of `now` (one origin).

    `past` holds earlier windows with `forecast` and `actual`. `dept` and `shop` hold total forecasts for this and earlier origins.
    """
    origin = now["origin"].iloc[0]
    if now["origin"].nunique() != 1 or past["week"].max() > origin:
        raise ValueError("Match one window at a time, and learn only from weeks that are over by its origin")
    now = now.reset_index(drop=True)
    out = np.full(len(now), np.nan)
    miss = {}
    for name, t, key in (("dept", dept, DEPT), ("shop", shop, SHOP)):
        seen = past.groupby(key, as_index=False)["actual"].sum().merge(t[[*key, "forecast"]], on=key, validate="1:1")
        miss[name] = (((seen["forecast"] - seen["actual"]) / seen["forecast"]) ** 2).groupby(seen["horizon"]).mean()
    for (h, store), x in now.groupby(["horizon", "store_id"]):
        # Variance: a product's grows in step with its forecast, a total's with the square of its size
        p = past[past["horizon"] == h]
        noise = ((p["forecast"] - p["actual"]) ** 2).sum() / p["forecast"].sum()
        a = dept[(dept["origin"] == origin) & (dept["horizon"] == h) & (dept["store_id"] == store)]
        b = shop[(shop["origin"] == origin) & (shop["horizon"] == h) & (shop["store_id"] == store)]
        groups = np.vstack([*(x["dept_id"].eq(d).to_numpy(float) for d in a["dept_id"]), np.ones(len(x))])
        u = np.concatenate([a["forecast"], b["forecast"]])
        var_u = np.concatenate([miss["dept"][h] * a["forecast"] ** 2, miss["shop"][h] * b["forecast"] ** 2])
        f = x["forecast"].to_numpy()
        out[x.index] = least_squares(f, noise * np.maximum(f, 0.01), groups, u, var_u)
    return out


def level_scores(f: pd.DataFrame, columns: list[str], by: list[str] = ()) -> pd.DataFrame:
    """Error and bias at each planning level, one week at a time. `by` adds a split, such as origin."""
    rows = []
    for level, keys in LEVELS.items():
        g = f.groupby(list(dict.fromkeys([*by, "origin", "horizon", *keys])), observed=True)[[*columns, "actual"]].sum().reset_index()
        for names, d in (g.groupby(list(by), observed=True) if by else [((), g)]):
            for c in columns:
                e, units = d[c] - d["actual"], d["actual"].sum()
                rows.append({**dict(zip(by, names)), "level": level, "version": c, "wape": e.abs().sum() / units, "bias": e.sum() / units})
    return pd.DataFrame(rows)


def main() -> None:
    cfg = load_config()
    last, origins = last_validation_week(cfg), cfg["splits"]["validation_origins"]
    weekly = pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", last)])
    sales, info = backtest.sales_matrix(weekly, last)
    f = pd.read_parquet(train.FORECASTS / "final_validation.parquet")[["origin", "horizon", "week", "item_id", "store_id", "dept_id", "forecast", "actual"]]
    dept = pd.read_parquet(TOTALS)
    _, shop = total_forecasts(sales, info, origins, by="store")
    shop.to_parquet(train.FORECASTS / "store_totals.parquet", index=False)
    parts = []
    for o in origins[1:]:                                             # the first window has nothing earlier to learn from
        now = f[f["origin"] == o].reset_index(drop=True)
        parts.append(now.assign(matched=match(now, dept, shop, f[f["origin"] < o])))
    r = pd.concat(parts, ignore_index=True)
    r.to_parquet(train.FORECASTS / "matched_validation.parquet", index=False)
    both = ["forecast", "matched"]
    t = pd.concat([level_scores(r, both).assign(origin="all"), level_scores(r, both, ["origin"])])
    t.to_csv(METRICS / "matching_validation.csv", index=False)
    print(t[t["origin"].eq("all")].pivot(index="level", columns="version", values="wape").round(4))


if __name__ == "__main__":
    main()
