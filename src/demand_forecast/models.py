"""Phase 10: the other model types, to check that LightGBM earns its place. Validation weeks only.

python -m demand_forecast.models            ridge, slow-seller methods, exponential smoothing, forest sample, store totals

Ridge and the slow-seller methods cover every line. The others cover some lines, so compare them on the same rows only.
"""
import time
import warnings

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import RandomForestRegressor
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

from . import backtest, train
from .config import PROCESSED, last_validation_week, load_config
from .features import build_panel
from .fresh import intermittent

OTHERS = train.FORECASTS / "other_models.parquet"
TOTALS = train.FORECASTS / "department_totals.parquet"
SAMPLE_LINES = 1000
JOBS = 8


# Ridge regression: a straight-line model, with large weights held back
def ridge_inputs(x: np.ndarray, names: list[str]) -> np.ndarray:
    """Store, department and month become yes/no columns. Blanks become a neutral value and extremes are capped."""
    col = {n: i for i, n in enumerate(names)}
    level = [n in train.LEVELS or n.startswith("shift_") or n == "season_last_year" for n in names]
    filled = np.where(np.isnan(x), np.where(level, 1, 0), x)          # 1 means "at its usual level"
    filled = np.where(level, np.clip(filled, 0, 10), filled)
    parts = [np.delete(filled, [col[c] for c in ("dept", "store", "state", "month", "week_of_year")], axis=1), np.isnan(x[:, [col["lag_52"]]])]
    for c, n in (("dept", 3), ("store", 10), ("month", 12)):
        parts.append(np.eye(n)[x[:, col[c]].astype(int) - (c == "month")])
    return np.column_stack(parts).astype(np.float64)


def ridge_forecaster(store, s, alpha=1e-3):
    """Learns sales relative to each line's usual level. Rows count in proportion to that level, so units matter."""
    names = train.input_names(s)

    def model(history, dept, horizon):
        origin, out = int(history.columns[-1]), []
        for h in range(1, horizon + 1):
            a = b = total = mean = square = target = 0
            for x, y, scale, _ in train.training_blocks(store, s, origin, h):
                z, t = ridge_inputs(x, names), y / scale
                a, b = a + (z * scale[:, None]).T @ z, b + z.T @ (scale * t)
                total, mean, target = total + scale.sum(), mean + scale @ z, target + scale @ t
            mean, target = mean / total, target / total
            cov, cross = a / total - np.outer(mean, mean), b / total - mean * target
            spread = np.sqrt(np.maximum(np.diag(cov), 1e-12))
            w = np.linalg.solve(cov / np.outer(spread, spread) + alpha * np.eye(len(cov)), cross / spread) / spread
            x, scale = train.design(store, s, origin, h)
            on_sale = ~np.isnan(history.iloc[:, -1].to_numpy())
            p = np.full(len(x), np.nan)
            p[on_sale] = np.maximum(target + (ridge_inputs(x[on_sale], names) - mean) @ w, 0) * scale[on_sale]
            out.append(p)
        return np.column_stack(out)
    return model


# Random forest, and LightGBM trained on the same sample so that the comparison is fair
def forest_forecaster(store, s, lines):
    def model(history, dept, horizon):
        origin, out = int(history.columns[-1]), []
        for h in range(1, horizon + 1):
            x, y, scale, _ = (np.concatenate(v) for v in zip(*train.training_blocks(store, s, origin, h, lines)))
            forest = RandomForestRegressor(100, min_samples_leaf=20, max_features=0.33, n_jobs=JOBS, random_state=42)
            forest.fit(x, y / scale, sample_weight=scale)
            x, scale = train.design(store, s, origin, h)
            p = np.full(len(x), np.nan)
            use = lines & ~np.isnan(history.iloc[:, -1].to_numpy())
            p[use] = forest.predict(x[use]) * scale[use]
            out.append(p)
        return np.column_stack(out)
    return model


def small_lightgbm_forecaster(store, s, lines):
    def model(history, dept, horizon):
        origin, out = int(history.columns[-1]), []
        for h in range(1, horizon + 1):
            booster = train.fit(store, s, origin, h, lines=lines)
            x, scale = train.design(store, s, origin, h)
            out.append(np.where(np.isnan(history.iloc[:, -1]), np.nan, booster.predict(x) * scale))
        return np.column_stack(out)
    return model


# Methods that look at one line at a time
def slow_seller_forecaster(name):
    def model(history, dept, horizon):
        p = intermittent(history.to_numpy(float))[name]
        p = np.where(np.isnan(history.iloc[:, -1]), np.nan, p)
        return np.repeat(p[:, None], horizon, axis=1)
    return model


def smooth_one(y: np.ndarray, horizon: int) -> np.ndarray:
    """Exponential smoothing on the last 2 years: level only, or level with a fading trend, whichever fits better (AICc)."""
    y = y[~np.isnan(y)][-104:]
    if len(y) < 10 or y.std() == 0:
        return np.full(horizon, y[-4:].mean() if len(y) else np.nan)
    best = None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for trend in (None, "add"):
            m = ExponentialSmoothing(y, trend=trend, damped_trend=trend is not None, initialization_method="estimated").fit()
            if best is None or m.aicc < best.aicc:
                best = m
    return np.maximum(best.forecast(horizon), 0)


def smoothing_forecaster(lines):
    def model(history, dept, horizon):
        out = np.full((len(history), horizon), np.nan)
        y = history.to_numpy(float)
        rows = np.flatnonzero(lines & ~np.isnan(y[:, -1]))
        out[rows] = Parallel(JOBS)(delayed(smooth_one)(y[i], horizon) for i in rows)
        return out
    return model


def seasonal_arima(y: np.ndarray, horizon: int) -> np.ndarray:
    """ARIMA (0,1,1) with one yearly term, on logs."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = SARIMAX(np.log(y), order=(0, 1, 1), seasonal_order=(1, 0, 0, 52)).fit(disp=False)
    return np.exp(m.forecast(horizon))


def department_totals(sales: pd.DataFrame, info: pd.DataFrame, origins: list[int], horizon: int) -> pd.DataFrame:
    """Seasonal ARIMA on the weekly total of each store and department."""
    totals = sales.groupby([sales.index.get_level_values("store_id"), info["dept_id"].to_numpy()]).sum()
    jobs = [(key, o) for key in totals.index for o in origins]
    done = Parallel(JOBS)(delayed(seasonal_arima)(totals.loc[key, :o].to_numpy(), horizon) for key, o in jobs)
    return pd.DataFrame([{"store_id": k[0], "dept_id": k[1], "origin": o, "horizon": h + 1, "week": o + h + 1,
                          "forecast": f[h], "actual": totals.loc[k, o + h + 1]} for (k, o), f in zip(jobs, done) for h in range(horizon)])


def main() -> None:
    cfg = load_config()
    last, origins = last_validation_week(cfg), cfg["splits"]["validation_origins"]
    weekly = pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", last)])
    sales, info = backtest.sales_matrix(weekly, last)
    store, s = train.FeatureStore(build_panel(weekly, last)), train.settings()[train.CHOSEN]
    kind = backtest.demand_type(sales, min(origins)).to_numpy()
    sample = np.zeros(len(sales), bool)
    sample[np.random.default_rng(cfg["project"]["random_seed"]).choice(len(sales), SAMPLE_LINES, replace=False)] = True
    everything = np.ones(len(sales), bool)
    plan = [(n, slow_seller_forecaster(n), everything) for n in ("Croston", "SBA (Syntetos-Boylan)", "TSB")]
    plan += [("Exponential smoothing", smoothing_forecaster(kind == "steady"), kind == "steady"),
             ("Random forest, sample", forest_forecaster(store, s, sample), sample),
             ("LightGBM trained on the same sample", small_lightgbm_forecaster(store, s, sample), sample),
             ("Ridge regression", ridge_forecaster(store, s), everything)]
    department_totals(sales, info, origins, 4).to_parquet(TOTALS, index=False)
    print("Store and department totals done", flush=True)
    parts = []
    for name, model, lines in plan:
        start = time.time()
        r = backtest.run_backtest(sales, info, {name: model}, origins, 4)
        r = r[r.set_index(["item_id", "store_id"]).index.isin(sales.index[lines])]
        parts.append(r)
        t = backtest.score(r, ["model"]).iloc[0]
        print(f"{name:40s} WAPE {t['wape']:.4f}  bias {t['bias']:+.4f}  {time.time() - start:.0f}s", flush=True)
        pd.concat(parts, ignore_index=True).to_parquet(OTHERS, index=False)


if __name__ == "__main__":
    main()
