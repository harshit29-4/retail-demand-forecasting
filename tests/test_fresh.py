"""Promotion and stockout study: each method must recover an answer that we know."""
import numpy as np
import pandas as pd
import pytest

from demand_forecast import fresh


def make(stores=12, products=10, seed=1, shared_lift=1.0):
    """Daily sales with a true 50% lift at 20% to 30% off, and busier weekends on which discounts are more common."""
    rng = np.random.default_rng(seed)
    n = stores * products
    day = np.tile(np.arange(fresh.DAYS), n)
    series = np.repeat(np.arange(n), fresh.DAYS)
    store, product = series // products, series % products
    weekend = day % 7 >= 5
    off = rng.random(len(day)) < np.where(weekend, 0.6, 0.2)
    popular = rng.random((products, fresh.DAYS))[product, day] < 0.3      # a shared event for a product
    off = off | (popular & (rng.random(len(day)) < 0.7))
    demand = 20 * (1 + series % 4) * np.where(weekend, 1.4, 1) * np.where(off, 1.5, 1) * np.where(popular, shared_lift, 1)
    return pd.DataFrame({"store_id": store, "product_id": product, "category": 0, "series": series, "day": day,
                         "date": pd.Timestamp("2024-03-28") + pd.to_timedelta(day, unit="D"), "out_hours": 0,
                         "depth": np.where(off, 2, fresh.NO_DISCOUNT), "sale_amount": demand, "demand": demand})


def uplift(d, strict):
    keys = fresh._promo_keys(d, strict)
    f = fresh.fit(d["sale_amount"].to_numpy(), np.ones(len(d)), keys, tol=1e-9, rounds=500)[-1]
    return f[2] / f[fresh.NO_DISCOUNT] - 1


def test_uplift_removes_the_busy_weekend():
    d = make()
    simple = d.groupby("depth")["sale_amount"].mean()
    assert simple[2] / simple[fresh.NO_DISCOUNT] - 1 > 0.6
    assert uplift(d, strict=False) == pytest.approx(0.5, abs=0.005)


def test_strict_uplift_removes_events_shared_by_all_stores():
    d = make(shared_lift=2.0)
    assert uplift(d, strict=False) > 0.6
    assert uplift(d, strict=True) == pytest.approx(0.5, abs=0.005)


def test_discount_bands_and_bad_values():
    bands = fresh.depth(pd.Series([0.55, 0.65, 0.75, 0.85, 0.92, 0.97, 1.0, 0.0, 0.2, 1.05]))
    assert bands.tolist() == [0, 1, 2, 3, 4, 5, 6, -1, -1, -1]


def test_lost_sales_are_recovered_when_stockouts_are_random():
    d, rng = make(), np.random.default_rng(3)
    shares = np.tile(np.arange(1, 17) / 136, (len(d), 1))
    sales = d["demand"].to_numpy()[:, None] * shares
    first = np.where(rng.random(len(d)) < 0.5, rng.integers(0, 16, len(d)), 16)
    out = np.arange(16) >= first[:, None]
    seen = np.where(out, 0, sales)
    lost = fresh.lost_sales(seen, out, shares, fresh.demand_keys(d))
    truth = np.where(out, sales, 0).sum()
    for name in ("low", "middle", "high"):
        assert lost[name].sum() == pytest.approx(truth, rel=0.01), name
    assert all((v[first == 16] == 0).all() for v in lost.values())        # nothing is lost on fully stocked days


def test_zero_runs_measure_length_and_stock():
    units, hours = np.ones(fresh.DAYS), np.zeros(fresh.DAYS, int)
    units[20:23], hours[20:23] = 0, 16
    units[89] = 0
    runs = fresh.zero_runs(pd.DataFrame({"sale_amount": units, "out_hours": hours}))
    assert runs[["start", "days", "days_out_all_day"]].values.tolist() == [[20, 3, 3], [89, 1, 0]]
    assert runs["out_share"].tolist() == [1, 0]
    assert runs["came_back"].tolist() == [True, False]
    assert runs["usual_units"].iloc[0] == 1


def test_intermittent_methods():
    steady = np.tile([0.0, 0.0, 6.0], 20)[None, :]
    f = fresh.intermittent(steady)
    assert f["Croston"][0] == pytest.approx(2)
    assert f["SBA (Syntetos-Boylan)"][0] == pytest.approx(1.9)
    stopped = np.hstack([steady, np.zeros((1, 60))])
    g = fresh.intermittent(stopped)
    assert g["Croston"][0] > 1.5                                          # Croston barely notices that sales stopped
    assert g["TSB"][0] < 0.1
    missing = np.hstack([steady, np.full((1, 60), np.nan)])
    assert fresh.intermittent(missing)["TSB"][0] == pytest.approx(fresh.intermittent(steady)["TSB"][0])


def test_method_test_does_not_read_the_scored_days():
    rng = np.random.default_rng(5)
    units, hours = rng.poisson(1, (30, fresh.DAYS)).astype(float), np.zeros((30, fresh.DAYS), int)
    group = np.ones(30, bool)
    a = fresh.compare_methods(units, hours, group, origins=[61])
    changed = units.copy()
    changed[:, 62:69] += 10
    b = fresh.compare_methods(changed, hours, group, origins=[61])
    total = lambda t, u: (t.set_index(["history_used", "method"])["bias"] + 1) * u[:, 62:69].sum()    # forecast units
    pd.testing.assert_series_equal(total(a, units).sort_index(), total(b, changed).sort_index())
