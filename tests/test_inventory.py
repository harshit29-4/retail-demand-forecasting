import numpy as np
import pytest

from demand_forecast.inventory import forecast_targets, simulate


@pytest.mark.parametrize("lead", [1, 2, 3])
def test_order_timing_with_constant_demand(lead):
    """Stock for exactly lead + 1 weeks is just enough. One unit less runs short."""
    demand = np.full((1, 20), 10.0)
    enough = 10 * (lead + 1)
    exact = simulate(demand, np.full((1, 20), enough), [enough], lead)
    assert exact.lost.sum() == 0
    assert (exact.on_hand[:, lead:] == 0).all()
    short = simulate(demand, np.full((1, 20), enough - 1), [enough - 1], lead)
    assert short.lost.sum() > 0


def test_units_balance():
    rng = np.random.default_rng(0)
    demand = rng.poisson(6, (5, 30)).astype(float)
    r = simulate(demand, np.full((5, 30), 20.0), np.full(5, 20.0), 2, case_pack=6)
    assert (r.lost >= 0).all() and (r.on_hand >= 0).all()
    assert ((r.lost == 0) | (r.on_hand == 0)).all()


def test_orders_use_whole_cases():
    demand = np.array([[7.0, 0, 0, 0]])
    r = simulate(demand, np.full((1, 4), 10.0), [10], 1, case_pack=6)
    # 3 left, 7 needed, so 2 cases (12 units) arrive in the third week
    np.testing.assert_array_equal(r.on_hand, [[3, 3, 15, 15]])


def test_targets_do_not_use_later_weeks():
    rng = np.random.default_rng(2)
    sales = rng.poisson(8, (4, 120)).astype(float)
    later = sales.copy()
    later[:, 101:] = 999
    a = forecast_targets(sales, 100, 110, 2, 0.95)
    b = forecast_targets(later, 100, 110, 2, 0.95)
    np.testing.assert_array_equal(a[:, 0], b[:, 0])
    assert (a[:, 1] != b[:, 1]).all()


def test_steady_demand_needs_no_safety_stock():
    sales = np.full((2, 120), 5.0)
    np.testing.assert_allclose(forecast_targets(sales, 100, 105, 2, 0.95), 15)
