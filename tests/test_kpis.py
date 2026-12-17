"""Phase 13: the KPI queries give hand-checked answers, and the dashboard and reports agree with the saved tables."""
import json
import re

import duckdb
import pandas as pd
import pytest

from demand_forecast import dashboard, kpis, summary, web
from demand_forecast.config import METRICS, REPORTS, load_config
from demand_forecast.stock import AVERAGE, MODEL

cfg = load_config()
LAST = cfg["calendar"]["complete_weeks"]


@pytest.fixture(scope="module")
def out():
    """One store. STEADY sells 10 a week, then 12 at twice the price. NEW starts 10 weeks before the end at 5 a week. GAP sells 4 a week but nothing in the first 20 weeks of last year."""
    sold = {"STEADY": lambda w: 12 if w > LAST - 52 else 10, "NEW": lambda w: 5, "GAP": lambda w: 0 if LAST - 104 < w <= LAST - 84 else 4}
    first = {"STEADY": 1, "NEW": LAST - 9, "GAP": 1}
    price = lambda i, w: 2.0 if i == "STEADY" and w > LAST - 52 else 1.0
    weekly = pd.DataFrame([{"item_id": i, "store_id": "CA_1", "week": w, "units_sold": float(f(w)), "launch_week": first[i], "price_change": 1.0 if i == "STEADY" and w == LAST - 51 else 0.0}
                           for i, f in sold.items() for w in range(first[i], LAST + 1)])
    prices = weekly[["item_id", "store_id", "week"]].assign(sell_price=[price(i, w) for i, w in zip(weekly["item_id"], weekly["week"])])
    weeks = pd.DataFrame({"week": range(1, LAST + 1)})
    weeks["week_start"], weeks["events"] = pd.Timestamp("2011-01-29") + pd.to_timedelta((weeks["week"] - 1) * 7, unit="D"), None
    con = duckdb.connect()
    con.execute("ATTACH ':memory:' AS db")
    for name, t in {"weekly_sales": weekly, "fact_price_weekly": prices, "dim_week": weeks, "dim_store": pd.DataFrame({"store_id": ["CA_1"], "state_id": ["CA"]}),
                    "dim_product": pd.DataFrame({"item_id": list(sold), "dept_id": "FOODS_1"})}.items():
        con.register("t", t)
        con.execute(f"CREATE TABLE db.{name} AS SELECT * FROM t")
        con.unregister("t")
    scored = weekly[weekly["week"] >= LAST - 35].rename(columns={"units_sold": "actual"})[["item_id", "store_id", "week", "actual"]]
    scored = scored.assign(dept_id="FOODS_1", model=scored["actual"] + scored["item_id"].map({"STEADY": 3.0, "NEW": -1.0, "GAP": 0.0}), average=scored["actual"] * 0.5, low=0.0, high=14.0)
    runs = pd.DataFrame({"run": [0, 1], "rule": [MODEL, AVERAGE], "scenario": "Base", "service_target": 0.95})
    lines = pd.DataFrame([{"run": r, "line": n, "period": p, "weeks": w, "demand": 100, "lost": 10 if n == 0 and r == 0 else 0, "stock": 50, "short_weeks": 1, "stock_value": 70.0, "lost_value": 16.0 if n == 0 else 0.0}
                          for r in (0, 1) for n in range(3) for p, w in (("validation", 20), ("test", 12))])
    tables = {"scored": scored, "stock_runs": runs, "stock_lines": lines, "stock_keys": pd.DataFrame({"line": range(3), "item_id": list(sold), "store_id": "CA_1", "dept_id": "FOODS_1", "velocity": ["high", "low", "low"]}),
              "rates": pd.DataFrame({"costs": ["base"], "margin": [0.3]}), "risk": pd.DataFrame({"place": [1], "item_id": ["STEADY"], "store_id": ["CA_1"]}),
              "detail": pd.DataFrame({"line": [0], "week": [LAST], "on_hand": [7], "lost": [2]})}
    return kpis.analyse(con, tables, cfg)


def test_growth_and_its_sources(out):
    food = out["growth"].query("level == 'All food'").iloc[0]
    assert food["units"] == 52 * 12 + 10 * 5 + 52 * 4 and food["units_last_year"] == 52 * 10 + 32 * 4
    assert food["value"] == 52 * 24 + 50 + 208 and food["weeks_without_sales_last_year"] == pytest.approx(20 / 104)
    assert food["weeks_with_price_change"] == pytest.approx(1 / 114)
    s = out["growth_sources"].query("store_id == 'All stores' and dept_id == 'All departments' and speed == 'all'").set_index("source")["change"]
    assert s.to_dict() == {"1. New this year": 50, "3. Long gap in either year": 80, "4. Sold steadily in both years": 104}


def test_price_and_quantity_split(out):
    r = out["price_and_volume"].query("store_id == 'All stores'").iloc[0]
    assert r["from_prices"] == 52 * 12 * 1.0 and r["from_quantities"] == 104 + 50 + 80      # STEADY doubled in price. The rest is units at last year's price


def test_forecast_error_nets_only_inside_a_department(out):
    t = out["forecast_levels"].set_index("level")
    sold = 12 * (12 + 4) + 10 * 5
    assert t.loc["1. One product in one store", "model_error"] == pytest.approx((12 * 3 + 10 * 1) / sold)
    assert t.loc["2. One department in one store", "model_error"] == pytest.approx((2 * 3 + 10 * 2) / sold)      # STEADY +3 and NEW -1 cancel in part
    assert t.loc["2. One department in one store", "average_bias"] == pytest.approx(-0.5)


def test_attention_limits(out):
    a = out["attention"].iloc[0]
    assert a["demand_met"] == pytest.approx(1 - 20 / 600) and a["margin_lost_per_year"] == pytest.approx(32 / 32 * 52 * 0.3)
    assert not a["sales_falling"] and a["bias_high"] and a["error_high"] and not a["often_short"] and a["flags"] == 2


def test_risk_line_keeps_stock_next_to_sales(out):
    w = out["watch_lines"].set_index("week")
    assert len(w) == 52 and w.loc[LAST, "stock"] == 7 and w.loc[LAST, "short"] == 2 and w.loc[LAST, "sold"] == 12


saved = pytest.mark.skipif(not (METRICS / "kpi_checks.csv").exists(), reason="needs the saved KPI tables")


@saved
def test_saved_checks_passed():
    assert pd.read_csv(METRICS / "kpi_checks.csv")["passed"].all()


@pytest.mark.skipif(not (dashboard.FOLDER / "index.html").exists(), reason="the one-file dashboard holds sales of single products, so it is not published")
def test_dashboard_holds_the_saved_tables():
    page = (dashboard.FOLDER / "index.html").read_text(encoding="utf-8")
    data = json.loads(json.dumps(dashboard.collect(), allow_nan=False))
    assert json.dumps(data, separators=(",", ":")).replace("</", "<\\/") in page      # built from the tables as they are now
    food = pd.read_csv(METRICS / "kpi_growth.csv").query("level == 'All food'").iloc[0]
    assert sum(sum(cell[-52:]) for cell in data["sales"]["units"]) == food["units"]
    assert not re.search(r"""(src|href)=["']https?://""", page)      # works offline


@saved
def test_reports_match_the_saved_tables():
    t = summary.read()
    f = summary.facts(t)
    for name, text in (("executive_summary", summary.executive(t, f)), ("final_report", summary.full(t, f))):
        assert (REPORTS / f"{name}.md").read_text(encoding="utf-8") == text
        assert (REPORTS / f"{name}.html").read_text(encoding="utf-8") == web.page(text, REPORTS)


def test_web_page_keeps_charts_and_drops_local_links(tmp_path):
    (tmp_path / "a.png").write_bytes(b"x")
    html = web.page("# Title\n\n![Chart](a.png)\n\n[file](b.md) [site](https://example.com)\n\n| a |\n| --- |\n| 1 |\n", tmp_path)
    assert 'src="data:image/png;base64,eA=="' in html and "b.md" not in html and 'href="https://example.com"' in html and "<td>1</td>" in html
