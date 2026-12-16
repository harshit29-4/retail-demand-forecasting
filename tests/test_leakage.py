"""Phase 7 leakage tests: features at an origin must not change when anything after it changes."""
import numpy as np
import pandas as pd
import pytest

from demand_forecast import backtest, train
from demand_forecast import features as ft
from demand_forecast.config import PROCESSED, RAW

pytestmark = pytest.mark.skipif(not (RAW / "m5" / "calendar.csv").exists(), reason="run download.py first")


def make_weekly(items=12, weeks=130, seed=1):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(items):
        for s, state in (("CA_1", "CA"), ("TX_1", "TX"), ("WI_1", "WI")):
            launch = int(rng.integers(1, 70)) if i % 3 == 0 else 1
            units = rng.poisson(2 + i, weeks).astype(float)
            for start in rng.integers(0, weeks - 8, 3):
                units[start:start + int(rng.integers(2, 8))] = 0       # gaps, some of them crossing an origin
            price = 2 + np.cumsum(rng.random(weeks) < 0.05) * 0.2
            rows.append(pd.DataFrame({"item_id": f"P{i:02d}", "store_id": s, "dept_id": f"D{i % 2}", "state_id": state,
                                      "launch_week": launch, "week": range(1, weeks + 1), "units_sold": units, "sell_price": price}).iloc[launch - 1:])
    return pd.concat(rows, ignore_index=True)


def both(panel, origin, rule, horizon=4):
    return pd.concat([ft.origin_features(panel, origin, rule), ft.target_features(panel, origin, horizon)], axis=1)


@pytest.mark.parametrize("rule", ["long", "unlikely"])
@pytest.mark.parametrize("origin", [57, 90, 100, 111, 126])
def test_features_are_the_same_from_full_and_cut_data(rule, origin):
    weekly = make_weekly()
    full = ft.build_panel(weekly, 130)
    short = ft.build_panel(weekly[weekly["week"] <= origin], origin)
    on_sale = full.keys.merge(short.keys.assign(known=True), how="left")["known"].notna().to_numpy()
    a, b = both(full, origin, rule)[on_sale].reset_index(drop=True), both(short, origin, rule)
    pd.testing.assert_frame_equal(a.drop(columns=["item"]), b.drop(columns=["item"]))


@pytest.mark.parametrize("origin", [60, 100, 120])
def test_scrambling_the_future_moves_nothing(origin):
    weekly = make_weekly()
    changed = weekly.copy()
    late = changed["week"] > origin
    rng = np.random.default_rng(9)
    changed.loc[late, "units_sold"] = rng.integers(0, 500, late.sum()) * (rng.random(late.sum()) < 0.5)
    changed.loc[late, "sell_price"] *= 3
    a, b = (both(ft.build_panel(w, 130), origin, "unlikely") for w in (weekly, changed))
    pd.testing.assert_frame_equal(a, b)
    assert a.notna().any().all()                                        # no feature is empty


@pytest.mark.parametrize("scaled", [False, True])
def test_the_whole_model_ignores_the_future(scaled, monkeypatch):
    """Training rows, scaling and forecasts must not move when sales and prices after the origin are scrambled."""
    monkeypatch.setitem(train.PARAMS, "min_data_in_leaf", 10)
    weekly, origin = make_weekly(), 100
    late = weekly["week"] > origin
    changed = weekly.assign(units_sold=weekly["units_sold"].mask(late, 400.0), sell_price=weekly["sell_price"].mask(late, 99.0))
    setting = train.Setting("test", tuple(train.TRIAL + train.CALENDAR + train.PRICE + train.SHIFT + train.GAPS), scaled=scaled)
    out = []
    for w in (weekly, changed):
        sales, info = backtest.sales_matrix(w, 130)
        out.append(train.forecaster(train.FeatureStore(ft.build_panel(w, 130)), setting)(sales.loc[:, :origin], info["dept_id"], 2))
    np.testing.assert_array_equal(out[0], out[1])
    level = np.nanmean(sales.loc[:, origin - 12:origin])
    assert 0.7 * level < np.nanmean(out[0]) < 1.3 * level               # back in units, not in scaled units


def test_the_future_price_column_is_caught_as_a_leak():
    weekly = make_weekly()
    changed = weekly.assign(sell_price=np.where(weekly["week"] > 100, weekly["sell_price"] * 3, weekly["sell_price"]))
    a, b = (ft.target_features(ft.build_panel(w, 130), 100, 2, future_price=True) for w in (weekly, changed))
    assert not a["target_price"].equals(b["target_price"])


def test_gap_rules():
    y = np.array([[10, 10, 0, 0, 10, 0, 0, 0, 0, 10],                   # fast seller: 2 zero weeks are unlikely
                  [1, 0, 0, 1, 0, 0, 0, 0, 0, 1]], np.float32)          # slow seller: short zero runs are normal
    panel = ft.Panel(pd.DataFrame(), y, y, pd.DataFrame(), *ft.zero_run_state(y))
    assert ft.gap_weeks(panel, 10, "unlikely")[0].tolist() == [False, False, True, True, False, True, True, True, True, False]
    assert not ft.gap_weeks(panel, 10, "unlikely")[1].any()
    assert ft.gap_weeks(panel, 10, "long")[0].sum() == 4 and ft.gap_weeks(panel, 10, "long")[1].sum() == 5
    # One week into the second gap, nobody can know that it will last
    assert not ft.gap_weeks(ft.cut(panel, 6), 6, "unlikely")[0, -1]


def test_lags_and_calendar_line_up():
    panel = ft.build_panel(make_weekly(), 130)
    f, t = ft.origin_features(panel, 100), ft.target_features(panel, 100, 3)
    np.testing.assert_array_equal(f["lag_1"], panel.sales[:, 99])       # week 100
    np.testing.assert_array_equal(f["lag_4"], panel.sales[:, 96])
    np.testing.assert_array_equal(t["lag_52"], panel.sales[:, 103 - 52 - 1])
    c = ft.calendar()
    assert c["christmas_week"].sum() == 5
    assert (c["week_before_easter"].sum(), c["week_before_christmas"].sum()) == (6, 5)


@pytest.mark.skipif(not (PROCESSED / "weekly_sales.parquet").exists(), reason="run run_pipeline.py first")
def test_real_data_full_and_cut_features_match():
    weekly = pd.read_parquet(PROCESSED / "weekly_sales.parquet")
    weekly = weekly[(weekly["store_id"] == "CA_2") & (weekly["week"] <= 265)]
    full, short = ft.build_panel(weekly, 265), ft.build_panel(weekly, 241)
    on_sale = full.keys.merge(short.keys.assign(known=True), how="left")["known"].notna().to_numpy()
    a, b = both(full, 241, "unlikely")[on_sale].reset_index(drop=True), both(short, 241, "unlikely")
    pd.testing.assert_frame_equal(a.drop(columns=["item"]), b.drop(columns=["item"]))


def test_daily_and_nearby_features_ignore_the_future_and_line_up():
    panel = ft.build_panel(make_weekly(), 130)
    rng = np.random.default_rng(3)
    panel.daily = rng.poisson(2, (len(panel.sales), 7 * 130)).astype(np.float32)
    changed = ft.cut(panel, 130)
    changed.daily, changed.sales = panel.daily.copy(), panel.sales.copy()
    changed.daily[:, 700:], changed.sales[:, 100:] = 99, 99
    for make in (ft.daily_features, ft.nearby_features):
        pd.testing.assert_frame_equal(make(panel, 100), make(changed, 100))
    d = ft.daily_features(panel, 100)
    np.testing.assert_array_equal(d["day_1"], panel.daily[:, 699])
    np.testing.assert_array_equal(d["day_7"], panel.daily[:, 693])


@pytest.mark.skipif(not (PROCESSED / "weekly_sales.parquet").exists(), reason="run run_pipeline.py first")
def test_daily_sales_add_up_to_the_weekly_dataset():
    weekly = pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", 60), ("store_id", "==", "CA_2")])
    panel = ft.build_panel(weekly, 60)
    weeks = ft.load_daily(panel.keys, 60).reshape(len(panel.sales), 60, 7).sum(2)
    on_sale = ~np.isnan(panel.sales)
    np.testing.assert_array_equal(weeks[on_sale], panel.sales[on_sale])
