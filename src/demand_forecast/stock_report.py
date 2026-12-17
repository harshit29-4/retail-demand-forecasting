"""Phase 12: charts and reports/stock_simulation.md, from the saved tables. Every number in the text is read from outputs/metrics/.

python -m demand_forecast.stock_report
"""
import matplotlib.pyplot as plt
import pandas as pd

from . import report
from .config import METRICS, md_table
from .report import BLUE, GRAY, GRID, INK, MUTED, ORANGE
from .stock import AVERAGE, BUSIEST, FIXED, GROUPED, MODEL

PERIODS = {"validation": "Weeks 246 to 265", "test": "Weeks 266 to 277"}
SPEEDS = {"all": "All", "high": "Fast sellers", "low": "Slow sellers"}
pct, whole = "{:.1%}".format, "{:.0%}".format
money = lambda v: f"${v:,.0f}"
thousands = lambda v: f"${v / 1000:,.0f}k"


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(METRICS / f"stock_{name}.csv")


def finish(ax) -> None:
    ax.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def curve_chart(c: pd.DataFrame) -> None:
    """Service against stock: the "done when" chart of Phase 12."""
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.8), sharey=True)
    c = c[c["period"] == "validation"]
    for ax, speed in zip(axes, ("high", "low")):
        for rule, color, marker, label in ((FIXED, GRAY, "D", "Fixed weeks of cover"), (AVERAGE, ORANGE, "s", "4-week average + safety stock"), (MODEL, BLUE, "o", "Locked model + safety stock")):
            d = c[(c["speed"] == speed) & (c["rule"] == rule) & (c["demand_met"] >= 0.895)].sort_values("demand_met")
            ax.plot(d["stock_at_cost"] / 1000, d["demand_met"] * 100, color=color, lw=2, marker=marker, ms=7, label=label)
            if rule == MODEL:
                for _, r in d[d["service_target"].isin([0.8, 0.9, 0.95, 0.98])].iterrows():
                    ax.annotate(r["setting"], (r["stock_at_cost"] / 1000, r["demand_met"] * 100), xytext=(-7, 6), textcoords="offset points", ha="right", fontsize=9, color=INK)
        if speed == "low":
            d = c[(c["speed"] == speed) & (c["rule"] == BUSIEST)]
            ax.scatter(d["stock_at_cost"] / 1000, d["demand_met"] * 100, color=INK, marker="^", s=55, zorder=3, label="Enough for the busiest 3 weeks")
        ax.set_title(SPEEDS[speed], fontsize=11)
        ax.set_xlabel("Average stock, thousand dollars at cost (assumed)")
        ax.set_xlim(0)
        finish(ax)
    axes[0].set_ylabel("Demand met (%)")
    handles, names = axes[1].get_legend_handles_labels()
    fig.legend(handles, names, loc="upper center", bbox_to_anchor=(0.5, 1.07), ncols=4, fontsize=9)
    fig.tight_layout()
    fig.savefig(report.FIGURES / "stock_curves.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def service_chart(s: pd.DataFrame) -> None:
    """What each step up in the service target earns and costs in a year."""
    fig, axes = plt.subplots(2, 2, figsize=(10, 6), sharex=True, sharey=True)
    s = s[(s["rule"] == MODEL) & (s["period"] == "validation")]
    for row, (costs, title) in zip(axes, (("base", "middle costs"), ("worst", "costs least in favour of more stock"))):
        for ax, speed in zip(row, ("high", "low")):
            d = s[(s["costs"] == costs) & (s["speed"] == speed)].sort_values("to_target")
            for shift, column, color, label in ((-0.2, "extra_margin", BLUE, "Extra margin from units no longer short"), (0.2, "extra_holding", ORANGE, "Extra cost of holding stock")):
                x = [i + shift for i in range(len(d))]
                ax.bar(x, d[column] / 1000, width=0.36, color=color, label=label)
                for xx, v in zip(x, d[column] / 1000):
                    ax.text(xx, v + 0.6, f"{v:.0f}", ha="center", fontsize=9, color=INK)
            ax.set_xticks(range(len(d)), [f"{a:.0%} to {b:.0%}" for a, b in zip(d["from_target"], d["to_target"])])
            ax.set_title(f"{SPEEDS[speed]}, {title}", fontsize=10.5)
            finish(ax)
            ax.xaxis.grid(False)
    for ax in axes[:, 0]:
        ax.set_ylabel("Thousand dollars a year")
    for ax in axes[1]:
        ax.set_xlabel("Step up in the service target")
    handles, names = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, names, loc="upper center", bbox_to_anchor=(0.5, 1.05), ncols=2)
    fig.tight_layout()
    fig.savefig(report.FIGURES / "stock_cost_of_service.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def offers(s: pd.DataFrame) -> pd.DataFrame:
    """Demand met in offer weeks, with and without extra stock."""
    d = s[(s["rule"] == MODEL) & (s["speed"] == "all") & s["scenario"].str.contains(" off, ") & ~s["scenario"].str.contains("dip")]
    parts = d["scenario"].str.extract(r"^(?P<depth>.*) off, (?P<lift>\w+) lift, (?P<order>.*)$")
    return pd.concat([d, parts], axis=1).pivot(index=["period", "depth", "lift"], columns="order", values="demand_met_in_offer_weeks").reset_index()


def offer_chart(o: pd.DataFrame) -> None:
    d = o[o["period"] == "validation"].iloc[::-1].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.hlines(d.index, d["nothing extra ordered"] * 100, d["extra ordered"] * 100, color=GRAY, lw=2, zorder=1)
    for column, color, marker, label, side in (("nothing extra ordered", ORANGE, "s", "Nothing extra ordered", -1), ("extra ordered", BLUE, "o", "Extra ordered in advance", 1)):
        ax.scatter(d[column] * 100, d.index, color=color, marker=marker, s=66, zorder=2, label=label)
        for y, v in enumerate(d[column] * 100):
            ax.annotate(f"{v:.1f}", (v, y), xytext=(9 * side, 0), textcoords="offset points", ha="left" if side > 0 else "right", va="center", fontsize=9)
    ax.set_yticks(d.index, [f"{r.depth} off, {r.lift} estimate of the lift" for r in d.itertuples()])
    ax.set_xlim(86, 100)
    ax.set_ylim(-0.6, len(d) - 0.4)
    ax.set_xlabel("Demand met in offer weeks (%). The axis starts at 86%")
    finish(ax)
    ax.yaxis.grid(False)
    ax.legend(loc="lower center", bbox_to_anchor=(0.4, 1.0), ncols=2)
    report._save(fig, "stock_offers.png")


def recommended_target(s: pd.DataFrame) -> float:
    """Rule 2: the highest of 90%, 95% and 98% whose last step pays for both speeds in the worst case, on validation weeks."""
    d = s[(s["rule"] == MODEL) & (s["period"] == "validation") & (s["costs"] == "worst") & s["speed"].isin(["high", "low"]) & s["to_target"].isin([0.9, 0.95, 0.98])]
    good = d.groupby("to_target")["pays"].all()
    if not good.any():
        raise SystemExit("No service target pays in the worst case. Rewrite the conclusion by hand")
    return float(good[good].index.max())


def main() -> None:
    c, steps, same, slow, sc, few, risk, gain = (read(n) for n in ("curves", "cost_of_service", "same_service", "slow_rules", "scenarios", "concentration", "risk_lines", "saving_range"))
    used, stores = read("lines_used").iloc[0], read("stores")
    curve_chart(c), service_chart(steps), offer_chart(offers(sc))
    g = gain.set_index(["period", "speed"])
    at = c.set_index(["period", "speed", "rule", "setting"])
    if not (gain["low"] > 0).all():
        raise SystemExit("The model no longer saves stock everywhere. Rewrite the conclusion by hand")
    target = recommended_target(steps)
    t = f"{target:.0%}"
    if slow[(slow["period"] == "validation") & slow["rule"].isin([BUSIEST, "Set number of units"])]["rule_saves"].max() >= 0.02:
        raise SystemExit("A simple rule now wins for slow sellers. Rewrite the conclusion by hand")
    step = steps[steps["rule"] == MODEL].set_index(["period", "speed", "costs", "to_target"])
    scen = sc.set_index(["scenario", "rule", "service_target", "period", "speed"])
    base = lambda p, rule=MODEL, q=0.95: scen.loc[("Base", rule, q, p, "all")]
    saved = {p: g.loc[(p, "all"), "stock_saving"] * at.loc[(p, "all", AVERAGE, "95%"), "stock_at_cost"] for p in PERIODS}

    savings = md_table(pd.DataFrame([{"Weeks": PERIODS[p], "Products": SPEEDS[k], "Demand met by both": pct(r.demand_met), "Stock the model saves": pct(r.stock_saving),
                                      "Likely range": f"{pct(r.low)} to {pct(r.high)}"} for (p, k), r in g.iterrows()]))
    level = md_table(pd.DataFrame([{"Ordering rule": rule, **{f"{PERIODS[p]}, {SPEEDS[k].lower()}": (lambda d: thousands(d.iloc[0]) if len(d) else "never reached")(
        same[(same["scenario"] == "Base") & (same["period"] == p) & (same["speed"] == k) & (same["rule"] == rule) & (same["demand_met"] == 0.97)]["stock_at_cost"])
        for p in PERIODS for k in ("high", "low")}} for rule in (MODEL, AVERAGE, BUSIEST, FIXED)]))
    price = md_table(pd.DataFrame([{"Step in the target": f"{r['from_target']:.0%} to {q:.0%}", "Demand met after": pct(r["demand_met"]), "Extra stock": money(r["extra_stock_at_cost"]),
                                    "Extra units sold a year": f"{r['extra_units_sold']:,.0f}", "Extra margin a year": money(r["extra_margin"]), "Extra holding cost a year": money(r["extra_holding"]),
                                    "Stops paying above this holding cost": f"{r['break_even_holding_rate']:.0%} a year"}
                                   for q, r in step.loc[("validation", "all", "base")].iterrows()]))
    pays = md_table(pd.DataFrame([{"Costs": n, "Products": SPEEDS[k], **{f"Step to {q:.0%}": " / ".join("pays" if step.loc[(p, k, cost, q), "pays"] else "does not" for p in PERIODS) for q in (0.9, 0.95, 0.98, 0.99)}}
                                  for cost, n in (("base", "Middle: 30% margin, 25% holding"), ("worst", "Least favourable: 20% margin, 35% holding")) for k in ("high", "low")]))
    covered = md_table(pd.DataFrame([{"Products": SPEEDS[k], **{f"{PERIODS[p]}, target {s}": pct(at.loc[(p, k, MODEL, s), "target_was_enough"]) for p in PERIODS for s in ("90%", "95%")}} for k in ("high", "low")]))
    simple = slow[slow["rule"].isin([BUSIEST, AVERAGE]) & slow["model_stock_at_cost"].notna() & slow["setting"].isin(["of the last 13", "of the last 26", "of the last 52", "90%", "95%"])]
    slow_table = md_table(pd.DataFrame([{"Rule": f"{r.rule} {r.setting}", "Weeks": PERIODS[r.period], "Demand met": pct(r.demand_met), "Stock": money(r.stock_at_cost), "Model's stock, same demand met": money(r.model_stock_at_cost),
                                         "Extra stock needed": f"{-r.rule_saves:+.1%}"} for r in simple.sort_values(["period", "rule", "setting"], ascending=[False, False, True]).itertuples()]))
    names = ["Base", "Delivery in 1 week", "Delivery in 3 weeks", "Single units", "Cases of 12", "Minimum order of 2 cases", "Demand +20%", "Demand -20%", "Hidden demand"]
    span = lambda r, x: f"{thousands(r[f'{x}_base'])} ({thousands(r[f'{x}_low'])} to {thousands(r[f'{x}_high'])})"
    rows = []
    for n in names:
        a, b = (scen.loc[(n, MODEL, 0.95, p, "all")] for p in PERIODS)
        rows.append({"Scenario": "Normal: 2-week delivery, cases of 6" if n == "Base" else n, "Demand met": f"{pct(a['demand_met'])} / {pct(b['demand_met'])}", "Weeks of stock": f"{a['weeks_of_stock']:.1f} / {b['weeks_of_stock']:.1f}",
                     "Stock at cost": f"{thousands(a['stock_at_cost'])} / {thousands(b['stock_at_cost'])}", "Holding cost a year": span(a, "holding"), "Margin lost a year": span(a, "margin_lost")})
    scenarios = md_table(pd.DataFrame(rows))
    o = offers(sc).set_index(["period", "depth", "lift"])
    v = o.loc["validation"]
    quick, late = (scen.loc[(f"Delivery in {n}", MODEL, 0.95, "validation", "all")] for n in ("1 week", "3 weeks"))
    shock = scen.loc[("Demand +20%", MODEL, 0.95, "validation", "all")]
    share = few[few["top"] == 0.05].set_index("period")
    whole_store = stores[(stores["speed"] == "all") & (stores["rule"] == MODEL) & (stores["dept_id"] == "All departments") & (stores["store_id"] != "All stores")]
    worst = {p: whole_store[(whole_store["period"] == p) & (whole_store["worst_first"] == 1)].iloc[0] for p in PERIODS}
    risky = md_table(pd.DataFrame([{"Product": r.item_id, "Store": r.store_id, "Speed": SPEEDS[r.speed], "Units short": f"{r.units_short:,.0f}", "Weeks short, of 32": int(r.short_weeks), "Margin lost": money(r.margin_lost),
                                    "Suggested action": r.suggested_action} for r in risk.head(10).itertuples()]))
    first = same[(same["scenario"] == "Base") & (same["speed"] == "all") & (same["demand_met"] == 0.97)].set_index(["period", "rule"])["stock_at_cost"]
    busy = -slow[(slow["rule"] == BUSIEST)]["rule_saves"]

    low = pd.read_csv(METRICS / "final_test_without_empty.csv").set_index("version").loc["locked"]
    (report.REPORTS / "stock_simulation.md").write_text(f"""# How much to order, and what better service costs

17 December 2026. **Every result here is simulated.** M5 has no stock, cost or delivery records. The simulation places weekly orders for {int(used['simulated']):,} lines (one product in one store) and treats recorded sales as demand. Costs are placeholders. Use it to compare ordering rules, not as Walmart's real costs.

The rules were written before the first run ([docs/stock_simulation_rules.md](../docs/stock_simulation_rules.md)). One part was changed afterwards. See [What changed after the first run](#what-changed-after-the-first-run).

## The answer

- **Ordering from our forecast needs about {100 * g.loc[("validation", "all"), "stock_saving"]:.0f}% to {100 * g.loc[("test", "all"), "stock_saving"]:.0f}% less stock than ordering from the 4-week average, for the same share of demand met.** That is about {thousands(min(saved.values()))} to {thousands(max(saved.values()))} less money tied up in stock. It holds for fast and slow sellers, in both periods.
- **A {t} service target is the safe choice.** It pays even with the least favourable costs we tested. A 95% target also pays at our middle costs. Going from 98% to 99% earns about nothing or loses money.
- **Slow sellers should use the forecast too.** The best simple minimum-stock rules needed {100 * busy.min():.0f}% to {100 * busy.max():.0f}% more stock for the same service.

## How an order works

Once a week the store looks at what is on the shelf and on its way, and orders up to a target in cases of 6. Delivery takes 2 weeks, so the target has to last 3 weeks.

**Target = forecast for those 3 weeks + safety stock.** Safety stock is extra stock for weeks that sell more than forecast. We size it from how far off each product's own past forecasts were. A 95% target means the stock should be enough in 95 of 100 cases.

Meeting 95% of cases is not the same as meeting 95% of demand. Most shortages are small, so a 95% target met {pct(at.loc[("validation", "all", MODEL, "95%"), "demand_met"])} to {pct(at.loc[("test", "all", MODEL, "95%"), "demand_met"])} of demand.

## Findings

**1. The better forecast turns into less stock, not only a lower error.**

![Demand met against stock](figures/stock_curves.png)

Each line shows one ordering rule with its safety stock turned up. Higher and further left is better. The labels on the blue line are service targets. Weeks 246 to 265. The two dollar scales differ.

{savings}

Here both rules meet the same share of demand, the share the 4-week average meets with a 95% target. The range comes from resampling products 500 times. It covers the luck of which products we have, not other seasons or costs.

With the same 95% *target* the model holds less stock but also meets slightly less demand ({pct(at.loc[("validation", "all", MODEL, "95%"), "demand_met"])} against {pct(at.loc[("validation", "all", AVERAGE, "95%"), "demand_met"])} in weeks 246 to 265). So always compare at the same demand met.

Stock needed to meet 97% of demand:

{level}

*So:* use the forecast for orders. A fixed number of weeks of cover is by far the most expensive way to reach good service.

**2. Each step up in service costs more and earns less.**

![Margin earned and holding cost for each step](figures/stock_cost_of_service.png)

{price}

All products, weeks 246 to 265, middle costs. Does each step pay? The first word is for weeks 246 to 265 and the second for weeks 266 to 277:

{pays}

*So:* {t} is the target our rule picks, because it pays in every case. At middle costs, a 95% target would add {money(step.loc[("validation", "all", "base", 0.95), "net_gain"])} a year after holding costs. **Real margin and holding costs would settle this,** and spoilage is not included, which matters for fresh food.

**3. Simple minimum-stock rules do not beat the forecast for slow sellers.** The best simple rule keeps enough for the busiest 3 weeks of the past.

{slow_table}

*So:* keep one method for all products. If a store cannot use forecasts, the "busiest 3 weeks" rule is a workable backup. The same number of units for every slow product is not: 36 units each still met only {pct(slow[(slow["setting"] == "36 units") & (slow["period"] == "validation")]["demand_met"].iloc[0])} of demand.

**4. Faster delivery saves more stock than the better forecast.** With delivery in 1 week instead of 2, stock falls by {whole(1 - quick["stock_at_cost"] / base("validation")["stock_at_cost"])} and demand met goes from {pct(base("validation")["demand_met"])} to {pct(quick["demand_met"])}. With 3 weeks, stock rises by {whole(late["stock_at_cost"] / base("validation")["stock_at_cost"] - 1)}. *So:* ask suppliers about delivery time before buying more safety stock.

**5. Offers need their own order.**

![Demand met in offer weeks](figures/stock_offers.png)

If nobody orders extra for a 30% to 40% discount, demand met in offer weeks drops to {pct(v.loc[("30% to 40%", "high"), "nothing extra ordered"])} to {pct(v.loc[("30% to 40%", "low"), "nothing extra ordered"])}. Ordering the expected lift in advance brings it back to {pct(v.loc[("30% to 40%", "high"), "extra ordered"])} to {pct(v.loc[("30% to 40%", "low"), "extra ordered"])}. The lift comes from fresh food in China, so it is a scenario and not an M5 result. *So:* send the offer calendar to whoever places orders.

**6. Shortages sit in few products.** {whole(share.loc["validation", "share_of_units_short"])} to {whole(share.loc["test", "share_of_units_short"])} of units short come from 5% of products, and {whole(share.loc["validation", "lines_never_short"])} to {whole(share.loc["test", "lines_never_short"])} of products were never short. {worst["validation"]["store_id"]} had the lowest share of demand met in weeks 246 to 265 ({pct(worst["validation"]["demand_met"])}) and {worst["test"]["store_id"]} in weeks 266 to 277 ({pct(worst["test"]["demand_met"])}). *So:* review a short list each week instead of raising every target.

{risky}

95% target, all 32 scored weeks. The full list of 50 is in `stock_risk_lines.csv`.

## Scenarios

Locked model with a 95% target. Pairs show weeks 246 to 265, then weeks 266 to 277. Costs are for weeks 246 to 265, scaled to a year, with the low and high cost assumptions in brackets.

{scenarios}

- **Demand 20% higher than every forecast, with nobody reacting:** demand met falls to {pct(shock["demand_met"])}. Safety stock takes the first hit but can't replace a corrected forecast.
- **Hidden demand** puts sales back in weeks that look like empty shelves. This is an assumption. It lowers demand met by about {100 * (base("validation")["demand_met"] - scen.loc[("Hidden demand", MODEL, 0.95, "validation", "all"), "demand_met"]):.1f} points, so it does not change the conclusions.

## Does the safety stock cover the low forecast?

The forecast runs {pct(-low['bias_without'])} low when products are on the shelf. Because the safety stock is built from real demand minus forecast, it should add that back. Share of cases in which the target was enough:

{covered}

It came close to its target, and was a little short in weeks 246 to 265, which include Christmas.

## What changed after the first run

With our first safety stock method, the model seemed to need {whole(1 - first[("validation", MODEL + GROUPED)] / first[("validation", AVERAGE + GROUPED)])} to {whole(1 - first[("test", MODEL + GROUPED)] / first[("test", AVERAGE + GROUPED)])} less stock than the 4-week average at 97% of demand met. That was too good to be true. That method grouped products by forecast size, which gave the average huge safety stocks for products that had just paused. We replaced it with each product's own past errors, as PLAN.md had asked from the start. That needs less stock for both forecasts, and it makes the 4-week average a much stronger rival.

The change was made after seeing both periods, so weeks 266 to 277 are not a clean check of it. Both versions are in `stock_curves.csv`.

## Evidence and assumptions

| From data | Assumed |
| --- | --- |
| Weekly sales, prices, forecasts and their errors | Sales equal demand, and a missed sale is lost |
| Size of the lift from offers, from fresh food in China | Delivery time, cases of 6, weekly orders |
| | Margin 30%, holding cost 25% of stock value a year, no spoilage |

- {int(used['too_new']):,} products were too new and {int(used['stopped_selling']):,} had stopped selling by week 241. They were left out. The rest hold {pct(used['share_of_units'])} of units.
- Weeks 242 to 245 are a warm-up and are not scored.
- The 4-week average had up to 52 weeks of past errors and the model had 10 to {276 - 3 - 229 + 1}, which favours the average a little.
- Not tested: limited shelf space, supplier shortages, spoilage, and customers switching to another product.

Queries: [sql/08_stock_kpis.sql](../sql/08_stock_kpis.sql). Numbers: `outputs/metrics/stock_*.csv`. Walkthrough: [notebooks/04_inventory_scenarios.ipynb](../notebooks/04_inventory_scenarios.ipynb).
""", encoding="utf-8")


if __name__ == "__main__":
    main()
