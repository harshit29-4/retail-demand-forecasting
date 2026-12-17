import altair as alt
import pandas as pd
import streamlit as st

import ui
from logic import LAST, MODEL, errors, flagged_stores, joined, load, name, pick, stock, week_dates, years
from ui import dollars, pct, short, signed

f = st.session_state["filters"]
sales, attention = pick(load("weekly"), f), pick(load("attention"), f).sort_values("place")
units, value = years(sales, "units").iloc[0], years(sales, "value").iloc[0]
top = st.container()
ui.speed_note(f)

empty = years(sales, "lines_without_sales").iloc[0] / years(sales, "lines_on_sale").iloc[0]
e, s = errors(pick(load("forecast"), f), "department"), stock(pick(load("stock"), f), MODEL, 0.95, 0.30)
ui.tiles([
    {"label": "Sales value", "value": dollars(value["now"]), "delta": signed(value["growth"]), "note": "on last year"},
    {"label": "Units sold", "value": short(units["now"]), "delta": signed(units["growth"]), "note": "on last year"},
    {"label": "No-sale weeks", "value": pct(empty["now"]), "note": f"{pct(empty['before'])} last year", "help": ui.TERMS["empty"]},
    {"label": "Forecast error", "value": pct(e["ours"]), "note": f"4-week average {pct(e['average'])}", "help": "For one department in one store in one week. " + ui.TERMS["error"]},
    {"label": "Demand met", "value": pct(s["met"]), "note": "simulated, at a 95% service target", "help": ui.TERMS["met"]},
])

show = ui.measure()
column, fmt, m = ("units", short, units) if show == "Units" else ("value", dollars, value)
by_store = years(sales, column, "store_id").sort_values("change", ascending=False)
title = f"{name(f)}: {show.lower()} {'up' if m['growth'] >= 0 else 'down'} {pct(abs(m['growth']))} in a year"
if len(by_store) > 2 and m["change"] > 0 and (share := by_store["change"].iloc[0] / m["change"]) > 0.3:
    title += f", and {by_store.index[0]} alone brought {'all' if share >= 0.995 else pct(share, 0)} of the gain"
past, every = attention[attention["flags"] > 0], flagged_stores(attention)
if every:
    look = f"**Look at {joined(every)} first.** Every department there is past at least one of our limits."
elif past.empty:
    look = "No department in this view is past one of our limits."
elif len(attention) == 1:
    look = f"This department is past {past['flags'].iloc[0]} of our 4 limits."
else:
    look = f"{len(past)} of the {len(attention)} departments in this view {'is' if len(past) == 1 else 'are'} past one of our limits. Start with **{past['store_id'].iloc[0]} {past['dept_id'].iloc[0]}**."
with top:
    ui.header(title, look + " A year here is the last 52 full weeks, 23 May 2015 to 20 May 2016.")

left, right = st.columns([3, 2])
c = ui.colors()
with left:
    box = ui.card(f"{show} each week", "The last 52 weeks against the same weeks a year earlier.")
    w = sales.groupby("week")[column].sum()
    t = pd.DataFrame({"date": week_dates().loc[LAST - 51:LAST].to_numpy(), "This year": w.loc[LAST - 51:LAST].to_numpy(), "Last year": w.loc[LAST - 103:LAST - 52].to_numpy()})
    ui.draw(box, ui.lines(t, {"This year": c["ours"], "Last year": c["last"]}, show, 320), f"{show} each week, this year against last year")
    ui.numbers(box, t.rename(columns={"date": "Week of"}), {"Week of": "{:%d %b %Y}", "This year": "{:,.0f}", "Last year": "{:,.0f}"})
with right:
    box = ui.card("Who brought the change", f"Change in {show.lower()} on last year, by {'department' if f['store'] else 'store'}.")
    t = (years(sales, column, "dept_id").sort_values("change", ascending=False) if f["store"] else by_store).rename_axis("store").reset_index()
    ui.draw(box, ui.bars(t, "store", "change", fmt, [alt.Tooltip("store:N", title="Place"), alt.Tooltip("now:Q", title="This year", format=",.0f"), alt.Tooltip("change:Q", title="Change", format="+,.0f"), alt.Tooltip("growth:Q", title="Growth", format="+.1%")]),
            f"Change in {show.lower()}")
    ui.numbers(box, t.set_axis(["Department" if f["store"] else "Store", "This year", "Last year", "Change", "Growth"], axis=1), {"This year": "{:,.0f}", "Last year": "{:,.0f}", "Change": "{:+,.0f}", "Growth": "{:+.1%}"})

box = ui.card("Which store and department need attention?", "Coloured cells with ▲ are past a limit. Departments past the most limits come first.")
checks = {"Units on last year": ("units_growth", "sales_falling", signed), "Forecast error": ("forecast_error", "error_high", pct), "Forecast bias": ("bias", "bias_high", signed), "Demand met (simulated)": ("demand_met", "often_short", pct)}
table = pd.DataFrame({"Store": attention["store_id"], "Department": attention["dept_id"], "Limits passed": attention["flags"]}
                     | {k: [("▲ " if over else "") + write(v) for v, over in zip(attention[col], attention[limit])] for k, (col, limit, write) in checks.items()} | {"Sales a year": attention["value"].map(dollars)})
box.dataframe(table.style.map(lambda v: f"background-color:{c['flag']};color:{c['flag_text']};font-weight:600" if str(v).startswith("▲") else "", subset=list(checks)), hide_index=True, width="stretch", height=min(len(table), 10) * 35 + 38)
box.caption(f"Limits: units down more than 5%, forecast error above 10%, bias beyond 5% either way, and demand met more than half a point under the {pct(load('attention')['demand_met_all_food'].iloc[0])} of all food. "
            "Error and bias come from the 12 final test weeks. This table does not change with sales speed.")
with st.container(horizontal=True):
    st.page_link("views/sales.py", label="See why sales changed", icon=":material/arrow_forward:")
    st.page_link("views/stock.py", label="See how much to order", icon=":material/arrow_forward:")
