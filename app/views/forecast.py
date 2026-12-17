import altair as alt
import pandas as pd
import streamlit as st

import ui
from logic import AVERAGE, OURS, SPEEDS, errors, load, name, pick, week_dates
from ui import pct, signed

f = st.session_state["filters"]
t = pick(load("forecast"), f)
line, dept, store = (errors(t, level) for level in ("product", "department", "store"))
better = 1 - line["ours"] / line["average"]
ui.header(f"{name(f)}: our forecast misses {pct(better, 0)} less than a 4-week average" if better > 0 else f"{name(f)}: the 4-week average was better here",
          "We forecast units for each product, store and week, 1 to 4 weeks ahead. The scores cover 12 weeks kept aside for one final test, 27 February to 20 May 2016.")
worse = [word for word, e in (("department", dept), ("store", store)) if e["ours"] > e["average"]]
if better > 0 and worse:
    st.warning(f"That holds for single products. For {' and '.join(worse)} totals, the 4-week average was closer in this view.", icon=":material/warning:")


def tile(label: str, e: dict) -> dict:
    return {"label": label, "value": pct(e["ours"]), "note": f"4-week average {pct(e['average'])}",
            "help": "For one week in one store. " + ui.TERMS["error"] + " Misses partly cancel out when products are added up, so totals have a lower error."}


inside = line["inside"]
ui.tiles([tile("Error: product", line), tile("Error: department", dept), tile("Error: store", store),
          {"label": "Bias", "value": signed(line["bias"]), "note": "runs low" if line["bias"] < 0 else "runs high", "help": ui.TERMS["bias"]},
          {"label": "Inside range", "value": pct(inside), "note": ("too wide" if inside > 0.85 else "too narrow" if inside < 0.75 else "on target") + ", goal 75% to 85%",
           "help": "Share of results that fell inside the range we gave with each forecast."}])

c = ui.colors()
box = ui.card("Sold against forecast", "All products in this view added up. Weeks before the dashed line helped to choose the model, so the scores use only the weeks after it.")
w = t.groupby("week")[["sold", "model", "average"]].sum().set_axis(["Sold", OURS, AVERAGE], axis=1).reset_index()
w["date"] = w["week"].map(week_dates())
ui.draw(box, ui.lines(w, {"Sold": c["ink"], OURS: c["ours"], AVERAGE: c["average"]}, "Units", 320, split=True), "Units sold against our forecast and the 4-week average")
v = load("levels").set_index(["level", "version"])["wape"]
box.caption(f"Over all food, the version picked before the final test scored {pct(v[('One department in one store', 'matched')])} for departments and {pct(v[('One store', 'matched')])} for stores. "
            "We dropped its extra step after seeing the test, so the version shown here was picked afterwards.")
ui.numbers(box, w[["date", "Sold", OURS, AVERAGE]].rename(columns={"date": "Week of"}), {"Week of": "{:%d %b %Y}", "Sold": "{:,.0f}", OURS: "{:,.0f}", AVERAGE: "{:,.0f}"})


def groups(column: str, names: dict | None = None) -> pd.DataFrame:
    g = pd.DataFrame([{"group": (names or {}).get(k, k), **errors(x)} for k, x in t.groupby(column)])
    return g[["group", "ours", "average", "bias"]].sort_values("ours")


left, right = st.columns(2)
for column, title, g in ((left, "Where it works, by store", groups("store_id")), (right, "Where it works, by department and speed", pd.concat([groups("dept_id"), groups("speed", SPEEDS)]))):
    with column:
        box = ui.card(title, "Error for one product in one store in one week. Further left is better.")
        ui.draw(box, ui.pairs(g), title)
        ui.numbers(box, g.set_axis(["Group", "Our error", "4-week average", "Our bias"], axis=1), {"Our error": "{:.1%}", "4-week average": "{:.1%}", "Our bias": "{:+.1%}"})

risk = pick(load("risk"), f)
box = ui.card("Look at one product", "The 50 products that lose the most profit to empty shelves in our stock simulation.")
if risk.empty:
    box.info("None of the 50 products is in this view. Change the filters to see one.")
else:
    labels = {r.place: f"{r.item_id} in {r.store_id}" for r in risk.itertuples()}
    place = box.selectbox("Product", list(labels), format_func=labels.get, key="product")
    p = load("products").query("place == @place").rename(columns={"sold": "Sold", "model": OURS})
    p = p.assign(date=p["week"].map(week_dates()), short_at=p["Sold"].where(p["short"]), price_at=p["Sold"].where(p["price_moved"])).drop(columns=["short", "price_moved"])
    ui.draw(box, ui.lines(p, {"Sold": c["ink"], OURS: c["ours"]}, "Index, usual week = 100", 300, fmt=",.0f", band=("low", "high"), split=True, marks=(("short_at", c["down"], "triangle-down"), ("price_at", c["average"], "diamond"))),
            f"Sales index of {labels[place]} against our forecast")
    r = risk.set_index("place").loc[place]
    box.markdown(f"**Suggested action:** {r['suggested_action'].split(': ')[-1]}. It was short in {r['short_weeks']:.0f} of 32 simulated weeks.")
    box.caption("Shaded: the likely range, meant to hold 8 of 10 results. Red triangle: short of stock in the simulation. Orange diamond: the price changed. "
                "Sales are an index because the data's rules do not allow passing on the sales of single products.")

why = load("reasons").assign(segment=lambda x: x["segment"].str[3:])
box = ui.card("Unusual weeks cause more than their share of misses", "Share of all missed units, by what happened that week. All stores, so the filters do not change this.")
ui.draw(box, ui.bars(why, "segment", "share_of_error", lambda x: pct(x, 0), [alt.Tooltip("segment:N", title="What happened"), alt.Tooltip("share_of_error:Q", title="Share of missed units", format=".0%"), alt.Tooltip("share_of_forecasts:Q", title="Share of forecasts", format=".0%")]),
        "Share of missed units by what happened that week")
ui.numbers(box, why.set_axis(["What happened", "Share of forecasts", "Share of missed units"], axis=1), {"Share of forecasts": "{:.0%}", "Share of missed units": "{:.0%}"})
