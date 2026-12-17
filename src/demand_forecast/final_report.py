"""Charts and report of the final test. Written after scoring. Reads the saved tables only and cannot change a score.

python -m demand_forecast.final_report
"""
import matplotlib.pyplot as plt
import pandas as pd

from . import report
from .config import METRICS, REPORTS, md_table

NAMES = {"average": "4-week average", "locked": "Locked model", "matched": "With matching totals"}
COLORS = {"average": report.GRAY, "locked": report.BLUE, "matched": report.ORANGE}
PRODUCT, DEPT, SHOP = "One product in one store", "One department in one store", "One store"
pct, pct2, signed = "{:.1%}".format, "{:.2%}".format, "{:+.1%}".format


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(METRICS / f"final_test_{name}.csv")


def level_chart(t: pd.DataFrame) -> None:
    panels = [("all", "All products"), ("high", "High velocity"), ("low", "Low velocity")]
    fig, axes = plt.subplots(1, 3, figsize=(11, 4.4), sharey=True, sharex=True)
    for ax, (speed, title) in zip(axes, panels):
        for i, level in enumerate((SHOP, DEPT, PRODUCT)):
            for shift, v in zip((0.27, 0, -0.27), NAMES):
                w = t.loc[(level, speed, v), "wape"] * 100
                ax.barh(i + shift, w, height=0.24, color=COLORS[v], label=NAMES[v] if i == 0 else None)
                ax.text(w + 0.8, i + shift, f"{w:.1f}%", va="center", fontsize=9, color=report.INK)
        ax.set_yticks(range(3), ["One store", "One department\nin one store", "One product\nin one store"])
        ax.set_title(title, fontsize=11)
        ax.tick_params(length=0)
        ax.set_xlim(0, 54)
        ax.set_xlabel("Error (WAPE, %), lower is better", fontsize=9)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.07))
    fig.tight_layout()
    fig.savefig(report.FIGURES / "final_test_levels.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    raw = read("levels")
    t = raw.set_index(["level", "speed", "version"])
    four = read("four_weeks").set_index(["level", "speed", "version"])["wape"]
    win, card, seg = read("windows"), read("scorecard"), read("error_segments").set_index(["grouping", "segment"])
    rng = read("range").set_index(["grouping", "segment"])
    old = pd.read_csv(METRICS / "matching_validation.csv").query("origin == 'all'").set_index(["level", "version"])["wape"]
    level_chart(t)
    w = lambda level, v, speed="all": t.loc[(level, speed, v), "wape"]
    table = lambda speed: md_table(pd.DataFrame([{"Level": level, **{NAMES[v]: pct(w(level, v, speed)) for v in NAMES},
                                                  "Change from matching, points": f"{100 * (w(level, 'matched', speed) - w(level, 'locked', speed)):+.2f}"} for level in (PRODUCT, DEPT, SHOP)]))
    each = win[win["level"].isin([DEPT, SHOP])].pivot(index=["level", "origin"], columns="version", values="wape").reset_index()
    windows = md_table(pd.DataFrame([{"Level": r.level, "Weeks": f"{r.origin + 1} to {r.origin + 4}", **{NAMES[v]: pct(getattr(r, v)) for v in NAMES}} for r in each.itertuples()]))
    depts, shops = (card[card["level"] == x] for x in (DEPT, SHOP))
    stores = md_table(pd.DataFrame([{"Store": r.store_id, "Units sold": f"{r.units_sold:,.0f}", "4-week average": pct(r.average_wape), "Locked model": pct(r.locked_wape),
                                     "With matching totals": pct(r.matched_wape)} for r in shops.sort_values("locked_wape").itertuples()]))
    worst = md_table(pd.DataFrame([{"Store": r.store_id, "Department": r.department, "4-week average": pct(r.average_wape), "Locked model": pct(r.locked_wape),
                                    "Share of units": pct(r.share_of_units)} for r in depts.nlargest(6, "locked_wape").itertuples()]))
    units = md_table(pd.DataFrame([{"Version": NAMES[v], "Units short": f"{t.loc[(PRODUCT, 'all', v), 'units_short']:,.0f}",
                                    "Units over": f"{t.loc[(PRODUCT, 'all', v), 'units_over']:,.0f}", "Bias": signed(t.loc[(PRODUCT, "all", v), "bias"])} for v in NAMES]))
    totals = md_table(pd.DataFrame([{"Level": x, **{NAMES[v]: pct(four[(x, "all", v)]) for v in NAMES}} for x in (PRODUCT, DEPT, SHOP)]))
    ordinary, empty = seg.loc[("why", "6. Ordinary week")], seg.loc[("why", "1. Sold nothing (possible empty shelf)")]
    miss = t.loc[(PRODUCT, "all", "locked"), "units_short"] + t.loc[(PRODUCT, "all", "locked"), "units_over"]
    saved = t.loc[(PRODUCT, "all", "average"), ["units_short", "units_over"]].sum() - miss
    sold, ca2 = t.loc[(PRODUCT, "all", "locked"), "units_sold"], shops.set_index("store_id").loc["CA_2"]
    behind = depts[depts["locked_wape"] >= depts["average_wape"]]
    inside = rng.loc[("all", "all"), "inside"]
    yes = lambda ok: "Yes" if ok else "**No**"
    targets = md_table(pd.DataFrame([
        {"Target": "Beat the 4-week average, one product in one store", "Result": f"{pct(w(PRODUCT, 'locked'))} against {pct(w(PRODUCT, 'average'))}", "Met?": yes(w(PRODUCT, "locked") < w(PRODUCT, "average"))},
        *[{"Target": f"Same, {s} velocity", "Result": f"{pct(w(PRODUCT, 'locked', s))} against {pct(w(PRODUCT, 'average', s))}", "Met?": yes(w(PRODUCT, "locked", s) < w(PRODUCT, "average", s))} for s in ("high", "low")],
        *[{"Target": f"{x} under 10%", "Result": f"{pct(w(x, 'matched'))} with matching totals, {pct(w(x, 'locked'))} without", "Met?": yes(max(w(x, "matched"), w(x, "locked")) < 0.1)} for x in (DEPT, SHOP)],
        {"Target": "Total bias within 5%", "Result": f"{signed(t.loc[(PRODUCT, 'all', 'locked'), 'bias'])} for both versions", "Met?": yes(abs(t.loc[(PRODUCT, "all", "locked"), "bias"]) < 0.05)},
        {"Target": "The likely range holds 75% to 85% of results", "Result": pct(inside), "Met?": yes(0.75 <= inside <= 0.85)},
        {"Target": "Matching totals lowers department or store error", "Result": f"{100 * (w(DEPT, 'matched') - w(DEPT, 'locked')):+.2f} and {100 * (w(SHOP, 'matched') - w(SHOP, 'locked')):+.2f} points", "Met?": yes(w(DEPT, "matched") < w(DEPT, "locked") or w(SHOP, "matched") < w(SHOP, "locked"))}]))
    (REPORTS / "final_test.md").write_text(f"""# Final test results

17 December 2026. Weeks 266 to 277 (27 February to 20 May 2016), {int(t.loc[(PRODUCT, "all", "locked"), "forecasts"]):,} forecasts. Scored once. The rules, including the decision to use matching totals, were committed before any of these weeks was forecast ([docs/final_test_rules.md](../docs/final_test_rules.md)), and the forecasts were locked before scoring.

**Error** (WAPE) is the total miss as a share of units sold. **Bias** shows whether forecasts run too low (minus) or too high (plus).

## The answer

- **The locked model passed.** It beat the 4-week average for products, departments and stores, and for fast and slow sellers.
- **Matching totals did not help.** It made department and store error slightly worse, in all 3 windows. The small gain in validation did not repeat.

{targets}

## Both versions side by side

![Error by level and velocity](figures/final_test_levels.png)

**All products**

{table("all")}

**High velocity** (10 or more units a week, {pct(t.loc[(PRODUCT, "high", "locked"), "units_sold"] / sold)} of units)

{table("high")}

**Low velocity**

{table("low")}

## Why we say matching totals did not help

{windows}

- It was better in {int((depts["change"] < 0).sum())} of {len(depts)} departments and {int((shops["change"] < 0).sum())} of {len(shops)} stores.
- In validation it went from {pct2(old[(DEPT, "forecast")])} to {pct2(old[(DEPT, "matched")])} for departments. Here it went from {pct2(w(DEPT, "locked"))} to {pct2(w(DEPT, "matched"))}.
- Both differences are small and rest on a few windows. The fair reading is that there is no reliable gain, not that the method is harmful.
- It was chosen before the test, so {pct(w(DEPT, "matched"))} and {pct(w(SHOP, "matched"))} are the official department and store results. Going back to the locked model alone would be a choice made after seeing the test, and must be described that way.

## Insights

**1. The forecast avoids {saved:,.0f} units of error** over 12 weeks compared with the 4-week average, or {pct(saved / (miss + saved))} of its misses. This counts units short and units over together, and is not a stock saving.

{units}

**2. For a 4-week total of a department or store, the simple average was better.** The model is ahead week by week and for single products, but not here. In validation the model was ahead on these totals too, so this can go either way. *So:* use the model for weekly planning and product orders, and show the 4-week average next to it for monthly budgets.

{totals}

**3. CA_2 is the store to watch.** The model had {pct(ca2["locked_wape"])} error there against {pct(ca2["average_wape"])} for the simple average, the only store where it lost. It forecast {pct(-seg.loc[("store_id", "CA_2"), "bias"])} too low. Sales in this store jumped in 2015 (see [sales_patterns.md](sales_patterns.md)). *So:* check CA_2's totals by hand before using them.

{stores}

**4. Small departments miss most.** The model lost to the simple average in {len(behind)} of {len(depts)} departments: {", ".join(f"{r.store_id} {r.department}" for r in behind.itertuples())}. The six with the highest error:

{worst}

**5. Unusual weeks still do much of the damage.** Ordinary weeks are {pct(ordinary["share_of_forecasts"])} of forecasts and had {pct(ordinary["wape"])} error. Weeks with no sales, which may be empty shelves, are {pct(empty["share_of_forecasts"])} of forecasts and {pct(empty["share_of_error"])} of missed units. These labels use hindsight.

**6. Falling products are still forecast badly**, at {pct(seg.loc[("trend", "Falling"), "wape"])} error and {signed(seg.loc[("trend", "Falling"), "bias"])} bias, against {pct(seg.loc[("trend", "Stable"), "wape"])} for stable ones. Together they sold more than forecast. *So:* don't cut orders for them on the forecast alone.

## Read this before quoting the numbers

- **These weeks were easier.** The model's product error fell from 37.4% in validation to {pct(w(PRODUCT, "locked"))}, but the 4-week average also fell, from 43.1% to {pct(w(PRODUCT, "average"))}. Against that average, the model's error is {pct(1 - w(PRODUCT, "locked") / w(PRODUCT, "average"))} lower here and was 13.3% lower in validation. So the model did not improve.
- 12 weeks in spring say nothing about Christmas or Thanksgiving.
- The likely range is too wide, as it was in validation.
- Sales are not demand. A product that was out of stock shows as zero.
- Not done yet from Phase 11: the hand review of the 20 largest misses, errors turned into cost, and the notebook.

Every number comes from `outputs/metrics/final_test_*.csv`, made by [sql/06_final_test.sql](../sql/06_final_test.sql) and [sql/04_error_analysis.sql](../sql/04_error_analysis.sql). The product, department and store errors were recomputed from the raw daily file and agree.
""", encoding="utf-8")


if __name__ == "__main__":
    main()
