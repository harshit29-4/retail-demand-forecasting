"""Phase 12: the simulation must not look ahead, must hit a known service level, and its SQL must add up."""
import numpy as np
import pandas as pd
import pytest

from demand_forecast import stock
from demand_forecast.config import load_config
from demand_forecast.stock_forecasts import WARMUP, refit_for


def made_up(lines=400, last=277, seed=0, share_low=1.0):
    """Steady random demand with a known mean. The "model" knows the mean, times `share_low`."""
    rng = np.random.default_rng(seed)
    mean = rng.uniform(2, 30, lines)
    sales = rng.poisson(mean[:, None], (lines, last)).astype(float)
    known = np.repeat(np.repeat((share_low * mean)[:, None, None], last - WARMUP, axis=1), 4, axis=2)
    keys = pd.DataFrame({"item_id": [f"P{i % 50}" for i in range(lines)], "store_id": [f"S{i // 50}" for i in range(lines)],
                         "dept_id": "D1", "state_id": "X", "velocity": np.where(mean >= 10, "high", "low")})
    return stock.Data(keys, sales, np.full((lines, last), 2.0), {stock.MODEL: known, stock.AVERAGE: stock.average(sales, last)}, 241, last, 265)


def test_refit_used_is_never_in_the_future():
    refits = [229, 241, 245]
    assert [refit_for(t, refits) for t in (229, 240, 241, 244, 245)] == [229, 229, 241, 241, 245]


@pytest.mark.parametrize("lead", [1, 2, 3])
def test_targets_do_not_look_ahead(lead):
    d = made_up()
    before = stock.error_targets(d, stock.AVERAGE, lead, [0.95])
    later = d.sales.copy()
    later[:, 250:] = 500                                             # weeks after 250
    changed = stock.Data(d.keys, later, d.price, d.forecasts | {stock.AVERAGE: stock.average(later, d.last)}, d.first, d.last, d.split)
    after = stock.error_targets(changed, stock.AVERAGE, lead, [0.95])
    known = 250 - d.first + 1                                        # order weeks 241 to 250
    np.testing.assert_array_equal(before[:, :known], after[:, :known])
    assert (before[:, known:] != after[:, known:]).any()


@pytest.mark.parametrize("share_low", [1.0, 0.8])
def test_safety_stock_hits_its_target_even_when_the_forecast_runs_low(share_low):
    d = made_up(lines=2000, share_low=share_low)
    target = stock.error_targets(d, stock.MODEL, 2, [0.9, 0.95])
    demand = np.lib.stride_tricks.sliding_window_view(d.sales[:, 241:], 3, axis=1).sum(2)
    enough = (target[:, :demand.shape[1]] >= demand[:, :, None]).mean((0, 1))
    np.testing.assert_allclose(enough, [0.9, 0.95], atol=0.03)   # a little high, because stock is in whole units


def test_empty_shelves_do_not_shrink_the_safety_stock():
    d = made_up(lines=2000)
    gappy = d.sales.copy()
    gappy[:600, 232:238] = 0                                         # 30% of lines look out of stock for 6 weeks
    e = d.__class__(d.keys, gappy, d.price, d.forecasts, d.first, d.last, d.split)
    for method in (stock.error_targets, stock.grouped_targets):
        clean, tested = (method(x, stock.MODEL, 2, [0.1])[600:, 5] for x in (d, e))
        assert abs(tested.mean() / clean.mean() - 1) < 0.1


def test_scenario_demand():
    demand = np.random.default_rng(3).poisson(10, (2000, 36)).astype(float)
    assert stock.shock(demand, 0.2, 1).sum() / demand.sum() == pytest.approx(1.2, abs=0.01)
    assert stock.shock(demand, -0.2, 1).sum() / demand.sum() == pytest.approx(0.8, abs=0.01)
    on = stock.promo_weeks(*demand.shape)
    assert on.mean() == pytest.approx(1 / 8, abs=0.02)
    lifted = stock.promote(demand, on, 0.6, 0, 1)
    assert lifted[on].sum() / demand[on].sum() == pytest.approx(1.6, abs=0.02)
    np.testing.assert_array_equal(lifted[~on], demand[~on])
    assert stock.promote(demand, on, 0.6, 0.5, 1).sum() < lifted.sum()


def test_hidden_demand_only_fills_short_gaps():
    sales = np.full((400, 277), 10.0)
    sales[:200, 250:253] = 0                                         # 3 empty weeks
    sales[200:, 245:265] = 0                                         # 20 weeks looks like a removed product
    filled = stock.hidden_demand(sales, 36, 0)
    original = sales[:, -36:]
    np.testing.assert_array_equal(filled[original > 0], 10)
    assert (filled[200:][original[200:] == 0] == 0).all()
    runs_filled = (filled[:200, 9:12] > 0).all(1)
    assert runs_filled.mean() == pytest.approx(0.74, abs=0.1)
    assert (filled[:200, 9:12].sum(1)[~runs_filled] == 0).all()      # a run is filled completely or not at all


def test_stock_for_offers_is_ordered_before_the_offer():
    d = made_up()
    on = np.zeros((len(d.sales), 36), bool)
    on[:, 10] = True
    extra = stock.promo_stock(d, stock.MODEL, on, 0.5, 3)
    assert set(np.flatnonzero(extra.any(0))) == {8, 9, 10}           # the 3 order weeks whose period holds the offer week


@pytest.fixture(scope="module")
def small():
    d, cfg = made_up(), load_config()
    s = stock.Simulation(d, cfg)
    for q in stock.LEVELS:
        for source in (stock.AVERAGE, stock.MODEL):
            s.run("Base", source, f"{q:.0%}", s.target(source, q, 2), q, detail=q == 0.95)
    for u in stock.SHELF:
        s.run("Base", stock.UNITS, f"{u} units", np.full((len(d.sales), 36), float(u)))
    lines, runs = pd.concat(s.lines, ignore_index=True), pd.DataFrame(s.runs)
    return d, lines, runs, stock.analyse({"lines": lines, "runs": runs, "keys": d.keys.reset_index(names="line"), "detail": pd.concat(s.detail)}, stock.rates(cfg))


def test_kpis_add_up(small):
    d, _, _, out = small
    c = out["curves"]
    wanted = {"validation": d.sales[:, 245:265].sum(), "test": d.sales[:, 265:277].sum()}
    for period, units in wanted.items():
        t = c[c["period"] == period]
        np.testing.assert_allclose(t[t["speed"] == "all"]["units_wanted"], units)
        parts = t[t["speed"] != "all"].groupby(["rule", "setting"])[["units_short", "stock_at_cost", "lines"]].sum()
        whole = t[t["speed"] == "all"].set_index(["rule", "setting"])[["units_short", "stock_at_cost", "lines"]]
        pd.testing.assert_frame_equal(parts.sort_index(), whole.sort_index(), check_dtype=False)
    s = out["stores"]
    top = s[(s["store_id"] == "All stores") & (s["dept_id"] == "All departments")]
    for key, t in top.groupby(["period", "rule", "speed"]):
        same = c[(c["period"] == key[0]) & (c["rule"] == key[1]) & (c["speed"] == key[2]) & (c["service_target"] == 0.95)]
        assert t["units_short"].iloc[0] == pytest.approx(same["units_short"].iloc[0])


def test_higher_targets_mean_more_stock_and_fewer_shortages(small):
    c = small[3]["curves"]
    for _, t in c[c["service_target"].notna()].groupby(["rule", "period", "speed"]):
        t = t.sort_values("service_target")
        assert t["stock_at_cost"].is_monotonic_increasing and t["units_short"].is_monotonic_decreasing


def test_steps_and_reading_between_settings(small):
    _, lines, runs, out = small
    steps, c = out["cost_of_service"], out["curves"]
    s = steps[(steps["rule"] == stock.MODEL) & (steps["period"] == "test") & (steps["speed"] == "all") & (steps["costs"] == "base") & (steps["to_target"] == 0.95)].iloc[0]
    at = c[(c["rule"] == stock.MODEL) & (c["period"] == "test") & (c["speed"] == "all")].set_index("service_target")
    assert s["extra_units_sold"] == pytest.approx((at.loc[0.9, "units_short"] - at.loc[0.95, "units_short"]) * 52 / 12)
    assert s["extra_holding"] == pytest.approx((at.loc[0.95, "stock_at_cost"] - at.loc[0.9, "stock_at_cost"]) * 0.25)
    assert s["extra_margin"] / s["extra_stock_at_cost"] == pytest.approx(s["break_even_holding_rate"])
    same = out["same_service"]
    row = same[(same["rule"] == stock.MODEL) & (same["period"] == "test") & (same["speed"] == "all")].iloc[0]
    curve = at.sort_values("demand_met")
    assert row["stock_at_cost"] == pytest.approx(np.interp(row["demand_met"], curve["demand_met"], curve["stock_at_cost"]))


def test_a_better_forecast_needs_less_stock_and_the_range_holds_it(small):
    d, lines, runs, _ = small
    t = stock.saving_range(lines, runs, d.keys, samples=100)
    assert (t["stock_saving"] > 0).all()
    assert ((t["low"] <= t["stock_saving"]) & (t["stock_saving"] <= t["high"])).all()
