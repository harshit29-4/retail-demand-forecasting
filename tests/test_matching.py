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
