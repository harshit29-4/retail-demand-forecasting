import numpy as np
import pandas as pd
import pytest

from demand_forecast import backtest
from demand_forecast.baselines import BASELINES, same_week_last_year


def make_weekly(series=6, weeks=80, seed=1):
    rng = np.random.default_rng(seed)
    return pd.DataFrame([
        {"item_id": f"P{i}", "store_id": "S1", "dept_id": f"D{i % 2}", "week": w,
         "launch_week": 1, "units_sold": rng.poisson(5 + i)}
        for i in range(series) for w in range(1, weeks + 1)])


def test_forecasts_ignore_everything_after_the_origin():
    weekly = make_weekly()
    changed = weekly.copy()
    changed.loc[changed["week"] > 60, "units_sold"] += 1000
    runs = []
    for data in (weekly, changed):
        sales, info = backtest.sales_matrix(data, 64)
        runs.append(backtest.run_backtest(sales, info, BASELINES, [60], 4))
    np.testing.assert_array_equal(runs[0]["forecast"], runs[1]["forecast"])
    assert (runs[0]["actual"] != runs[1]["actual"]).all()


def test_weeks_after_the_limit_are_removed():
    sales, info = backtest.sales_matrix(make_weekly(), 64)
    assert sales.columns.max() == 64
    with pytest.raises(ValueError):
        backtest.run_backtest(sales, info, BASELINES, [62], 4)


def test_same_week_last_year_uses_the_matching_week():
    history = pd.DataFrame([np.arange(1.0, 61.0)], columns=range(1, 61))
    forecast = same_week_last_year(history, pd.Series(["D"]), 4)
    # Target weeks 61 to 64 are 52 weeks after weeks 9 to 12
    np.testing.assert_array_equal(forecast, [[9, 10, 11, 12]])


def test_velocity_uses_only_its_own_weeks():
    sales = pd.DataFrame([[10.0] * 4 + [0] * 4, [9.0] * 4 + [99] * 4, [np.nan] * 5 + [50.0] * 3], columns=range(1, 9))
    assert backtest.velocity(sales, 10, [1, 4]).tolist() == ["high", "low", "low"]


def test_scores_match_hand_calculation():
    r = pd.DataFrame({"model": "m", "forecast": [8.0, 3.0], "actual": [10.0, 0.0]})
    s = backtest.score(r, ["model"]).iloc[0]
    assert s["wape"] == pytest.approx(0.5)
    assert s["bias"] == pytest.approx(0.1)
    assert s["mae"] == pytest.approx(2.5)
    assert s["rmse"] == pytest.approx((13 / 2) ** 0.5)


def test_new_product_gets_a_department_forecast():
    weekly = make_weekly()
    weekly = weekly[(weekly["item_id"] != "P0") | (weekly["week"] >= 62)]
    sales, info = backtest.sales_matrix(weekly, 64)
    r = backtest.run_backtest(sales, info, BASELINES, [60], 4)
    new = r[(r["item_id"] == "P0") & (r["model"] == "4-week average")]
    assert sorted(new["week"]) == [62, 63, 64]
    assert new["forecast"].notna().all() and (new["demand_type"] == "new").all()
