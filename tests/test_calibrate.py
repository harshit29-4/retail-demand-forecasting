"""Phase 10: the correction and the likely range recover known answers and never use the window they are scored on."""
import numpy as np
import pandas as pd
import pytest

from demand_forecast import calibrate as c
from demand_forecast.config import RAW


def make(n=3000, seed=1, low=0.8):
    """Forecasts that are 20% too low for "slow" lines and right for "steady" ones."""
    rng = np.random.default_rng(seed)
    parts = []
    for o in (241, 245, 249, 253):
        for h in (1, 2):
            mean = rng.uniform(0.3, 60, n)
            kind = np.where(np.arange(n) % 2, "slow", "steady")
            parts.append(pd.DataFrame({"origin": o, "horizon": h, "item_id": np.arange(n), "demand_type": kind, "variation": 0.5,
                                       "forecast": mean * np.where(kind == "slow", low, 1), "actual": rng.poisson(mean).astype(float)}))
    return pd.concat(parts, ignore_index=True)


def test_factors_recover_a_known_bias():
    f = c.fit_factors(make(), ["demand_type"]).set_index("demand_type")["factor"]
    assert f["slow"] == pytest.approx(1.25, abs=0.02) and f["steady"] == pytest.approx(1, abs=0.02)
    rows = pd.DataFrame({"demand_type": ["slow", "new"], "forecast": [4.0, 4.0]})
    assert c.apply_factors(rows, f.reset_index()).tolist() == pytest.approx([4 * f["slow"], 4])    # unseen groups are left alone


@pytest.mark.parametrize("how", ["others", "earlier"])
def test_the_scored_window_is_never_used(how):
    r = make()
    changed = r.assign(actual=r["actual"].mask(r["origin"] == 249, 999.0))
    pick = lambda t, cols: t.loc[t["origin"] == 249, cols].reset_index(drop=True)
    pd.testing.assert_frame_equal(pick(c.try_factors(r, how), ["model", "forecast"]), pick(c.try_factors(changed, how), ["model", "forecast"]))
    a, b = (c.try_ranges(x, how, ["demand_type"]) for x in (r, changed))
    pd.testing.assert_frame_equal(pick(a, ["low", "middle", "high"]), pick(b, ["low", "middle", "high"]))


def test_earlier_only_looks_back():
    assert list(c.splits([1, 2, 3], "earlier")) == [([1], 2), ([1, 2], 3)]


def test_range_holds_about_80_percent_and_is_in_order():
    t = c.try_ranges(make(), "others", ["demand_type"])
    assert (t["low"] <= t["middle"]).all() and (t["middle"] <= t["high"]).all() and (t["low"] >= 0).all()
    s = c.range_score(t, ["method"]).set_index("method")
    assert s["inside"].between(0.77, 0.90).all()                        # whole units push it a little above 80%
    assert np.allclose(s["inside"] + s["below"] + s["above"], 1)


def test_pinball_loss_by_hand():
    t = pd.DataFrame({"g": 1, "actual": [10.0], "low": [4.0], "middle": [8.0], "high": [12.0]})
    # 0.1 * 6, 0.5 * 2 and 0.1 * 2, averaged, over 10 units sold
    assert c.range_score(t, ["g"])["pinball"].iloc[0] == pytest.approx((0.6 + 1 + 0.2) / 3 / 10)


@pytest.mark.skipif(not (RAW / "m5" / "calendar.csv").exists(), reason="run download.py first")
def test_final_forecast_uses_the_frozen_settings_and_ignores_the_future(monkeypatch):
    from demand_forecast import final, train
    from test_leakage import make_weekly
    monkeypatch.setitem(train.PARAMS, "min_data_in_leaf", 10)
    frozen = final.load_frozen()
    own = dict(train.settings()[frozen["setting"]].params)
    frozen |= {"lightgbm": {**train.PARAMS, **own}, "seeds": [42, 1]}
    weekly = make_weekly()
    changed = weekly.assign(units_sold=weekly["units_sold"].mask(weekly["week"] > 100, 400.0))
    lines = len(weekly[weekly["week"] <= 100].drop_duplicates(["item_id", "store_id"]))
    daily = np.random.default_rng(1).poisson(1, (lines, 700)).astype(np.float32)
    a, b = (final.forecast(w, 100, frozen, daily=d) for w, d in ((weekly, daily), (changed, np.column_stack([daily, daily[:, :70] + 50]))))
    pd.testing.assert_frame_equal(a, b)
    assert sorted(a["week"].unique()) == [101, 102, 103, 104] and a[["forecast", "low", "middle", "high"]].notna().all().all()
    assert (a["low"] <= a["high"]).all() and (a["forecast"] >= 0).all()
    with pytest.raises(SystemExit):                                     # changed settings are refused
        final.seed_settings(frozen | {"rounds": 5})
