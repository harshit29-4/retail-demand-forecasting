"""Phase 11, after the final test: errors as cost, possible empty shelves, and the hand review of the 20 largest misses.

python -m demand_forecast.final_followup

Reads the scored forecasts. It changes no forecast and no score. The queries are in sql/07_final_test_follow_up.sql.
"""
import duckdb
import matplotlib.pyplot as plt
import pandas as pd

from . import report, segments
from .config import METRICS, PROCESSED, ROOT, load_config
from .train import FORECASTS

SQL = ROOT / "sql" / "07_final_test_follow_up.sql"
BACK, GONE, BURST = "Came back after weeks at or near zero", "Stopped selling for 2 weeks", "Sudden jump while on sale"
# Written by hand on 17 December 2026, after looking at each line's weekly sales, price and the other 9 stores.
# The label describes the sales pattern. M5 has no stock or range records, so the reason behind it is not known.
REVIEW = {
    ("FOODS_2_360", "WI_2", 267): BACK, ("FOODS_2_360", "WI_2", 268): BACK, ("FOODS_2_360", "WI_2", 269): BACK, ("FOODS_2_360", "WI_2", 272): BURST,
    ("FOODS_3_120", "CA_3", 266): GONE, ("FOODS_3_120", "CA_3", 267): GONE, ("FOODS_3_120", "CA_1", 267): GONE, ("FOODS_3_587", "WI_3", 267): GONE,
    ("FOODS_3_444", "WI_2", 276): BACK, ("FOODS_3_444", "WI_2", 277): BACK, ("FOODS_3_362", "CA_3", 267): BACK, ("FOODS_3_233", "CA_3", 267): BACK,
    ("FOODS_1_004", "WI_2", 275): BACK, ("FOODS_3_007", "WI_2", 271): BACK, ("FOODS_3_007", "WI_2", 272): BACK,
    ("FOODS_3_382", "CA_3", 267): BURST, ("FOODS_3_382", "CA_3", 268): BURST, ("FOODS_3_498", "WI_2", 276): BURST,
    ("FOODS_3_811", "WI_2", 272): BURST, ("FOODS_3_282", "CA_3", 268): BURST}
# Where else the same stop or return happened in the same weeks
EVERYWHERE, STATE, ALONE = "Every store", "All 3 Wisconsin stores", "This store only"
SCOPE = {"FOODS_2_360": EVERYWHERE, "FOODS_3_120": EVERYWHERE, "FOODS_3_444": EVERYWHERE, "FOODS_3_362": EVERYWHERE, "FOODS_3_233": EVERYWHERE,
         "FOODS_1_004": EVERYWHERE, "FOODS_3_587": STATE, "FOODS_3_007": ALONE}


def rates() -> pd.DataFrame:
    i = load_config()["inventory"]
    pick = {"low": min, "base": None, "high": max}
    value = lambda k, how: i[k]["base"] if how is None else how(i[k]["test"])
    return pd.DataFrame([{"scenario": n, "margin": value("gross_margin", f), "lost_sale_multiple": value("lost_sale_margin_multiple", f),
                          "holding_rate": value("holding_rate_per_year", f)} for n, f in pick.items()])


def analyse(forecasts: pd.DataFrame, weekly: pd.DataFrame, assumed: pd.DataFrame) -> dict[str, pd.DataFrame]:
    con = duckdb.connect()
    for name, t in (("forecasts", forecasts), ("weekly", weekly), ("rates", assumed)):
        con.register(name, t)
    out = {}
    for name, body in segments.blocks(SQL.read_text(encoding="utf-8")):
        if name:
            out[name] = con.execute(body).df()
        else:
            con.execute(body)
    if con.execute("SELECT COUNT(*) FROM priced WHERE price IS NOT NULL").fetchall()[0][0] != 2 * len(forecasts):
        raise ValueError("A forecast has no price, or the join changed the number of rows")
    con.close()
    return out


def misses_chart(f: pd.DataFrame, weekly: pd.DataFrame) -> None:
    """Shown as an index (average week shown = 100), because the M5 data may not be passed on."""
    panels = [("FOODS_2_360", "WI_2", "Came back in every store"), ("FOODS_3_120", "CA_3", "Gone from every store for 2 weeks"),
              ("FOODS_3_382", "CA_3", "Jumped in one store only"), ("FOODS_3_498", "WI_2", "Stops and starts all the time")]
    fig, axes = plt.subplots(2, 2, figsize=(10, 6), sharex=True)
    for ax, (item, store, title) in zip(axes.flat, panels):
        line = lambda d: d[(d["item_id"] == item) & (d["store_id"] == store)].sort_values("week")
        w, p = line(weekly[weekly["week"] >= 248]), line(f)
        k = 100 / w["units_sold"].mean()
        ax.fill_between(p["week"], k * p["low"], k * p["high"], color=report.BLUE, alpha=0.15, lw=0, label="Likely range")
        ax.plot(w["week"], k * w["units_sold"], color=report.INK, lw=2, label="Sold")
        ax.plot(p["week"], k * p["locked"], color=report.BLUE, lw=2, label="Forecast")
        ax.axvline(265.5, color=report.MUTED, lw=1, ls="--")
        ax.set_title(f"{title}\n{item}, {store}", fontsize=10)
        ax.set_ylim(0)
        ax.yaxis.grid(True, color=report.GRID, lw=0.8)
        ax.set_axisbelow(True)
    for ax in axes[1]:
        ax.set_xlabel("Week. The final test starts at the dashed line")
    for ax in axes[:, 0]:
        ax.set_ylabel("Index, average week = 100")
    axes.flat[0].legend(loc="upper left", fontsize=9)
    report._save(fig, "final_test_largest_misses.png")


def main() -> None:
    f = pd.read_parquet(FORECASTS / "final_test_scored.parquet")
    weekly = pd.read_parquet(PROCESSED / "weekly_sales.parquet")
    out = analyse(f, weekly, rates())
    top = out["largest_misses"]
    keys = list(zip(top["item_id"], top["store_id"], top["week"]))
    if set(keys) != set(REVIEW):
        raise SystemExit(f"The hand review covers other misses: {set(keys) ^ set(REVIEW)}")
    top["what_happened"] = [REVIEW[k] for k in keys]
    top["where"] = [SCOPE[k[0]] if REVIEW[k] != BURST else "" for k in keys]
    for name, t in out.items():
        t.to_csv(METRICS / f"final_test_{name}.csv", index=False)
    misses_chart(f, weekly)


if __name__ == "__main__":
    main()
