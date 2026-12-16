"""The SQL error analysis gives hand-checked answers and keeps every forecast exactly once."""
import pandas as pd
import pytest

from demand_forecast import segments


@pytest.fixture(scope="module")
def result():
    weeks = range(190, 246)
    series = {("A", "CA_1"): lambda w: 20, ("B", "CA_1"): lambda w: 2 if w % 2 else 0}
    weekly = pd.DataFrame([{"item_id": i, "store_id": s, "dept_id": "FOODS_1", "state_id": "CA", "week": w, "units_sold": float(f(w)),
                            "sell_price": 3.0, "snap_days": 0, "event_count": 0, "events": None} for (i, s), f in series.items() for w in weeks])
    weekly.loc[(weekly["item_id"] == "A") & (weekly["week"] == 243), "units_sold"] = 0
    forecasts = weekly[weekly["week"].between(242, 245)].rename(columns={"units_sold": "actual"})
    forecasts = forecasts.assign(origin=241, horizon=forecasts["week"] - 241, forecast=forecasts["item_id"].map({"A": 18.0, "B": 1.0}), simple=10.0, luck=0.5)
    cols = ["origin", "horizon", "week", "item_id", "store_id", "dept_id", "forecast", "simple", "actual", "luck"]
    return segments.analyse(forecasts[cols].reset_index(drop=True), weekly, 10)


def test_groups_and_scores(result):
    s = result["segments"].set_index(["grouping", "segment"])
    high = s.loc[("velocity", "High velocity")]
    assert high["units"] == 60 and high["wape"] == pytest.approx((2 * 3 + 18) / 60) and high["bias"] == pytest.approx((18 * 4 - 60) / 60)
    assert s.loc[("pattern", "Smooth"), "units"] == 60 and s.loc[("pattern", "Intermittent"), "units"] == 4
    assert s.loc[("price_band", "2. $2 to $4"), "forecasts"] == 8
    assert s.loc[("why", "1. Sold nothing (possible empty shelf)"), "forecasts"] == 1      # A in week 243. B often sells nothing


def test_every_grouping_covers_everything_once(result):
    s = result["segments"].groupby("grouping")[["forecasts", "share_of_error", "share_of_units"]].sum()
    assert (s["forecasts"] == 8).all() and s["share_of_error"].round(9).eq(1).all() and s["share_of_units"].round(9).eq(1).all()
    assert (result["pairs"].groupby("pair")["forecasts"].sum() == 8).all()
