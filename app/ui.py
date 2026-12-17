"""Filters, number formats and charts shared by the pages."""
import altair as alt
import pandas as pd
import streamlit as st

from logic import AVERAGE, MODEL, OURS, SPEEDS, STATES, TEST, load, week_dates

LIGHT = {"ink": "#191919", "soft": "#5f5f5f", "ours": "#257de0", "average": "#f47230", "last": "#a3a3a3", "down": "#ec4647", "flag": "#fdecea", "flag_text": "#b3261e"}
DARK = {"ink": "#efefef", "soft": "#a6a6a6", "ours": "#338ced", "average": "#e76624", "last": "#7d7d7d", "down": "#eb6263", "flag": "#3b1c1a", "flag_text": "#ff9a92"}
TERMS = {
    "error": "The total miss as a share of units sold. 5% means the misses add up to 5 units for every 100 sold. Lower is better.",
    "bias": "Whether forecasts run low or high overall. Minus means too low.",
    "target": "How often the stock should be enough. At 95%, stock covers the need in 95 of 100 cases. Higher means fewer empty shelves and more stock.",
    "met": "Units we could have sold from stock, as a share of units wanted. Simulated.",
    "weeks": "How many weeks of sales the stock would last. Simulated.",
    "margin": "Profit kept from each dollar of sales, before other costs. The data has no margins, so this is an assumption.",
    "holding": "What it costs to keep stock for a year, as a share of its value. Also an assumption.",
    "speed": "Fast sellers sell at least 10 units a week in that store, on average over weeks 216 to 241.",
    "empty": "Weeks in which a product on sale sold nothing. It may be an empty shelf or no demand. The data does not say.",
}


def colors() -> dict:
    return DARK if st.context.theme.type == "dark" else LIGHT


# Numbers
def pct(v: float, digits: int = 1) -> str:
    return f"{v:.{digits}%}".replace("-", "−")


def signed(v: float, digits: int = 1) -> str:
    return f"{v:+.{digits}%}".replace("-", "−")


def short(v: float) -> str:
    a = abs(v)
    text = f"{a / 1e6:.1f}M" if a >= 1e7 else f"{a / 1e6:.2f}M" if a >= 1e6 else f"{a / 1e3:.0f}K" if a >= 1e4 else f"{a:,.0f}"
    return ("−" if v < 0 else "") + text


def dollars(v: float) -> str:
    return ("−$" if v < 0 else "$") + short(abs(v))


# Filters. They are tied to the web address, so they stay set on every page and a filtered view can be shared as a link
def reset() -> None:
    for key in ("state", "store", "dept", "speed"):
        st.session_state[key] = "All"


def filters() -> dict:
    cells = load("weekly")[["store_id", "dept_id"]].drop_duplicates()
    with st.sidebar:
        st.subheader("Filters", anchor=False)
        state = st.selectbox("State", ["All", *STATES], format_func=lambda s: STATES.get(s, "All states"), key="state", bind="query-params")
        stores = [s for s in sorted(cells["store_id"].unique()) if state == "All" or s.startswith(state)]
        if st.session_state.get("store", "All") not in ["All", *stores]:
            st.session_state["store"] = "All"
        store = st.selectbox("Store", ["All", *stores], format_func=lambda s: "All stores" if s == "All" else s, key="store", bind="query-params")
        dept = st.selectbox("Department", ["All", *sorted(cells["dept_id"].unique())], format_func=lambda s: "All departments" if s == "All" else s, key="dept", bind="query-params")
        speed = st.selectbox("Sales speed", ["All", *SPEEDS], format_func=lambda s: SPEEDS.get(s, "All speeds"), key="speed", bind="query-params", help=TERMS["speed"])
        st.button("Reset filters", on_click=reset, width="stretch", disabled=all(v == "All" for v in (state, store, dept, speed)))
        st.caption("Filters stay set when you change page. Copy the web address to share this view.")
    return {k: None if v == "All" else v for k, v in {"state": state, "store": store, "dept": dept, "speed": speed}.items()}


def measure() -> str:
    return st.segmented_control("Show", ["Units", "Sales value"], default="Units", required=True, key="measure", bind="query-params")


def header(title: str, text: str) -> None:
    st.title(title, anchor=False)
    st.markdown(text)


def speed_note(f: dict) -> None:
    if f["speed"]:
        st.info("Be careful with growth by sales speed. Products were called fast or slow from weeks inside both years, so part of any growth comes from how the groups were picked.", icon=":material/info:")


def tiles(items: list[dict]) -> None:
    """A row of number cards, below each other on a phone. `delta` is coloured, `note` is plain text that wraps."""
    for column, i in zip(st.columns(len(items)), items):
        with column.container(border=True, height="stretch", gap="small"):
            st.metric(i["label"], i["value"], i.get("delta"), help=i.get("help"))
            if "note" in i:
                st.caption(i["note"])


def card(title: str, about: str = ""):
    box = st.container(border=True, height="stretch")
    box.subheader(title, anchor=False)
    if about:
        box.caption(about)
    return box


def numbers(box, table: pd.DataFrame, formats: dict) -> None:
    with box.expander("Show the numbers"):
        st.dataframe(table.style.format(formats, na_rep=""), hide_index=True, width="stretch")


def draw(box, chart: alt.Chart, about: str) -> None:
    box.altair_chart(chart.configure_view(strokeWidth=0), width="stretch", alt=about)


# Charts
def lines(t: pd.DataFrame, series: dict[str, str], axis: str, height: int = 300, fmt: str = "~s", band: tuple[str, str] | None = None, split: bool = False, marks: tuple = ()) -> alt.LayerChart:
    """`t` has a column `date` and one column for each line. `series` gives the color of each."""
    c, names = colors(), list(series)
    long = t.melt("date", names, var_name="line", value_name="value").dropna()
    x = alt.X("date:T", title=None, axis=alt.Axis(format="%b %Y", tickCount=6, grid=False, labelOverlap=True))
    layers = []
    if band:
        layers.append(alt.Chart(t.dropna(subset=list(band))).mark_area(opacity=0.18, color=c["ours"]).encode(x=x, y=alt.Y(f"{band[0]}:Q", title=axis), y2=f"{band[1]}:Q"))
    legend = alt.Legend(title=None, orient="top", columns=2) if len(names) > 1 else None
    layers.append(alt.Chart(long).mark_line(strokeWidth=2.2).encode(x=x, y=alt.Y("value:Q", title=axis, axis=alt.Axis(format=fmt, tickCount=5), scale=alt.Scale(zero=True)),
                                                                    color=alt.Color("line:N", scale=alt.Scale(domain=names, range=list(series.values())), legend=legend)))
    if split:
        line = pd.DataFrame({"date": [week_dates()[TEST]], "text": ["Final test starts"]})
        layers += [alt.Chart(line).mark_rule(color=c["soft"], strokeDash=[6, 4]).encode(x="date:T"), alt.Chart(line).mark_text(color=c["soft"], align="left", dx=6, dy=-9, fontSize=12).encode(x="date:T", y=alt.datum(0), text="text:N")]
    for column, color, shape in marks:
        layers.append(alt.Chart(t[t[column].notna()]).mark_point(filled=True, size=90, color=color, shape=shape, opacity=1).encode(x=x, y=f"{column}:Q"))
    near = alt.selection_point(nearest=True, on="pointerover", fields=["date"], empty=False)
    tips = [alt.Tooltip("date:T", title="Week of", format="%d %b %Y"), *[alt.Tooltip(f"{n}:Q", title=n, format=",.0f") for n in names]]
    if band:
        tips += [alt.Tooltip(f"{band[0]}:Q", title="Likely low", format=",.0f"), alt.Tooltip(f"{band[1]}:Q", title="Likely high", format=",.0f")]
    layers.append(alt.Chart(t).mark_rule(color=c["soft"], strokeWidth=1.5).encode(x=x, opacity=alt.condition(near, alt.value(0.6), alt.value(0)), tooltip=tips).add_params(near))
    return alt.layer(*layers).properties(height=height)


def bars(t: pd.DataFrame, label: str, value: str, fmt, tooltip: list, likely: bool = False, room: float = 0.22) -> alt.LayerChart:
    """Sideways bars in the order of the table, blue above zero and red below. `likely` adds the range from `low` to `high`."""
    c = colors()
    up = t[value] >= 0
    t = t.assign(_text=[fmt(v) for v in t[value]], _up=up, _end=t["high"].where(up, t["low"]) if likely else t[value])
    lo, hi = min(0, t["_end"].min()), max(0, t["_end"].max())
    span = (hi - lo) or 1
    scale = alt.Scale(domain=[lo - span * room * bool(lo < 0), hi + span * room * bool(hi > 0)], nice=False)
    y = alt.Y(f"{label}:N", sort=None, title=None, axis=alt.Axis(labelLimit=240, ticks=False, domain=False, labelFontSize=13))
    base = alt.Chart(t).encode(y=y, tooltip=tooltip)
    layers = [base.mark_bar(cornerRadiusEnd=4, height=18).encode(x=alt.X(f"{value}:Q", axis=None, scale=scale), color=alt.condition(alt.datum._up, alt.value(c["ours"]), alt.value(c["down"])))]
    if likely:
        layers.append(base.mark_rule(color=c["ink"], strokeWidth=1.5).encode(x=alt.X("low:Q", axis=None), x2="high:Q"))
    for side, test, dx in (("left", alt.datum._up, 6), ("right", ~alt.datum._up, -6)):
        layers.append(base.transform_filter(test).mark_text(align=side, dx=dx, color=c["ink"], fontSize=13).encode(x=alt.X("_end:Q", axis=None), text="_text:N"))
    return alt.layer(*layers).properties(height=len(t) * 32 + 10)


def pairs(t: pd.DataFrame) -> alt.LayerChart:
    """Our error next to the error of the 4-week average, one row for each group."""
    c, names = colors(), [OURS, AVERAGE]
    long = t.melt("group", ["ours", "average"], var_name="who", value_name="error").replace({"who": {"ours": OURS, "average": AVERAGE}}).merge(t, on="group")
    y = alt.Y("group:N", sort=t["group"].tolist(), title=None, axis=alt.Axis(ticks=False, domain=False, grid=False, labelFontSize=13))
    legend = alt.Legend(title=None, orient="top")
    tip = [alt.Tooltip("group:N", title="Group"), alt.Tooltip("ours:Q", title=OURS, format=".1%"), alt.Tooltip("average:Q", title=AVERAGE, format=".1%"), alt.Tooltip("bias:Q", title="Our bias", format="+.1%")]
    dots = alt.Chart(long).mark_point(filled=True, size=130, opacity=1).encode(
        y=y, x=alt.X("error:Q", title=None, axis=alt.Axis(format="%", tickCount=5), scale=alt.Scale(domain=[0, long["error"].max() * 1.1], nice=False)), tooltip=tip,
        color=alt.Color("who:N", scale=alt.Scale(domain=names, range=[c["ours"], c["average"]]), legend=legend), shape=alt.Shape("who:N", scale=alt.Scale(domain=names, range=["circle", "square"]), legend=legend))
    return alt.layer(alt.Chart(t).mark_rule(color=c["last"], strokeWidth=2).encode(y=y, x="ours:Q", x2="average:Q"), dots).properties(height=len(t) * 32 + 60)


def service_curve(t: pd.DataFrame, target: float) -> alt.LayerChart:
    c, names = colors(), [OURS, AVERAGE]
    t = t.assign(rule=t["rule"].replace({MODEL: OURS}), chosen=t["target"] == target, text=[pct(v) for v in t["met"]])
    low = int(t["met"].min() * 50) / 50
    base = alt.Chart(t).encode(x=alt.X("stock:Q", title="Money in stock (assumed cost)", axis=alt.Axis(format="$~s", tickCount=5, grid=False), scale=alt.Scale(zero=True)),
                               y=alt.Y("met:Q", title="Demand met", axis=alt.Axis(format="%", tickCount=5), scale=alt.Scale(domain=[low, 1], nice=False)))
    color = alt.Color("rule:N", scale=alt.Scale(domain=names, range=[c["ours"], c["average"]]), legend=alt.Legend(title=None, orient="top"))
    tip = [alt.Tooltip("rule:N", title="Ordering from"), alt.Tooltip("target:Q", title="Service target", format=".0%"), alt.Tooltip("met:Q", title="Demand met", format=".1%"), alt.Tooltip("stock:Q", title="Money in stock", format="$,.0f")]
    layers = [base.mark_line(strokeWidth=2).encode(color=color, order="target:Q"), base.mark_point(filled=True, opacity=1).encode(color=color, size=alt.condition(alt.datum.chosen, alt.value(230), alt.value(60)), tooltip=tip)]
    for rule, style in ((OURS, {"align": "right", "dx": -12, "dy": -6}), (AVERAGE, {"align": "left", "dx": 12, "dy": 10})):
        layers.append(base.transform_filter(alt.datum.chosen & (alt.datum.rule == rule)).mark_text(color=c["ink"], fontSize=13, **style).encode(text="text:N"))
    return alt.layer(*layers).properties(height=330)


def step_bars(s: pd.DataFrame) -> alt.Chart:
    c, names = colors(), ["Extra profit", "Extra cost of stock"]
    label = [f"to {b:.0%}|{'pays' if p else 'no gain'}" for b, p in zip(s["to"], s["pays"])]
    long = s.assign(step=label).melt(["step", "left_over"], ["extra_margin", "extra_holding"], var_name="what", value_name="money").replace({"what": dict(zip(["extra_margin", "extra_holding"], names))})
    return alt.Chart(long).mark_bar(cornerRadiusEnd=4).encode(
        x=alt.X("step:N", sort=label, title=None, axis=alt.Axis(labelAngle=0, labelExpr="split(datum.label, '|')", ticks=False, labelFontSize=13)), xOffset=alt.XOffset("what:N", sort=names),
        y=alt.Y("money:Q", title="Dollars a year", axis=alt.Axis(format="$~s", tickCount=5)), color=alt.Color("what:N", scale=alt.Scale(domain=names, range=[c["ours"], c["average"]]), legend=alt.Legend(title=None, orient="top")),
        tooltip=[alt.Tooltip("what:N", title="Part"), alt.Tooltip("money:Q", title="A year", format="$,.0f"), alt.Tooltip("left_over:Q", title="Left over", format="$,.0f")]).properties(height=330)
