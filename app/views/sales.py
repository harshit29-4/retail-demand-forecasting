import altair as alt
import streamlit as st

import ui
from logic import LAST, STATES, load, name, pick, week_dates, years
from ui import dollars, pct, short, signed

f = st.session_state["filters"]
sales = pick(load("weekly"), f)
units, value = years(sales, "units").iloc[0], years(sales, "value").iloc[0]
src = pick(load("sources"), f).groupby("source")[["units", "units_last_year"]].sum().reset_index()
src = src.assign(change=src["units"] - src["units_last_year"], source=src["source"].str[3:])
steady = src.loc[src["source"].str.startswith("Sold"), "change"].sum()
if units["change"] <= 0:
    title = f"{name(f)}: units fell {pct(-units['growth'])} in a year"
elif steady >= units["change"] / 2:
    title = f"{name(f)}: steady sellers brought {'all' if steady >= units['change'] else 'most'} of the growth"
else:
    title = f"{name(f)}: most growth came from new products and products with long gaps"
ui.header(title, "What happened to sales in the last 52 weeks, where the change came from, and how days, holidays and prices move sales.")
ui.speed_note(f)
price = years(sales, "price_changes").iloc[0] / years(sales, "lines_on_sale").iloc[0]
ui.tiles([
    {"label": "Units on last year", "value": signed(units["growth"])}, {"label": "Sales value on last year", "value": signed(value["growth"])},
    {"label": "Average value of a unit", "value": signed(value["now"] / units["now"] / (value["before"] / units["before"]) - 1), "help": "Compared with last year. It moves when prices change and when people buy a different mix of products."},
    {"label": "Price change weeks", "value": pct(price["now"]), "help": "Share of product-weeks in which the price moved. Prices rarely change in this data."},
])
show = ui.measure()
column = "units" if show == "Units" else "value"

left, right = st.columns([3, 2])
with left:
    box = ui.card("Where the change in units came from", "Every product in every store sits in one group. A long gap is 13 or more weeks without a sale, in either year.")
    ui.draw(box, ui.bars(src, "source", "change", short, [alt.Tooltip("source:N", title="Group"), alt.Tooltip("units:Q", title="This year", format=",.0f"), alt.Tooltip("units_last_year:Q", title="Last year", format=",.0f"), alt.Tooltip("change:Q", title="Change", format="+,.0f")]),
            "Change in units by group of products")
    ui.numbers(box, src.set_axis(["Group", "This year", "Last year", "Change"], axis=1), {"This year": "{:,.0f}", "Last year": "{:,.0f}", "Change": "{:+,.0f}"})
with right:
    box = ui.card("Growth by department", f"{show} this year against last year.")
    d = years(sales, column, "dept_id").rename_axis("dept").reset_index()
    d["share"] = d["now"] / d["now"].sum()
    ui.draw(box, ui.bars(d, "dept", "growth", signed, [alt.Tooltip("dept:N", title="Department"), alt.Tooltip("growth:Q", title="Growth", format="+.1%"), alt.Tooltip("share:Q", title="Share of sales", format=".0%"), alt.Tooltip("now:Q", title="This year", format=",.0f")], room=0.35),
            "Growth by department")
    ui.numbers(box, d[["dept", "now", "before", "growth", "share"]].set_axis(["Department", "This year", "Last year", "Growth", "Share of sales"], axis=1), {"This year": "{:,.0f}", "Last year": "{:,.0f}", "Growth": "{:+.1%}", "Share of sales": "{:.0%}"})

box = ui.card("The whole period, 277 weeks", f"{show} a week since January 2011.")
w = sales.groupby("week")[column].sum().loc[:LAST].rename(show).reset_index()
w["date"] = w["week"].map(week_dates())
ui.draw(box, ui.lines(w, {show: ui.colors()["ours"]}, show, 260), f"{show} a week since January 2011")
ui.numbers(box, w[["date", show]].rename(columns={"date": "Week of"}), {"Week of": "{:%d %b %Y}", show: "{:,.0f}"})

st.subheader("What moves sales", anchor=False)
st.markdown("Measured over weeks 1 to 241 for all stores, so the filters do not change these. They are patterns, not proof of cause. The thin line on each bar is the likely range.")
days, holidays, prices = st.tabs(["Food assistance days", "Holidays", "Price changes"])
likely = [alt.Tooltip("low:Q", title="Likely low", format="+.1%"), alt.Tooltip("high:Q", title="Likely high", format="+.1%")]
ranges = {"Effect": "{:+.1%}", "Likely low": "{:+.1%}", "Likely high": "{:+.1%}"}
with days:
    t = load("snap").assign(state=lambda x: x["state"].map(STATES))
    box = ui.card("Food assistance days lift sales most in Wisconsin", "Extra food sales on days when food assistance (SNAP) is paid out.")
    ui.draw(box, ui.bars(t, "state", "effect", lambda v: signed(v, 0), [alt.Tooltip("state:N", title="State"), alt.Tooltip("effect:Q", title="Effect", format="+.1%"), *likely], likely=True), "Extra food sales on SNAP days by state")
    ui.numbers(box, t.set_axis(["State", "Effect", "Likely low", "Likely high"], axis=1), ranges)
with holidays:
    every = load("events")
    t = every[(every["low"] > 0) | (every["high"] < 0)].sort_values("adjusted", ascending=False)
    t = t.assign(event=t["event"] + t["when"].map({"event week": ", same week", "week before": ", week before"}))
    box = ui.card("Christmas week is the clearest dip", "Food sales against a normal week. Only events whose likely range leaves out zero are shown.")
    ui.draw(box, ui.bars(t, "event", "adjusted", lambda v: signed(v, 0), [alt.Tooltip("event:N", title="Event"), alt.Tooltip("adjusted:Q", title="Effect", format="+.1%"), *likely, alt.Tooltip("years:Q", title="Years of data")], likely=True), "Food sales around holidays")
    box.caption(f"Each event has only 4 or 5 years behind it, and {len(every)} were tested. Treat the small ones as hints.")
    ui.numbers(box, every.set_axis(["Event", "When", "Years", "Effect", "Likely low", "Likely high"], axis=1), ranges)
with prices:
    t = load("prices")
    box = ui.card("Small price cuts go with more sales, deep ones hardly do", "Units after a price change, against stores that kept their price. Deep cuts are mostly short markdowns.")
    ui.draw(box, ui.bars(t, "size", "effect", lambda v: signed(v, 0), [alt.Tooltip("size:N", title="Price change"), alt.Tooltip("effect:Q", title="Effect", format="+.1%"), *likely, alt.Tooltip("changes:Q", title="Price changes", format=",")], likely=True), "Units after a price change")
    ui.numbers(box, t.set_axis(["Price change", "Changes", "Effect", "Likely low", "Likely high"], axis=1), ranges | {"Changes": "{:,}"})
