"""Sales pattern analysis: training weeks only, and methods that recover a known answer."""
import duckdb
import numpy as np
import pandas as pd
import pytest

from demand_forecast import patterns
from demand_forecast.config import DATABASE


def toy(units):
    con = duckdb.connect()
    frame = pd.DataFrame({"item_id": "a", "store_id": "s", "week": range(1, len(units) + 1), "units_sold": units})
    con.register("frame", frame)
    con.execute("CREATE TEMP TABLE train AS SELECT * FROM frame")
    patterns.add_zero_runs(con)
    return con.sql("SELECT s, e, n, came_back, before8 FROM runs ORDER BY s").df()


def test_zero_runs_find_start_end_and_open_runs():
    runs = toy([4, 0, 0, 6, 0])
    assert runs[["s", "e", "n"]].values.tolist() == [[2, 3, 2], [5, 5, 1]]
    assert runs["came_back"].tolist() == [True, False]       # the last run is still open
    assert runs["before8"].tolist() == [4, 2.5]


def test_snap_effect_ignores_the_start_of_month_rise():
    days = pd.date_range("2012-01-01", "2013-12-31")
    snap_days = {"CA": range(1, 11), "TX": (1, 3, 5, 6, 7, 9, 11, 12, 13, 15), "WI": (2, 3, 5, 6, 8, 9, 11, 12, 14, 15)}
    true = {"CA": 0.05, "TX": 0.10, "WI": 0.20}
    rows = []
    for goods in ("food", "non-food"):
        for state, paid in snap_days.items():
            for store in (1, 2):
                snap = days.day.isin(paid).astype(int)
                lift = (1 + true[state]) ** snap if goods == "food" else 1
                units = 1000 * store * np.where(days.day <= 10, 1.3, 1.0) * lift    # 1.3 = rise shared by all states
                rows.append(pd.DataFrame({"goods": goods, "store_id": f"{state}_{store}", "state_id": state, "date": days,
                                          "week": (days - days[0]).days // 7 + 1, "units": units, "snap": snap}))
    s = patterns.snap_effect(pd.concat(rows)).set_index(["goods", "method", "state"])["effect"]
    for state, effect in true.items():
        assert s["food", "adjusted", state] == pytest.approx(effect, abs=0.002)
        assert s["non-food", "adjusted", state] == pytest.approx(0, abs=0.002)
        assert s["food", "raw", state] > effect + 0.02       # the simple comparison overstates


@pytest.mark.skipif(not DATABASE.exists(), reason="run run_pipeline.py first")
def test_no_week_after_training_is_visible():
    con = patterns.connect()
    last = patterns.last_training_week()
    assert last == 241
    for query in ("SELECT max(week) FROM train", "SELECT max(week) FROM train_days", "SELECT max(e) FROM runs"):
        assert con.sql(query).fetchall()[0][0] <= last
    con.close()
