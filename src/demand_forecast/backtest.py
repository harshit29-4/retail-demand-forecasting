"""Phase 8: one rolling backtest that every model uses."""
import numpy as np
import pandas as pd

KEYS = ["item_id", "store_id"]


def sales_matrix(weekly: pd.DataFrame, last_week: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return sales (one row per series, one column per week) and series details.

    Weeks after `last_week` are removed here, so later steps cannot see them.
    """
    seen = weekly[weekly["week"] <= last_week]
    sales = seen.pivot(index=KEYS, columns="week", values="units_sold").astype(float)
    sales = sales.reindex(columns=range(1, last_week + 1))
    info = seen.groupby(KEYS).agg(dept_id=("dept_id", "first"), launch_week=("launch_week", "first"))
    return sales, info.loc[sales.index]


def demand_type(sales: pd.DataFrame, origin: int) -> pd.Series:
    """Group series by the share of zero weeks in the year before the first origin."""
    year = sales.loc[:, origin - 51:origin]
    zero_share = year.eq(0).sum(axis=1) / year.notna().sum(axis=1)
    groups = pd.cut(zero_share, [-0.01, 0.1, 0.5, 1.0], right=False,
                    labels=["steady", "medium", "slow"]).astype(object)
    return groups.mask(zero_share.eq(1.0), "slow").fillna("new")


def velocity(sales: pd.DataFrame, units: float, weeks: list[int]) -> pd.Series:
    """ "high" or "low", from average weekly units in a fixed period before validation. Lines launched later are "low"."""
    average = sales.loc[:, weeks[0]:weeks[1]].mean(axis=1).fillna(0)
    return average.ge(units).map({True: "high", False: "low"}).rename("velocity")


def run_backtest(sales, info, models: dict, origins: list[int], horizon: int) -> pd.DataFrame:
    """Forecast every window with every model. Returns one row per forecast."""
    kind = demand_type(sales, min(origins))
    parts = []
    for origin in origins:
        history = sales.loc[:, :origin]
        actual = sales.loc[:, origin + 1:origin + horizon].to_numpy()
        if actual.shape[1] != horizon:
            raise ValueError(f"Origin {origin} needs weeks beyond the allowed data")
        for name, model in models.items():
            forecast = np.asarray(model(history, info["dept_id"], horizon), float)
            # A product launched after the origin has no history. Use its department median.
            fallback = history.iloc[:, -4:].mean(axis=1).groupby(info["dept_id"]).transform("median")
            forecast = np.where(np.isnan(forecast), fallback.to_numpy()[:, None], forecast)
            for h in range(horizon):
                parts.append(pd.DataFrame({
                    "model": name, "origin": origin, "horizon": h + 1, "week": origin + h + 1,
                    "item_id": sales.index.get_level_values(0), "store_id": sales.index.get_level_values(1),
                    "dept_id": info["dept_id"].to_numpy(), "demand_type": kind.to_numpy(),
                    "forecast": forecast[:, h], "actual": actual[:, h]}))
    # Blank actuals are weeks before launch, so there is nothing to score.
    return pd.concat(parts, ignore_index=True).dropna(subset=["actual"])


def score(results: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """MAE and RMSE in units. WAPE and bias as a share of units sold."""
    r = results.assign(error=results["forecast"] - results["actual"])
    r = r.assign(abs_error=r["error"].abs(), sq_error=r["error"] ** 2)
    g = r.groupby(by, observed=True)
    units = g["actual"].sum()
    return pd.DataFrame({
        "wape": g["abs_error"].sum() / units, "bias": g["error"].sum() / units,
        "mae": g["abs_error"].mean(), "rmse": g["sq_error"].mean() ** 0.5,
        "units": units, "forecasts": g.size()}).reset_index()
