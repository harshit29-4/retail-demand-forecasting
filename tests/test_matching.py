"""Matching totals agrees with the textbook formula, learns only from the past, and the final test SQL gives known answers."""
import numpy as np
import pandas as pd
import pytest

from demand_forecast import backtest, final_test, matching


def made_up(seed=0):
    rng, rows = np.random.default_rng(seed), []
    for o in (241, 245, 249):
        for h in range(1, 5):
            for s in ("A", "B"):
                for d in ("x", "y"):
                    for i in range(5):
                        a = rng.poisson(20)
                        rows.append((o, h, o + h, f"{d}{i}", s, d, max(a + rng.normal(0, 5), 0.1), float(a)))
    f = pd.DataFrame(rows, columns=["origin", "horizon", "week", "item_id", "store_id", "dept_id", "forecast", "actual"])
    totals = []
    for key in (matching.DEPT, matching.SHOP):
        t = f.groupby(key, as_index=False)["actual"].sum().rename(columns={"actual": "forecast"})
        totals.append(t.assign(forecast=t["forecast"] * rng.normal(1, 0.05, len(t))))
    return f, *totals


def test_least_squares_matches_the_textbook_formula():
    rng = np.random.default_rng(1)
    groups = np.array([[1, 1, 0, 0], [0, 0, 1, 1], [1, 1, 1, 1.0]])
    b, u, vb, vu = rng.uniform(5, 9, 4), rng.uniform(10, 30, 3), rng.uniform(1, 3, 4), rng.uniform(1, 3, 3)
    s, w = np.vstack([groups, np.eye(4)]), np.diag(1 / np.concatenate([vu, vb]))
    textbook = np.linalg.solve(s.T @ w @ s, s.T @ w @ np.concatenate([u, b]))
    assert np.allclose(matching.least_squares(b, vb, groups, u, vu), textbook)


def test_matching_moves_towards_the_totals_and_never_sees_its_own_window():
    f, dept, shop = made_up()
    now, past = f[f["origin"] == 249], f[f["origin"] < 249]
    m = matching.match(now, dept, shop, past)
    changed = matching.match(now.assign(actual=999.0), dept, shop, past)
    assert np.array_equal(m, changed) and not np.isnan(m).any()
    gap = lambda p: np.abs(now.assign(p=p).groupby(matching.DEPT)["p"].sum() - dept[dept["origin"] == 249].set_index(matching.DEPT)["forecast"]).sum()
    assert gap(m) < gap(now["forecast"].to_numpy())
    with pytest.raises(ValueError):
        matching.match(now, dept, shop, f)


def test_final_test_sql_matches_the_python_scores():
    f, dept, shop = made_up()
    f = f.rename(columns={"forecast": "locked"}).assign(matched=lambda d: d["locked"] * 1.1, average=20.0, low=10.0, middle=20.0, high=30.0)
    f["velocity"] = np.where(f["item_id"].str.endswith(("0", "1")), "high", "low")
    weekly = f.groupby(["item_id", "store_id", "dept_id", "week"], as_index=False)["actual"].sum().rename(columns={"actual": "units_sold"})
    weekly = weekly.assign(state_id="CA", sell_price=3.0, snap_days=0, event_count=0, events=None)
    out = final_test.score(f, weekly)
    sql = out["levels"].set_index(["level", "speed", "version"])
    names = ["locked", "matched", "average"]
    for speed, d in [("all", f), *f.groupby("velocity")]:
        for r in matching.level_scores(d, names).itertuples():
            got = sql.loc[(r.level, speed, r.version)]
            assert got["wape"] == pytest.approx(r.wape) and got["bias"] == pytest.approx(r.bias)
            assert (got["units_short"] + got["units_over"]) / got["units_sold"] == pytest.approx(r.wape)
    for r in matching.level_scores(f, names, ["origin"]).itertuples():
        assert out["windows"].set_index(["level", "origin", "version"]).loc[(r.level, r.origin, r.version), "wape"] == pytest.approx(r.wape)
    everything = backtest.score(f.rename(columns={"locked": "forecast"}).assign(all=1), ["all"])["wape"].iloc[0]
    assert sql.loc[("One product in one store", "all", "locked"), "wape"] == pytest.approx(everything)
    assert out["range"].set_index("segment").loc["all", "inside"] == pytest.approx(f["actual"].between(10, 30).mean())
    assert len(out["scorecard"]) == 2 + 4


def test_follow_up_prices_and_empty_weeks_by_hand():
    from demand_forecast import final_followup
    f = pd.DataFrame({"item_id": ["a", "b"], "store_id": "S", "dept_id": "x", "velocity": ["high", "low"], "origin": 13, "horizon": 1, "week": 14,
                      "actual": [10.0, 0.0], "locked": [6.0, 5.0], "average": [10.0, 0.0], "low": 0.0, "high": 20.0})
    weekly = pd.DataFrame([{"item_id": i, "store_id": "S", "week": w, "units_sold": 5.0 if w < 14 else a, "sell_price": p}
                           for i, a, p in (("a", 10.0, 2.0), ("b", 0.0, 4.0)) for w in range(1, 15)])
    rates = pd.DataFrame([{"scenario": "base", "margin": 0.3, "lost_sale_multiple": 1.0, "holding_rate": 0.52}])
    out = final_followup.analyse(f, weekly, rates)
    c = out["cost"].set_index(["version", "speed"]).loc[("locked", "all")]
    assert c["sales_value"] == 20 and c["short_at_price"] == 8 and c["over_at_price"] == 20      # 4 short at $2, 5 over at $4
    assert c["margin_at_risk"] == pytest.approx(2.4) and c["holding_cost"] == pytest.approx(20 * 0.7 * 0.01)
    e = out["without_empty"].set_index("version").loc["locked"]
    assert e["look_empty"] == 1 and e["wape"] == pytest.approx(0.9) and e["wape_without"] == pytest.approx(0.4)
    assert out["largest_misses"]["item_id"].tolist() == ["b", "a"]
