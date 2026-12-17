"""Phase 13: reports/executive_summary.md and reports/final_report.md, with a web page of each. Every number is read from outputs/metrics/.

python -m demand_forecast.summary
"""
import matplotlib
import matplotlib.pyplot as plt
import pandas as pd

from . import report, web
from .config import METRICS, REPORTS, md_table
from .report import BLUE, GRAY, GRID, INK, MUTED, ORANGE
from .stock import AVERAGE, MODEL

RED = "#ec4647"
pct, whole, signed = "{:.1%}".format, "{:.0%}".format, "{:+.1%}".format
units, money = "{:,.0f}".format, "${:,.0f}".format
thousands = lambda v: f"${v / 1000:,.0f}k"
millions = lambda v: f"${v / 1e6:,.1f} million"
TABLES = ["kpi_growth", "kpi_growth_sources", "kpi_price_and_volume", "kpi_forecast_levels", "kpi_attention", "kpi_years", "kpi_checks", "final_test_levels", "final_test_scorecard", "final_test_four_weeks",
          "final_test_range", "final_test_largest_misses", "final_test_without_empty", "stock_saving_range", "stock_curves", "stock_cost_of_service", "stock_concentration", "stock_scenarios", "stock_slow_rules",
          "stock_risk_lines", "patterns_snap", "patterns_events", "fresh_stockout_exposure"]


def read() -> dict[str, pd.DataFrame]:
    return {n: pd.read_csv(METRICS / f"{n}.csv") for n in TABLES}


def must(true: bool, claim: str) -> None:
    """The wording rests on these facts. If new numbers break one, the sentence has to be rewritten by hand."""
    if not true:
        raise SystemExit(f"No longer true, rewrite the text: {claim}")


def facts(t: dict[str, pd.DataFrame]) -> dict:
    """The numbers both documents share, in one place so that they cannot differ."""
    g = t["kpi_growth"]
    food, store = g[g["level"] == "All food"].iloc[0], g[g["level"] == "Store"].set_index("store_id")
    dept = g[g["level"] == "Department"].set_index("dept_id")
    both = g[g["level"] == "Store and department"].set_index(["store_id", "dept_id"])
    change = (store["units"] - store["units_last_year"]).sort_values(ascending=False)
    rest = store.drop("CA_2")[["units", "units_last_year"]].sum()
    src = t["kpi_growth_sources"]
    src = src[(src["dept_id"] == "All departments") & (src["speed"] == "all")].set_index(["store_id", "source"])
    levels = t["final_test_levels"].set_index(["level", "speed", "version"])
    gain = t["stock_saving_range"].set_index(["period", "speed"])
    curve = t["stock_curves"].set_index(["period", "speed", "rule", "setting"])
    steps = t["stock_cost_of_service"]
    steps = steps[steps["rule"] == MODEL].set_index(["period", "speed", "costs", "to_target"])
    saved = [gain.loc[(p, "all"), "stock_saving"] * curve.loc[(p, "all", AVERAGE, "95%"), "stock_at_cost"] for p in ("validation", "test")]
    flags = t["kpi_attention"]
    per_store = flags.groupby("store_id")["flags"].agg(["sum", "min"])
    first = per_store[per_store["min"] > 0].sort_values("sum", ascending=False).index.tolist()
    steady = src.loc[("All stores", "4. Sold steadily in both years"), "change"]
    f = {"food": food, "store": store, "dept": dept, "both": both, "change": change, "rest_growth": rest["units"] / rest["units_last_year"] - 1, "src": src, "levels": levels, "gain": gain, "curve": curve,
         "steps": steps, "saved": saved, "flags": flags, "steady_share": steady / change.sum(), "ca2_share": change["CA_2"] / change.sum(),
         "wi_share": store.loc[store["state_id"] == "WI"].pipe(lambda d: (d["units"] - d["units_last_year"]).sum()) / change.sum(),
         "one": lambda level, version, speed="all", what="wape": levels.loc[(level, speed, version), what]}
    must(first == ["WI_2", "CA_2"], "WI_2 and CA_2 are the stores with every department past a limit")
    must(change.index[0] == "CA_2" and f["ca2_share"] > 0.5, "CA_2 brought more than half of the growth")
    must(f["steady_share"] < 0.5, "most growth did not come from steady sellers")
    must((change.drop(["CA_2", "WI_1", "WI_2", "WI_3"]).sum() < 0) and change[change < 0].index.tolist() == ["TX_1", "CA_1", "CA_3"], "the other 6 stores together fell, and CA_1, CA_3 and TX_1 fell")
    must(bool((gain["low"] > 0).all()), "the model saves stock in every period and speed group")
    must(bool(steps.loc[(["validation", "test"], ["high", "low"], ["base", "worst"], 0.9), "pays"].all()), "a 90% target pays in every case")
    must(bool(steps.loc[(["validation", "test"], "all", "base", 0.95), "pays"].all()), "a 95% target pays at middle costs")
    return f


# Charts
def growth_chart(f: dict) -> None:
    weekly = pd.read_csv(METRICS / "kpi_weekly.csv", usecols=["week", "week_start", "units"]).groupby(["week", "week_start"], as_index=False)["units"].sum()
    dates, last = pd.to_datetime(weekly["week_start"]), weekly["week"].max()
    this, before = weekly[weekly["week"] > last - 52], weekly[weekly["week"].between(last - 103, last - 52)]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4), gridspec_kw={"width_ratios": [1.45, 1]})
    x = dates[this.index]
    axes[0].plot(x, before["units"] / 1000, color=GRAY, lw=2, label="Last year")
    axes[0].plot(x, this["units"] / 1000, color=BLUE, lw=2.4, label="This year")
    axes[0].set_ylim(0)
    axes[0].set_ylabel("Thousand units a week")
    axes[0].set_title("All food, this year against last year", fontsize=11)
    axes[0].xaxis.set_major_locator(matplotlib.dates.MonthLocator(interval=2))
    axes[0].xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b %Y"))
    axes[0].legend(loc="lower left")
    axes[0].yaxis.grid(True, color=GRID, lw=0.8)
    d = f["change"][::-1] / 1000
    axes[1].barh(d.index, d, height=0.6, color=[BLUE if v > 0 else RED for v in d])
    for y, v in enumerate(d):
        axes[1].text(v + (6 if v > 0 else -6), y, f"{v:+.0f}", va="center", ha="left" if v > 0 else "right", fontsize=9)
    axes[1].axvline(0, color=MUTED, lw=0.8)
    axes[1].set_xlim(d.min() - 70, d.max() + 60)
    axes[1].set_xlabel("Change in units on last year, thousands")
    axes[1].set_title("By store", fontsize=11)
    for ax in axes:
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
    report._save(fig, "final_growth.png")


def forecast_chart() -> None:
    """Department level first, then a good, a typical and a poor product, with the range, price changes and holidays."""
    every, picked, events = (pd.read_csv(METRICS / f"kpi_{n}.csv") for n in ("forecast", "forecast_examples", "events"))
    total = every.groupby("week")[["sold", "model"]].sum().reset_index()
    start = picked.drop_duplicates("week").set_index("week")["week_start"].pipe(pd.to_datetime)
    fig, axes = plt.subplots(2, 2, figsize=(11, 6.6))
    panels = [("All food, 10 stores (thousand units)", total.assign(sold=total["sold"] / 1000, model=total["model"] / 1000))]
    panels += [(f"{name}: {d['item_id'].iloc[0]} in {d['store_id'].iloc[0]}, {d['error'].iloc[0]:.0%} error", d) for name, d in picked.groupby("example", sort=False)]
    for ax, (title, d) in zip(axes.flat, panels):
        d = d[d["week"] >= every["week"].min()]
        if "low" in d:      # an index, because the data's rules do not allow passing on sales of single products
            columns = ["sold", "model", "low", "high"]
            d = d.assign(**(d[columns] / d["sold"].mean() * 100))
            ax.set_ylabel("Index, usual week = 100")
        x = start.loc[d["week"]]
        if "low" in d:
            ax.fill_between(x, d["low"], d["high"], color=BLUE, alpha=0.15, lw=0, label="Likely range (meant to hold 80%)")
            moved = d[d["price_moved"]]
            ax.scatter(start.loc[moved["week"]], [0] * len(moved), marker="^", color=ORANGE, s=55, zorder=4, clip_on=False, label="Price changed")
        ax.plot(x, d["sold"], color=INK, lw=1.8, label="Sold")
        ax.plot(x, d["model"], color=BLUE, lw=2, label="Forecast")
        ax.set_ylim(0, d[[c for c in ("sold", "model", "high") if c in d]].max().max() * 1.22)
        ax.axvline(start.loc[266], color=MUTED, lw=1, ls=(0, (5, 3)), label="Final test starts")
        if "low" not in d:
            for name in ("Thanksgiving", "Christmas", "Easter"):
                week = events.loc[events["events"].str.match(rf"{name}\b"), "week"].iloc[0]
                under = d.loc[d["week"] == week, ["sold", "model"]].min(axis=1).iloc[0]
                ax.annotate(name, (start.loc[week], under - 4), xytext=(0, -46 if name == "Christmas" else -28), textcoords="offset points", ha="center", fontsize=8.5, color=MUTED, arrowprops={"arrowstyle": "-", "color": GRAY})
        ax.set_title(title, fontsize=10.5)
        ax.yaxis.grid(True, color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
        ax.xaxis.set_major_locator(matplotlib.dates.MonthLocator(interval=2))
        ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b %Y"))
    axes[0, 0].set_ylabel("Units a week")
    named = {n: h for ax in axes.flat for h, n in zip(*ax.get_legend_handles_labels())}
    fig.legend(named.values(), named.keys(), loc="upper center", bbox_to_anchor=(0.5, 1.05), ncols=5, fontsize=9)
    fig.tight_layout()
    fig.savefig(report.FIGURES / "final_forecast_examples.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


# Texts
def executive(t: dict[str, pd.DataFrame], f: dict) -> str:
    food, one, gain, flags = f["food"], f["one"], f["gain"], f["flags"].set_index(["store_id", "dept_id"])
    g = lambda p, c: gain.loc[(p, "all"), c]
    table = md_table(pd.DataFrame([
        ("Sales value, last 52 weeks", millions(food["value"]), f"{signed(food['value_growth'])} on the year before"),
        ("Units sold", f"{food['units'] / 1e6:.2f} million", f"{signed(food['units_growth'])} on the year before"),
        ("Forecast error, one product in one store in one week", pct(one("One product in one store", "locked")), f"{pct(one('One product in one store', 'average'))} with a 4-week average"),
        ("Forecast error, one department in one store in one week", pct(one("One department in one store", "locked")), f"{pct(one('One department in one store', 'average'))} with a 4-week average"),
        ("Stock needed for the same demand met (simulated)", f"{whole(g('validation', 'stock_saving'))} to {whole(g('test', 'stock_saving'))} less", "than ordering from a 4-week average"),
    ], columns=["Measure", "Result", "Compared with"]))
    return f"""# Order from the forecast, aim for 90% service, and look at WI_2 and CA_2 first

Executive summary, 17 December 2026. Food sales in 10 Walmart stores, from the public M5 data up to 20 May 2016.

## The answer

**Ordering from our weekly forecast needs about {100 * g('validation', 'stock_saving'):.0f}% to {100 * g('test', 'stock_saving'):.0f}% less stock than ordering from a 4-week average, with the same share of demand met.** That is about {thousands(min(f['saved']))} to {thousands(max(f['saved']))} less money tied up in stock, measured with a 95% service target for the 4-week average. This part is simulated, because the data has no stock records, and costs are our assumptions.

{table}

## What happened to sales

Units grew {pct(food['units_growth'])} in the last 52 weeks, but the growth is narrow. **One store, CA_2, brought {whole(f['ca2_share'])} of it.** Without CA_2, growth was {pct(f['rest_growth'])}. Most of the gain came from new products and products with long gaps in their sales. Only {whole(f['steady_share'])} came from products that sold steadily in both years. CA_2 jumped in June 2015, so that gain will not repeat in the next year-on-year comparison.

## What to do

| Who | Action | Why |
| --- | --- | --- |
| Replenishment planner | Place weekly orders from the forecast plus safety stock, for fast and slow sellers | Less stock for the same service in both periods tested |
| Operations lead | Start with a 90% service target. Move to 95% once real margin and holding costs confirm it | 90% paid under every cost we tested. 95% adds {thousands(f['steps'].loc[('test', 'all', 'base', 0.95), 'net_gain'])} to {thousands(f['steps'].loc[('validation', 'all', 'base', 0.95), 'net_gain'])} a year at our middle costs |
| Category manager | Check WI_2 and CA_2 first | Every department there is past a limit. In WI_2 FOODS_1 the forecast runs {pct(-flags.loc[('WI_2', 'FOODS_1'), 'bias'])} low. For CA_2 as a whole, the simple average still beats the forecast |
| Buyers | Send planners a weekly list of products being paused, brought back or put on offer | Paused and returning products caused {(t['final_test_largest_misses']['what_happened'].str.contains('Came back|Stopped')).sum()} of the 20 largest misses |

## What to keep in mind

- **Sales are not demand.** An empty shelf looks like zero demand in this data.
- **The safety stock method was changed after we saw first results**, so no weeks are a fully clean check of the stock saving.
- The {pct(one('One department in one store', 'locked'))} department error belongs to the model we kept after the final test. The version picked before it scored {pct(one('One department in one store', 'matched'))}.
- Spoilage is not included, which matters for fresh food.

More: [final report](final_report.md), [dashboard](../README.md#the-dashboard).
"""


def full(t: dict[str, pd.DataFrame], f: dict) -> str:
    food, one, gain, curve, steps, both = f["food"], f["one"], f["gain"], f["curve"], f["steps"], f["both"]
    g = lambda p, c, s="all": gain.loc[(p, s), c]
    src = f["src"].loc["All stores"]
    split = t["kpi_price_and_volume"].set_index("store_id").loc["All stores"]
    snap = t["patterns_snap"].query("goods == 'food' and method == 'adjusted'").set_index("state")["effect"]
    event = t["patterns_events"].set_index(["event", "when"])["adjusted"]
    four = t["final_test_four_weeks"].set_index(["level", "speed", "version"])["wape"]
    score = t["final_test_scorecard"].query("level == 'One store'").set_index("store_id")
    few = t["stock_concentration"].query("top == 0.05").set_index("period")
    scen = t["stock_scenarios"].query("rule == @MODEL and speed == 'all' and service_target == 0.95").set_index(["scenario", "period"])
    base, quick, late = (scen.loc[(n, "validation")] for n in ("Base", "Delivery in 1 week", "Delivery in 3 weeks"))
    slow = -t["stock_slow_rules"].query("rule == 'Busiest 3 weeks'")["rule_saves"]
    risk, flags = t["stock_risk_lines"], f["flags"]
    fresh = t["fresh_stockout_exposure"]
    years = t["kpi_years"].query("store_id == 'All stores'")
    inside = t["final_test_range"].query("grouping == 'all'")["inside"].iloc[0]
    empty = t["final_test_without_empty"].set_index("version").loc["locked"]
    misses = t["final_test_largest_misses"]["what_happened"]
    must(score.loc["CA_2", "locked_wape"] > score.loc["CA_2", "average_wape"] and (score.drop("CA_2")["locked_wape"] <= score.drop("CA_2")["average_wape"] + 0.0005).all(), "CA_2 is the only store where the average wins")
    must(snap["WI"] > snap["TX"] > snap["CA"], "SNAP is strongest in Wisconsin")

    growth = md_table(pd.DataFrame([{"Store": s, "Units this year": units(r.units), "Units on last year": signed(r.units_growth), "Sales value": money(r.value), "Value on last year": signed(r.value_growth),
                                     "Share of sales": pct(r.share_of_value), "Weeks with no sales": f"{pct(r.weeks_without_sales)} (was {pct(r.weeks_without_sales_last_year)})"}
                                    for s, r in f["store"].loc[f["change"].index].iterrows()]))
    departments = md_table(pd.DataFrame([{"Department": d, "Units on last year": signed(r.units_growth), "Sales value": money(r.value), "Value on last year": signed(r.value_growth), "Share of sales": pct(r.share_of_value)}
                                         for d, r in f["dept"].iterrows()]))
    sources = md_table(pd.DataFrame([{"Group": n[3:], "Product-store lines": units(r.lines), "Change in units": f"{r.change:+,.0f}", "Share of the change": whole(r.change / src["change"].sum())} for n, r in src.iterrows()]))
    errors = md_table(pd.DataFrame([{"Level, one week": name, "4-week average": pct(one(name, "average")), "Forecast": pct(one(name, "locked")), "Version picked before the test": pct(one(name, "matched"))}
                                    for name in ("One product in one store", "One department in one store", "One store")]
                                   + [{"Level, one week": f"One product in one store, {label}", "4-week average": pct(one("One product in one store", "average", s)), "Forecast": pct(one("One product in one store", "locked", s)),
                                       "Version picked before the test": pct(one("One product in one store", "matched", s))} for s, label in (("high", "fast sellers"), ("low", "slow sellers"))]))
    saving = md_table(pd.DataFrame([{"Weeks": w, "Products": label, "Demand met by both": pct(g(p, "demand_met", s)), "Less stock with the forecast": pct(g(p, "stock_saving", s)), "Likely range": f"{pct(g(p, 'low', s))} to {pct(g(p, 'high', s))}"}
                                    for p, w in (("validation", "246 to 265"), ("test", "266 to 277")) for s, label in (("all", "All"), ("high", "Fast sellers"), ("low", "Slow sellers"))]))
    mark = lambda text, over: f"**{text}**" if over else text
    attention = md_table(pd.DataFrame([{"Store": r.store_id, "Department": r.dept_id, "Sales a year": money(r.value), "Units on last year": mark(signed(r.units_growth), r.sales_falling), "Forecast error": mark(pct(r.forecast_error), r.error_high),
                                        "Forecast bias": mark(signed(r.bias), r.bias_high), "Demand met (simulated)": mark(pct(r.demand_met), r.often_short), "Limits passed": r.flags}
                                       for r in flags[flags["flags"] > 0].itertuples()]))
    risky = md_table(pd.DataFrame([{"Product": r.item_id, "Store": r.store_id, "Units short": units(r.units_short), "Weeks short, of 32": int(r.short_weeks), "Margin lost": money(r.margin_lost), "Suggested action": r.suggested_action}
                                   for r in risk.head(10).itertuples()]))
    often = int((risk["short_weeks"] >= 4).sum())
    return f"""# Retail demand forecasting: final report

17 December 2026. Food sales in 10 Walmart stores in California, Texas and Wisconsin, from the public M5 data (29 January 2011 to 20 May 2016). The one-page version is the [executive summary](executive_summary.md). The [dashboard](../README.md#the-dashboard) shows the same numbers by state, store, department and sales speed.

## 1. The question and the answer

Each week a store decides how much of every product to order. Too little leaves empty shelves. Too much ties up money. **How should these 10 stores order, and where should managers look first?**

- **Order from the weekly forecast.** For the same share of demand met, it needs about {100 * g('validation', 'stock_saving'):.0f}% to {100 * g('test', 'stock_saving'):.0f}% less stock than ordering from a 4-week average. This is simulated, with a 95% service target for the 4-week average.
- **Aim for a 90% service target first.** It paid under every cost we tested. Going to 95% also pays at our middle costs, so check real costs before deciding.
- **Look at WI_2 and CA_2 first.** They are the only stores where every department is past at least one of our limits.

## 2. What happened to sales

![Units sold a week and change by store](figures/final_growth.png)

A year here is 52 full weeks, ending 20 May 2016. Sales value was {money(food['value'])}, up {pct(food['value_growth'])}. Units were {units(food['units'])}, up {pct(food['units_growth'])}. In the year before, units had fallen {pct(-years.set_index('years_back').loc[1, 'units_growth'])}.

{growth}

- **CA_2 brought {whole(f['ca2_share'])} of the extra units and the 3 Wisconsin stores {whole(f['wi_share'])}.** The two add up to more than 100% because the other 6 stores together sold slightly less. CA_1, CA_3 and TX_1 fell.
- **FOODS_2 grew fastest, FOODS_3 is still the largest.**

{departments}

## 3. Why sales changed

**Most growth came from new products and products with long gaps, not from steady sellers.** Each product in each store sits in one group. A long gap is 13 or more weeks without a sale, in either year.

{sources}

- Products had fewer weeks with no sales: {pct(food['weeks_without_sales'])} of product-weeks against {pct(food['weeks_without_sales_last_year'])}. The data does not say whether stock, range or demand caused that.
- **Prices explain little.** Of the {money(food['value'] - food['value_last_year'])} in extra sales value, {money(split['from_prices'])} came from different prices and the rest from quantities and new products. Prices moved in only {pct(food['weeks_with_price_change'])} of product-weeks.
- **CA_2 changed, not only grew.** It jumped in June 2015, and FOODS_2 there sold {units(both.loc[('CA_2', 'FOODS_2'), 'units'])} units against {units(both.loc[('CA_2', 'FOODS_2'), 'units_last_year'])}. The data does not say why. A refit or extension is a guess.

**The calendar moves sales in ways a planner can use.** These come from weeks 1 to 241 and are patterns, not proof of cause.

- Days when food assistance (SNAP) is paid go with {whole(snap['CA'])} more food sales in California, {whole(snap['TX'])} in Texas and {whole(snap['WI'])} in Wisconsin.
- Christmas week is {whole(-event[('Christmas', 'event week')])} lower than a normal week. The week before Christmas is {whole(event[('Christmas', 'week before')])} higher, and the week before Easter {whole(event[('Easter', 'week before')])} higher.

![Extra food sales on SNAP days](figures/patterns_snap.png)

## 4. What will sell next

The forecast gives units for each product, store and week, 1 to 4 weeks ahead. It was tested once on 12 weeks that had not been used before. **Error** is the total miss as a share of units sold.

{errors}

![Actual sales against forecast](figures/final_forecast_examples.png)

The three products are fast sellers picked by rule, at the 10th, 50th and 90th percentile of error in the final test. Weeks at zero, as in the poor example, may be empty shelves. The data does not say.

**Use it for** weekly orders, and for weekly department and store totals outside CA_2. **Check it by hand for:**

- **CA_2.** The simple average had {pct(score.loc['CA_2', 'average_wape'])} error for the whole store, against {pct(score.loc['CA_2', 'locked_wape'])} for the forecast. It is the only store where the average won.
- **Products being paused or brought back.** They caused {misses.str.contains('Came back|Stopped').sum()} of the 20 largest misses. Sales history gives little warning.
- **4-week totals of a store.** There the simple average was closer: {pct(four[('One store', 'all', 'average')])} error against {pct(four[('One store', 'all', 'locked')])}.

**How a product sells matters more than its department.** Slow, irregular and falling products are hardest to forecast. This chart is from the earlier weeks 242 to 265, where error was higher overall.

![Forecast error by group of products](figures/error_segments.png)

The forecast runs a little low: {pct(-one('One product in one store', 'locked', what='bias'))} overall, and {pct(-empty['bias_without'])} in weeks when products seem to be on the shelf. The likely range held {pct(inside)} of results and was meant to hold 75% to 85%, so it is too wide.

## 5. What to order

**Everything in this section is simulated.** M5 has no stock, delivery or cost records. Orders are placed weekly in cases of 6 and arrive after 2 weeks. Safety stock is extra stock for weeks that sell more than forecast.

![Demand met against stock held](figures/stock_curves.png)

{saving}

- **Each step up in service costs more and earns less.** Going from 90% to 95% leaves {money(steps.loc[('validation', 'all', 'base', 0.95), 'net_gain'])} a year after holding costs at middle costs in weeks 246 to 265, and {money(steps.loc[('test', 'all', 'base', 0.95), 'net_gain'])} in weeks 266 to 277. With the least favourable costs it can lose money.
- **A 95% target is not 95% of demand met.** It met {pct(curve.loc[('validation', 'all', MODEL, '95%'), 'demand_met'])} to {pct(curve.loc[('test', 'all', MODEL, '95%'), 'demand_met'])}, because most shortages are small.
- **Faster delivery saves more than a better forecast.** With delivery in 1 week, stock falls {whole(1 - quick['stock_at_cost'] / base['stock_at_cost'])}. With 3 weeks, it rises {whole(late['stock_at_cost'] / base['stock_at_cost'] - 1)}.
- **Shortages sit in few products.** {whole(few['share_of_units_short'].min())} to {whole(few['share_of_units_short'].max())} of units short come from 5% of products.

## 6. Where to look first

Four checks per department, with limits set before we saw the table: units down more than 5%, forecast error above 10%, bias beyond 5% either way, and demand met more than half a point under the {pct(flags['demand_met_all_food'].iloc[0])} of all food. Bold means past the limit. {len(flags) - int((flags['flags'] > 0).sum())} of the {len(flags)} departments pass all four and are not shown.

{attention}

The products that lose the most margin, at a 95% target over all 32 scored weeks:

{risky}

The [dashboard](../README.md#the-dashboard) lists 50. {often} of them were short in 4 or more weeks, so their target should go up. The other {len(risk) - often} were short in 1 to 3 weeks, which looks like a one-off jump.

## 7. What to do, by product group

| Group | Action | Reason |
| --- | --- | --- |
| Fast sellers | Order from the forecast, 90% target, then test 95% | {pct(g('validation', 'stock_saving', 'high'))} to {pct(g('test', 'stock_saving', 'high'))} less stock than the simple average |
| Slow sellers | Same method. Do not switch to a fixed minimum | The best simple minimum rule needed {whole(slow.min())} to {whole(slow.max())} more stock |
| Products short in 4 or more weeks | Raise their own target | Few products cause most shortages, so raising every target is wasteful |
| Products paused or coming back | Overrule the forecast with the buyer's plan | They caused most of the largest misses |
| Products going on offer | Order the expected lift in advance | Without it, the simulation ran short in offer weeks. The lift comes from fresh food in China, so test it here |
| All of CA_2 | Compare with the simple average before ordering | The average was closer for the whole store |
| All of WI_2 | Review safety stock, starting with FOODS_1 | Forecasts run low and demand met is among the lowest |

## 8. Evidence and assumptions

| From the data | Assumed by us |
| --- | --- |
| Units, prices, growth and calendar patterns | Sales equal demand, and a missed sale is lost |
| Forecast error, on weeks used once | Delivery in 2 weeks, weekly orders, cases of 6 |
| Which products and weeks the forecast missed | Margin 30% of price (20% to 40% tested) |
| Lift from offers, but from another retailer | Holding cost 25% of stock value a year (15% to 35% tested), no spoilage |

## 9. What did not work, and limits

- **Matching totals.** We picked this extra step before the final test, and it made department and store error slightly worse. We dropped it after seeing the test. When quoting {pct(one('One department in one store', 'locked'))} and {pct(one('One store', 'locked'))}, say that the version picked in advance scored {pct(one('One department in one store', 'matched'))} and {pct(one('One store', 'matched'))}.
- **The first safety stock method.** It made the forecast look far better than it is, so we replaced it after seeing the results. The stock saving therefore has no fully clean check.
- **An error under 10% for one product in one store.** No method we know of gets there. On average it holds for departments and stores, but {int(flags['error_high'].sum())} of the {len(flags)} store departments are above 10%.
- **Sales are not demand.** In a second dataset that does record stock, {whole(fresh_share(fresh).min())} to {whole(fresh_share(fresh).max())} of demand was never sold because shelves were empty. That is fresh food in China, not a Walmart figure.
- The final test covers 12 spring weeks. It says nothing about Christmas.
- The data ends in May 2016. Use the method today, not the numbers.

## 10. How to check this

- KPI queries: [sql/05_kpis.sql](../sql/05_kpis.sql). Definitions and owners: [docs/kpi_definitions.md](../docs/kpi_definitions.md).
- {len(t['kpi_checks'])} checks compare the KPI tables with raw daily sales and with earlier results. All pass (`outputs/metrics/kpi_checks.csv`).
- Every result here is read from `outputs/metrics/` by `src/demand_forecast/summary.py`.
- Detail: [sales patterns](sales_patterns.md), [final test](final_test.md), [error analysis](error_analysis.md), [stock simulation](stock_simulation.md), [promotions and stockouts](promotions_and_stockouts.md).

Data: M5 Forecasting Accuracy ([Zenodo](https://zenodo.org/records/12636070)), from the Kaggle competition, used for non-commercial learning. FreshRetailNet-50K by Dingdong-Inc ([Hugging Face](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K)), CC BY 4.0.
"""


def fresh_share(t: pd.DataFrame) -> pd.Series:
    """Share of demand not met in the fresh food data: low, middle and high estimate."""
    return t[[c for c in t if c.startswith("unmet")]].iloc[0]


def main() -> None:
    t = read()
    f = facts(t)
    growth_chart(f), forecast_chart()
    for name, text in (("executive_summary", executive(t, f)), ("final_report", full(t, f))):
        (REPORTS / f"{name}.md").write_text(text, encoding="utf-8")
        web.write(REPORTS / f"{name}.md")
        print(f"reports/{name}.md and .html: {len(text.split()):,} words")


if __name__ == "__main__":
    main()
