import altair as alt
import pandas as pd
import streamlit as st

import ui
from logic import AVERAGE, MODEL, OURS, PERIODS, best_target, load, name, pick, saving, steps, stock, targets
from ui import dollars, pct

f = st.session_state["filters"]
t = pick(load("stock"), f)
top = st.container()
with st.container(border=True):
    st.markdown("**Try your own numbers**")
    a, b, c, d = st.columns(4)
    target = a.select_slider("Service target", [0.80, 0.85, 0.90, 0.95, 0.98, 0.99], value=0.90, format_func=lambda v: f"{v:.0%}", key="target", persist_state="session", help=ui.TERMS["target"])
    margin = b.slider("Profit margin", 10, 50, 30, 5, format="%d%%", key="margin", persist_state="session", help=ui.TERMS["margin"]) / 100
    holding = c.slider("Cost of holding stock, a year", 10, 50, 25, 5, format="%d%%", key="holding", persist_state="session", help=ui.TERMS["holding"]) / 100
    period = PERIODS[d.selectbox("Simulated weeks", list(PERIODS), key="weeks", persist_state="session")]

ours, simple, less = stock(t, MODEL, target, margin, period), stock(t, AVERAGE, target, margin, period), saving(t, target, margin, period)
if less is None:
    title = f"{name(f)}: no fair comparison at this target"
elif less > 0:
    title = f"{name(f)}: ordering from our forecast needs {pct(less, 0)} less stock for the same service"
else:
    title = f"{name(f)}: our forecast needs {pct(-less, 0)} more stock than the 4-week average here"
with top:
    ui.header(title, "**This page is a simulation.** The data has no stock or cost records. Both methods order once a week and wait 2 weeks for delivery. The headline compares them at the same share of demand met."
              + (" Small selections swing a lot, so treat this one as a hint." if any(f.values()) else ""))
ui.tiles([
    {"label": "Demand met", "value": pct(ours["met"]), "note": f"4-week average {pct(simple['met'])}", "help": ui.TERMS["met"]},
    {"label": "Stock held", "value": f"{ours['weeks_of_stock']:.1f} weeks", "note": f"4-week average {simple['weeks_of_stock']:.1f}", "help": ui.TERMS["weeks"]},
    {"label": "Money in stock", "value": dollars(ours["stock"]), "note": f"4-week average {dollars(simple['stock'])}"},
    {"label": "Profit lost", "value": dollars(ours["margin_lost"]), "note": "a year, to empty shelves"},
    {"label": "Cost of holding stock", "value": dollars(ours["stock"] * holding), "note": "a year"},
])

left, right = st.columns(2)
with left:
    box = ui.card("What better service costs in stock", "Each dot is a service target from 70% to 99%. Higher and further left is better. The large dots show your target.")
    points = pd.DataFrame([stock(t, rule, x, margin, period) for rule in (AVERAGE, MODEL) for x in targets(t) if x >= 0.7])
    ui.draw(box, ui.service_curve(points, target), "Demand met against money in stock")
    ui.numbers(box, points.replace({"rule": {MODEL: OURS}})[["rule", "target", "met", "stock", "weeks_of_stock"]].set_axis(["Ordering from", "Service target", "Demand met", "Money in stock", "Weeks of stock"], axis=1),
               {"Service target": "{:.0%}", "Demand met": "{:.1%}", "Money in stock": "${:,.0f}", "Weeks of stock": "{:.2f}"})
with right:
    s = steps(t, margin, holding, period)
    best = best_target(s)
    box = ui.card(f"At these costs, every step up to {best:.0%} pays" if best else "At these costs, going above 85% does not pay", "What each step up in the service target earns and costs in a year.")
    ui.draw(box, ui.step_bars(s), "Extra profit and extra cost of stock for each step up in the service target")
    box.caption("Spoilage is not included, which matters for fresh food. Over all food, a 90% target paid under every cost in our own tests.")
    ui.numbers(box, pd.DataFrame({"Step": [f"{x:.0%} to {y:.0%}" for x, y in zip(s["from"], s["to"])], "Extra profit": s["extra_margin"], "Extra cost of stock": s["extra_holding"], "Left over": s["left_over"]}),
               dict.fromkeys(["Extra profit", "Extra cost of stock", "Left over"], "${:,.0f}"))

left, right = st.columns([2, 3])
with left:
    box = ui.card("Demand not met, by store", f"Ordering from our forecast at a {target:.0%} target.")
    g = pd.DataFrame([{"store": k, **stock(x, MODEL, target, margin, period)} for k, x in t.groupby("store_id")])
    g = g.assign(missed=1 - g["met"]).sort_values("missed", ascending=False)
    ui.draw(box, ui.bars(g, "store", "missed", pct, [alt.Tooltip("store:N", title="Store"), alt.Tooltip("missed:Q", title="Not met", format=".1%"), alt.Tooltip("weeks_of_stock:Q", title="Weeks of stock", format=".1f"), alt.Tooltip("margin_lost:Q", title="Profit lost a year", format="$,.0f")]),
            "Share of demand not met by store")
    ui.numbers(box, g[["store", "met", "weeks_of_stock", "margin_lost"]].set_axis(["Store", "Demand met", "Weeks of stock", "Profit lost a year"], axis=1), {"Demand met": "{:.1%}", "Weeks of stock": "{:.2f}", "Profit lost a year": "${:,.0f}"})
with right:
    box = ui.card("Products to watch", "The 50 products that lose the most profit to empty shelves, at a 95% target over all 32 weeks. The settings above do not change this list.")
    risk = pick(load("risk"), f)
    if risk.empty:
        box.info("None of the 50 products is in this view.")
    else:
        risk = risk.assign(action=risk["suggested_action"].str.split(": ").str[-1].str.capitalize())[["item_id", "store_id", "demand_met", "short_weeks", "action"]]
        box.dataframe(risk, hide_index=True, width="stretch", height=min(len(risk), 9) * 35 + 38, column_config={
            "item_id": "Product", "store_id": "Store", "demand_met": st.column_config.NumberColumn("Demand met", format="percent"), "short_weeks": st.column_config.NumberColumn("Weeks short, of 32", format="%d"), "action": "Suggested action"})
        box.page_link("views/forecast.py", label="See these products week by week", icon=":material/arrow_forward:")

r = load("saving").query("speed == 'all'").set_index("period")
told = [f"{pct(r.loc[p, 'stock_saving'])} in weeks {w} (likely {pct(r.loc[p, 'low'])} to {pct(r.loc[p, 'high'])})" for p, w in (("validation", "246 to 265"), ("test", "266 to 277"))]
st.info(f"**How sure are we?** Over all food, with a 95% target for the 4-week average, the saving was {told[0]} and {told[1]}. We changed how safety stock is sized after seeing the first results, so no weeks here are a fully clean check.", icon=":material/info:")
