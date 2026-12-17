"""The Streamlit app: its data is safe to publish, its numbers equal the KPI tables, and every page opens without an error."""
import sys

import pandas as pd
import pytest

from demand_forecast.config import METRICS, ROOT

pytest.importorskip("streamlit")
sys.path.insert(0, str(ROOT / "app"))
import logic  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

NONE = {"state": None, "store": None, "dept": None, "speed": None}
VIEWS = ["overview", "sales", "forecast", "stock", "about"]


def test_no_sales_or_price_of_a_single_product():
    for path in logic.DATA.glob("*"):
        assert path.suffix == ".csv"
        t = pd.read_csv(path)
        if path.stem == "products":
            assert "item_id" not in t and "price" not in t
            assert t.groupby("place")["sold"].mean().between(99, 101).all()      # an index around 100, not units
        elif "item_id" in t:
            assert set(t) == {"place", "item_id", "store_id", "dept_id", "speed", "demand_met", "short_weeks", "suggested_action"}
    assert pd.read_csv(logic.DATA / "weekly.csv")["lines_on_sale"].min() >= 5


def test_growth_and_errors_equal_the_kpi_tables():
    g = pd.read_csv(METRICS / "kpi_growth.csv")
    a = pd.read_csv(METRICS / "kpi_attention.csv")
    for r in g.itertuples():
        f = NONE | {"state": r.state_id if isinstance(r.state_id, str) else None, "store": r.store_id if isinstance(r.store_id, str) else None, "dept": r.dept_id if isinstance(r.dept_id, str) else None}
        sales = logic.pick(logic.load("weekly"), f)
        assert logic.years(sales, "units")["now"].iloc[0] == r.units
        assert logic.years(sales, "value")["growth"].iloc[0] == pytest.approx(r.value_growth, abs=1e-4)
    for r in a.itertuples():
        e = logic.errors(logic.pick(logic.load("forecast"), NONE | {"store": r.store_id, "dept": r.dept_id}), "department")
        assert (e["ours"], e["average"], e["bias"]) == pytest.approx((r.forecast_error, r.average_error, r.bias), abs=1e-4)
    levels = pd.read_csv(METRICS / "final_test_levels.csv").query("speed == 'all'").set_index(["level", "version"])["wape"]
    for level, name in (("product", "One product in one store"), ("department", "One department in one store"), ("store", "One store")):
        e = logic.errors(logic.load("forecast"), level)
        assert (e["ours"], e["average"]) == pytest.approx((levels[(name, "locked")], levels[(name, "average")]), abs=1e-4)


def test_stock_equals_the_simulation():
    t = logic.load("stock")
    curve = pd.read_csv(METRICS / "stock_curves.csv").query("rule in ['Locked model', '4-week average'] and speed == 'all' and service_target > 0")
    for r in curve.itertuples():
        s = logic.stock(t, r.rule, r.service_target, 0.30, r.period)
        assert (s["met"], s["stock"], s["weeks_of_stock"]) == pytest.approx((r.demand_met, r.stock_at_cost, r.weeks_of_stock), rel=1e-4)
    for r in pd.read_csv(METRICS / "stock_saving_range.csv").itertuples():
        part = t if r.speed == "all" else t[t["speed"] == r.speed]
        assert logic.saving(part, 0.95, 0.30, r.period) == pytest.approx(r.stock_saving, abs=2e-3)
    for r in pd.read_csv(METRICS / "stock_cost_of_service.csv").query("rule == 'Locked model' and speed == 'all' and costs == 'base' and from_target >= 0.85").itertuples():
        s = logic.steps(t, 0.30, 0.25, r.period).set_index("to").loc[r.to_target]
        assert s["left_over"] == pytest.approx(r.net_gain, rel=1e-3, abs=5) and s["pays"] == r.pays


def open_page(view: str, **chosen):
    app = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=60)
    for k, v in chosen.items():
        app.session_state[k] = v
    app.run()
    return app.switch_page(f"views/{view}.py").run() if view != "overview" else app


@pytest.mark.parametrize("view", VIEWS)
@pytest.mark.parametrize("chosen", [{}, {"state": "WI"}, {"store": "CA_2", "dept": "FOODS_2"}, {"store": "CA_1", "speed": "low"}, {"state": "TX", "store": "TX_1", "dept": "FOODS_1", "speed": "high"}])
def test_every_page_opens(view, chosen):
    app = open_page(view, **chosen)
    assert not app.exception and app.title[0].value
    assert not any("nan" in str(m.value).lower() for m in app.metric)


def test_headlines_and_a_store_outside_the_state():
    assert "units up 8.1% in a year, and CA_2 alone brought 55%" in open_page("overview").title[0].value
    app = open_page("overview", store="CA_2")
    app.selectbox(key="state").set_value("TX").run()
    assert not app.exception and app.session_state["store"] == "All" and app.title[0].value.startswith("Texas")
