"""Phase 10: other models give sensible forecasts in units and never see past the origin."""
import numpy as np
import pandas as pd
import pytest

from demand_forecast import backtest, models, train
from demand_forecast import features as ft
from demand_forecast.config import RAW
from test_leakage import make_weekly

needs_raw = pytest.mark.skipif(not (RAW / "m5" / "calendar.csv").exists(), reason="run download.py first")


@needs_raw
def test_ridge_and_forest_ignore_the_future_and_forecast_in_units():
    weekly, origin = make_weekly(), 100
    changed = weekly.assign(units_sold=weekly["units_sold"].mask(weekly["week"] > origin, 400.0))
    s = train.settings()[train.CHOSEN]
    for make in (lambda st: models.ridge_forecaster(st, s), lambda st: models.forest_forecaster(st, s, np.ones(len(st.panel.sales), bool))):
        out = []
        for w in (weekly, changed):
            sales, info = backtest.sales_matrix(w, 130)
            out.append(make(train.FeatureStore(ft.build_panel(w, 130)))(sales.loc[:, :origin], info["dept_id"], 2))
        np.testing.assert_allclose(out[0], out[1])
        level = np.nanmean(sales.loc[:, origin - 12:origin])
        assert 0.6 * level < np.nanmean(out[0]) < 1.4 * level


def test_smoothing_follows_the_level_and_handles_odd_lines():
    rng = np.random.default_rng(1)
    y = np.r_[np.full(20, np.nan), rng.poisson(50, 80)].astype(float)
    assert models.smooth_one(y, 4) == pytest.approx([50] * 4, rel=0.15)
    assert models.smooth_one(np.full(30, 7.0), 4).tolist() == [7] * 4
    assert np.isnan(models.smooth_one(np.full(5, np.nan), 4)).all()


def test_seasonal_arima_stays_near_the_level():
    rng = np.random.default_rng(1)
    assert models.seasonal_arima(1000 + 20 * rng.standard_normal(120), 4) == pytest.approx([1000] * 4, rel=0.06)


def test_slow_seller_methods_skip_weeks_before_launch():
    history = pd.DataFrame([[np.nan, np.nan, 0, 4, 0, 4, 0, 4], [np.nan] * 8], columns=range(1, 9), dtype=float)
    p = models.slow_seller_forecaster("TSB")(history, None, 4)
    assert 1.5 < p[0, 0] < 2.5 and p.shape == (2, 4) and np.isnan(p[1]).all()
