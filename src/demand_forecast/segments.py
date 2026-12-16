"""Error analysis by segment, in SQL. The queries are in sql/04_error_analysis.sql. Validation weeks only.

python -m demand_forecast.segments
"""
import re

import duckdb
import pandas as pd

from . import calibrate, levels, report
from .config import METRICS, PROCESSED, ROOT, last_validation_week, load_config, md_table

SQL = ROOT / "sql" / "04_error_analysis.sql"


def blocks(text: str) -> list[tuple[str | None, str]]:
    """Split the file into setup statements (no name) and named queries."""
    parts = re.split(r"^-- (setup|name): *(.*)$", text, flags=re.M)[1:]
    return [(title.strip() if kind == "name" else None, body) for kind, title, body in zip(parts[::3], parts[1::3], parts[2::3])]


def analyse(forecasts: pd.DataFrame, weekly: pd.DataFrame, high_units: float) -> dict[str, pd.DataFrame]:
    """`forecasts` needs forecast, simple, actual and luck for each origin, horizon, item and store."""
    con = duckdb.connect()
    con.register("forecasts", forecasts)
    con.register("weekly", weekly)
    con.execute(f"SET VARIABLE high_units = {float(high_units)}")
    out = {}
    for name, body in blocks(SQL.read_text(encoding="utf-8")):
        if name:
            out[name] = con.execute(body).df()
        else:
            con.execute(body)
    rows = con.execute("SELECT COUNT(*) FROM labelled").fetchall()[0][0]
    if rows != len(forecasts):
        raise ValueError(f"The joins changed the number of forecasts: {len(forecasts)} became {rows}")
    con.close()
    return out


def load(seeds: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    r = levels.with_simple(calibrate.load_average(seeds))
    r["luck"] = levels.luck(r["forecast"].to_numpy())
    last = last_validation_week(load_config())
    weekly = pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", last)])
    return r[["origin", "horizon", "week", "item_id", "store_id", "dept_id", "forecast", "simple", "actual", "luck"]], weekly


def main(seeds: list[str] = calibrate.SEEDS) -> dict[str, pd.DataFrame]:
    out = analyse(*load(seeds), load_config()["segments"]["high_velocity_units"])
    for name, t in out.items():
        t.to_csv(METRICS / f"error_{name}.csv", index=False)
    write_report()
    return out


TITLES = {"velocity": "Sales speed", "pattern": "Sales pattern", "dept_id": "Department", "store_id": "Store", "state_id": "State", "price_band": "Price",
          "trend": "Recent trend", "snap": "SNAP days in the week", "event": "Holiday or event", "weeks_ahead": "Weeks ahead"}


def write_report() -> None:
    """Every number in the text is read from outputs/metrics/."""
    seg, pairs, few, top = (pd.read_csv(METRICS / f"error_{n}.csv") for n in ("segments", "pairs", "concentration", "top_lines"))
    clean = lambda v: re.sub(r"^\d\. ", "", str(v)).replace(" velocity", "")
    pct, signed = "{:.1%}".format, "{:+.1%}".format
    whole = "{:.0%}".format
    of = lambda g: seg[(seg["grouping"] == g) & ~seg["segment"].isin(["No sales yet", "New", "No earlier sales"])]
    at = seg.set_index(["grouping", "segment"])
    everything = at.loc[("everything", "All food")]
    high, low = at.loc[("velocity", "High velocity")], at.loc[("velocity", "Low velocity")]
    panel = lambda g: (TITLES[g], [(clean(r.segment), r.wape) for r in of(g).itertuples()])
    report.segment_chart([panel(g) for g in ("velocity", "pattern", "trend", "dept_id", "price_band", "weeks_ahead")], everything["wape"], "error_segments.png")
    cross = lambda p: pairs[pairs["pair"] == p].assign(a=lambda d: d["a"].map(clean), b=lambda d: d["b"].map(clean)).pivot(index="a", columns="b", values="wape")
    report.heat_chart([("Store and department", cross("store_id x dept_id")), ("Pattern and speed", cross("pattern x velocity").drop(index="No sales yet")),
                       ("Store and speed", cross("store_id x velocity"))], "error_pairs.png")
    why = of("why").assign(label=lambda d: d["segment"].map(clean))
    report.share_chart(why, "error_reasons.png")
    ordinary = at.loc[("why", "6. Ordinary week")]
    table = md_table(pd.DataFrame([{"Group": TITLES[g], "": clean(r.segment), "Error": pct(r.wape), "4-week average": pct(r.simple_wape), "Bias": signed(r.bias),
                                    "Share of units": pct(r.share_of_units), "Share of all missed units": pct(r.share_of_error)}
                                   for g in TITLES for r in of(g).itertuples()]))
    reasons = md_table(pd.DataFrame([{"What happened that week": r.label, "Share of forecasts": pct(r.share_of_forecasts), "Share of all missed units": pct(r.share_of_error)}
                                     for r in why.itertuples()]))
    worst = md_table(pd.DataFrame([{"Product": r.item_id, "Store": r.store_id, "Units sold": f"{r.units:,.0f}", "Units missed": f"{r.missed_units:,.0f}", "Error": whole(r.wape),
                                    "Bias": f"{r.bias:+.0%}", "Weeks with no sales": r.weeks_at_zero} for r in top.head(10).itertuples()]))
    tenth = few.set_index("top_share_of_lines").loc[0.10]
    spread = {g: of(g)["wape"].max() - of(g)["wape"].min() for g in ("store_id", "pattern")}
    both = pairs[pairs["pair"] == "velocity x why"].set_index(["a", "b"])
    common, often = top["item_id"].value_counts().index[0], top["item_id"].value_counts().iloc[0]
    (report.REPORTS / "error_analysis.md").write_text(f"""# Error analysis: where the forecast misses, and why

17 December 2026. Covers weeks 242 to 265, {int(everything["forecasts"]):,} forecasts of one product in one store in one week. The final test weeks have not been used. The queries are in [sql/04_error_analysis.sql](../sql/04_error_analysis.sql).

**Error** (WAPE) is the total miss as a share of units sold. **Bias** shows whether forecasts run too low (minus) or too high (plus).

M5 hides product names, so there are no categories such as milk or bread. We made our own groups from how each product behaves in each store, using sales up to week 241.

## Findings

**1. Slow sellers have the highest error rate, but fast sellers cause most of the missed units.** High-velocity lines (10 or more units a week) have {pct(high["wape"])} error and cause {whole(high["share_of_error"])} of all missed units. Low-velocity lines have {pct(low["wape"])} and cause {whole(low["share_of_error"])}. *So:* work on the forecast for fast sellers, and test simple minimum stock rules for slow ones.

**2. How a product sells matters more than where.** Error differs by {100 * spread["pattern"]:.0f} points between sales patterns, and by {100 * spread["store_id"]:.0f} points between the best and worst store. *So:* set stock rules by type of product, not by store.

![Error by group](figures/error_segments.png)

**3. Unusual weeks do much of the damage.** {whole(1 - ordinary["share_of_forecasts"])} of forecasts landed on a week when the product sold nothing, came back, changed price, or had sales more than double or halve. Those weeks hold {whole(1 - ordinary["share_of_error"])} of the missed units. In the other weeks, high-velocity lines have {pct(both.loc[("High velocity", "6. Ordinary week"), "wape"])} error. *So:* ask for real stock records first. They would show which of these weeks were empty shelves.

![What happened in the weeks we missed](figures/error_reasons.png)

{reasons}

These labels use what happened afterwards. They explain misses and can't be used to forecast. Weeks picked because sales jumped will always show a large miss, so the split shows where the error sits, not what could be saved.

**4. A few products hold much of the error.** {whole(0.10)} of lines ({int(tenth["lines"]):,}) cause {whole(tenth["share_of_error"])} of missed units. They also sell {whole(tenth["share_of_units"])} of all units. Product {common} appears in {often} stores among the 50 worst lines. *So:* a planner can review a short list by hand.

{worst}

**5. Falling products are forecast badly.** Error is {pct(at.loc[("trend", "Falling"), "wape"])} when sales have dropped by more than 30%, against {pct(at.loc[("trend", "Stable"), "wape"])} for stable products. *So:* check whether these products are being removed before ordering more.

**6. Error grows with distance.** It is {pct(at.loc[("weeks_ahead", "1"), "wape"])} one week ahead and {pct(at.loc[("weeks_ahead", "4"), "wape"])} four weeks ahead. *So:* shorter delivery times would cut the error more than any model change we tried.

**7. Thanksgiving week is harder than other weeks**, at {pct(at.loc[("event", "Thanksgiving week"), "wape"])} against {pct(at.loc[("event", "No event"), "wape"])} with no event. This rests on one Thanksgiving, so treat it as a hint.

## Two groups at a time

![Error for pairs of groups](figures/error_pairs.png)

## All groups

{table}

Our model beats the 4-week average in {"every group shown" if all((of(g)["wape"] < of(g)["simple_wape"]).all() for g in TITLES) else "most groups shown"}.

## How the groups are made

- **Sales speed:** average weekly units in that store over weeks 216 to 241. High is 10 or more.
- **Sales pattern:** standard cut-offs. Smooth and erratic products sell in most weeks. Intermittent and lumpy ones often skip weeks. Erratic and lumpy ones also sell very uneven amounts.
- **Recent trend:** last 4 weeks against the 22 before. Rising is more than 30% up, and falling is more than 30% down.
- **Price:** price in week 241.
- M5 has no stock records, so "possible empty shelf" is a guess.
- Lines too new to classify are left out of the tables by group. They are in the files.

Every number comes from `outputs/metrics/error_segments.csv`, `error_pairs.csv`, `error_concentration.csv` and `error_top_lines.csv`.
""", encoding="utf-8")


if __name__ == "__main__":
    main()
