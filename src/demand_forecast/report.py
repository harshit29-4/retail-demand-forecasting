"""Charts and the short results report."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from .config import FIGURES, REPORTS, md_table

INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#b8b8b8"
plt.rcParams.update({"font.size": 10, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.edgecolor": GRID, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.titlelocation": "left", "axes.titlesize": 12,
                     "axes.titleweight": "bold", "legend.frameon": False, "figure.dpi": 100})


def _save(fig, name):
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIGURES / name, dpi=200)
    plt.close(fig)


def baseline_chart(overall: pd.DataFrame, name: str, stores: str):
    d = overall.sort_values("wape", ascending=False)
    fig, ax = plt.subplots(figsize=(8, 3.4))
    best = d["wape"].min()
    ax.barh(d["model"], d["wape"] * 100, height=0.6,
            color=[BLUE if v == best else GRAY for v in d["wape"]])
    for y, v in enumerate(d["wape"] * 100):
        ax.text(v + 1, y, f"{v:.1f}%", va="center", color=INK)
    ax.set_xlabel("WAPE: total error as a share of units sold (lower is better)")
    ax.set_xlim(0, d["wape"].max() * 112)
    ax.tick_params(length=0)
    ax.set_title(f"Forecast error of six simple methods, {stores}")
    _save(fig, name)


def forecast_chart(results: pd.DataFrame, model: str, weeks: pd.Series, examples: list, name: str):
    """Single products are shown as an index (average week = 100), because the M5 data may not be passed on."""
    r = results[results["model"] == model]
    panels = [("All food products", r)] + [
        (f"{i} ({kind} seller)", r[(r["item_id"] == i) & (r["store_id"] == s)]) for i, s, kind in examples]
    fig, axes = plt.subplots(2, 2, figsize=(10, 6))
    for ax, (title, d) in zip(axes.flat, panels):
        t = d.groupby("week")[["actual", "forecast"]].sum()
        single = ax is not axes.flat[0]
        if single:
            t *= 100 / (t["actual"].mean() or 1)
        x = weeks.loc[t.index]
        ax.plot(x, t["actual"], color=INK, lw=2, label="Actual")
        ax.plot(x, t["forecast"], color=BLUE, lw=2, label=f"Forecast ({model})")
        ax.set_ylim(0, max(t.max().max() * 1.15, 1))
        ax.set_title(title if t["actual"].any() else f"{title}, no sales", fontsize=10)
        ax.set_ylabel("Index, average week = 100" if single else "Units per week")
        ax.yaxis.grid(True, color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.xaxis.set_major_locator(matplotlib.dates.MonthLocator())
        ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b %Y"))
        ax.tick_params(axis="x", labelsize=8)
    axes.flat[0].legend(loc="lower left", fontsize=9)
    _save(fig, name)


def policy_chart(policies: pd.DataFrame, name: str, stores: str):
    fig, ax = plt.subplots(figsize=(8, 4.6))
    for policy, color, marker in (("4-week average", BLUE, "o"), ("Fixed rule", ORANGE, "s")):
        d = policies[policies["policy"] == policy].sort_values("weeks_of_stock")
        ax.plot(d["weeks_of_stock"], d["unmet_demand"] * 100, color=color, lw=2, marker=marker, ms=8,
                label="Orders from the 4-week average forecast" if policy == "4-week average"
                else "Fixed rule, never updated")
        for _, p in d.iterrows():
            ax.annotate(p["setting"], (p["weeks_of_stock"], p["unmet_demand"] * 100),
                        xytext=(7, 7), textcoords="offset points", fontsize=8, color=MUTED)
    ax.set_ylim(0, policies["unmet_demand"].max() * 115)
    ax.margins(x=0.15)
    ax.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Average stock held, in weeks of demand")
    ax.set_ylabel("Demand not met (%)")
    ax.set_title(f"Simulated stock against missed demand, {stores}")
    ax.legend(loc="upper right")
    _save(fig, name)


def model_chart(segments: pd.DataFrame, model: str, name: str):
    """Error of the chosen model against the 4-week average, by weeks ahead and by store."""
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), gridspec_kw={"width_ratios": [1, 1.3]}, sharex=True)
    for ax, by, title in zip(axes, ("horizon", "store_id"), ("By weeks ahead", "By store")):
        d = segments[segments["segment"] == by].pivot(index="value", columns="model", values="wape")[["4-week average", model]] * 100
        d = d.iloc[::-1] if by == "horizon" else d.sort_values(model, ascending=False)
        labels = [f"{v} week{'s' if str(v) != '1' else ''}" if by == "horizon" else v for v in d.index]
        ax.hlines(range(len(d)), d[model], d["4-week average"], color=GRAY, lw=2, zorder=1)
        ax.scatter(d["4-week average"], range(len(d)), color=ORANGE, marker="s", s=64, label="4-week average", zorder=2)
        ax.scatter(d[model], range(len(d)), color=BLUE, s=70, label="Machine learning model", zorder=2)
        for y, (_, r) in enumerate(d.iterrows()):
            ax.annotate(f"{r[model]:.1f}", (r[model], y), xytext=(-8, 0), textcoords="offset points", ha="right", va="center", fontsize=9)
            ax.annotate(f"{r['4-week average']:.1f}", (r["4-week average"], y), xytext=(8, 0), textcoords="offset points", va="center", fontsize=9)
        ax.set_yticks(range(len(d)), labels)
        ax.set_ylim(-0.6, len(d) - 0.4)
        ax.set_title(title, fontsize=11)
        ax.tick_params(length=0)
        ax.xaxis.grid(True, color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.set_xlabel("Error (WAPE, %). Lower is better")
    axes[0].set_xlim(30, 51)
    handles, names = axes[0].get_legend_handles_labels()
    fig.legend(handles, names, loc="upper center", bbox_to_anchor=(0.5, 1.07), ncols=2)
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIGURES / name, dpi=200, bbox_inches="tight")
    plt.close(fig)


def comparison_chart(rows: list[tuple], name: str):
    """Error of each method and of the final model on the same forecasts."""
    fig, ax = plt.subplots(figsize=(9, 5.4))
    for y, (label, other, ours) in enumerate(reversed(rows)):
        ax.hlines(y, ours * 100, other * 100, color=GRAY, lw=2, zorder=1)
        ax.scatter(other * 100, y, color=ORANGE, marker="s", s=64, zorder=2, label="The other method" if y == 0 else None)
        ax.scatter(ours * 100, y, color=BLUE, s=70, zorder=2, label="Final model, same forecasts" if y == 0 else None)
        ax.annotate(f"{ours:.1%}", (ours * 100, y), xytext=(-8, 0), textcoords="offset points", ha="right", va="center", fontsize=9)
        ax.annotate(f"{other:.1%}", (other * 100, y), xytext=(8, 0), textcoords="offset points", va="center", fontsize=9)
    ax.set_yticks(range(len(rows)), [r[0] for r in reversed(rows)])
    ax.set_xlim(0, max(r[1] for r in rows) * 112)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.tick_params(length=0)
    ax.xaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Error (WAPE, %). Lower is better")
    ax.legend(loc="lower center", bbox_to_anchor=(0.45, 1.0), ncols=2)
    _save(fig, name)


def level_chart(levels: pd.DataFrame, name: str):
    """Error of the same forecasts added up to each planning level."""
    d = levels.pivot(index="level", columns="period", values="model_wape").loc[levels["level"].drop_duplicates()][::-1] * 100
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for shift, period, color, label in ((0.19, "one week", BLUE, "One week"), (-0.19, "4 weeks", GRAY, "4-week total")):
        y = [i + shift for i in range(len(d))]
        ax.barh(y, d[period], height=0.34, color=color, label=label)
        for yy, v in zip(y, d[period]):
            ax.text(v + 0.5, yy, f"{v:.1f}%", va="center", fontsize=9, color=INK)
    ax.set_yticks(range(len(d)), d.index)
    ax.set_xlim(0, d.max().max() * 1.12)
    ax.tick_params(length=0)
    ax.set_xlabel("Error (WAPE): total miss as a share of units sold")
    ax.set_title("The same forecasts, added up to each planning level")
    ax.legend(loc="lower right")
    _save(fig, name)


def segment_chart(panels: list[tuple], overall: float, name: str):
    """Error of each group, one small chart per way of grouping. The line marks the error over all food."""
    fig, axes = plt.subplots(2, 3, figsize=(11, 6.4), sharex=True)
    for ax, (title, d) in zip(axes.flat, panels):
        d = d[::-1]
        ax.barh(range(len(d)), [v * 100 for _, v in d], height=0.6, color=BLUE)
        for y, (_, v) in enumerate(d):
            ax.text(v * 100 + 1, y, f"{v:.0%}", va="center", fontsize=9, color=INK, bbox=dict(fc="white", ec="none", pad=1))
        ax.axvline(overall * 100, color=MUTED, lw=1, ls="--")
        ax.set_yticks(range(len(d)), [k.replace("$", r"\$") for k, _ in d], fontsize=9)
        ax.set_title(title, fontsize=11)
        ax.tick_params(length=0)
    top = max(v for _, d in panels for _, v in d) * 100
    axes.flat[0].set_xlim(0, top * 1.15)
    for ax in axes[1]:
        ax.set_xlabel(f"Error (WAPE, %). Dashed: all food, {overall:.1%}", fontsize=9)
    _save(fig, name)


def heat_chart(panels: list[tuple], name: str):
    """Error for two groupings at a time. Darker means a larger error."""
    fig, axes = plt.subplots(1, len(panels), figsize=(11, 4.8), gridspec_kw={"width_ratios": [p[1].shape[1] for p in panels]})
    shades = matplotlib.colors.LinearSegmentedColormap.from_list("blues", ["#eaf2fc", BLUE, "#0b3a75"])
    low, high = min(p[1].min().min() for p in panels), max(p[1].max().max() for p in panels)
    for ax, (title, d) in zip(axes, panels):
        ax.imshow(d.to_numpy(), cmap=shades, vmin=low, vmax=high, aspect="auto")
        for y in range(len(d)):
            for x in range(d.shape[1]):
                v = d.iloc[y, x]
                if pd.notna(v):
                    ax.text(x, y, f"{v:.0%}", ha="center", va="center", fontsize=9, color="white" if v > low + 0.45 * (high - low) else INK)
        ax.set_xticks(range(d.shape[1]), d.columns, fontsize=9)
        ax.set_yticks(range(len(d)), d.index, fontsize=9)
        ax.set_xticks([x - 0.5 for x in range(1, d.shape[1])], minor=True)
        ax.set_yticks([y - 0.5 for y in range(1, len(d))], minor=True)
        ax.grid(which="minor", color="white", lw=2)
        ax.tick_params(which="both", length=0)
        ax.spines[:].set_visible(False)
        ax.set_title(title, fontsize=11)
    _save(fig, name)


def share_chart(d: pd.DataFrame, name: str):
    """Share of forecasts against share of the total miss, for each kind of week."""
    d = d[::-1]
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for shift, column, color, label in ((0.19, "share_of_forecasts", GRAY, "Share of forecasts"), (-0.19, "share_of_error", ORANGE, "Share of all missed units")):
        y = [i + shift for i in range(len(d))]
        ax.barh(y, d[column] * 100, height=0.34, color=color, label=label)
        for yy, v in zip(y, d[column] * 100):
            ax.text(v + 0.8, yy, f"{v:.0f}%", va="center", fontsize=9, color=INK)
    ax.set_yticks(range(len(d)), d["label"])
    ax.set_xlim(0, d[["share_of_forecasts", "share_of_error"]].max().max() * 112)
    ax.tick_params(length=0)
    ax.set_xlabel("Percent")
    ax.legend(loc="upper right")
    _save(fig, name)


def pct(x: float) -> str:
    return f"{x:.1%}"


def score_table(scores: pd.DataFrame, key: str, title: str) -> str:
    # Weeks ahead and windows read best in time order. Everything else is best first.
    order = key if key in ("horizon", "origin") else "wape"
    d = scores[[key, "wape", "bias", "mae", "rmse"]].sort_values(order)
    d = d.assign(wape=d["wape"].map(pct), bias=d["bias"].map("{:+.1%}".format),
                 mae=d["mae"].map("{:.2f}".format), rmse=d["rmse"].map("{:.2f}".format))
    d.columns = [title, "WAPE", "Bias", "MAE (units)", "RMSE (units)"]
    return md_table(d)


def policy_table(policies: pd.DataFrame) -> str:
    return md_table(pd.DataFrame({
        "Policy": policies["policy"], "Setting": policies["setting"],
        "Units short": policies["lost_units"].map("{:,.0f}".format),
        "Demand not met": policies["unmet_demand"].map(pct),
        "Weeks without a stockout": policies["weeks_without_stockout"].map(pct),
        "Average stock (weeks of demand)": policies["weeks_of_stock"].map("{:.1f}".format),
        "Holding cost": policies["holding_cost"].map("${:,.0f}".format),
        "Lost margin": policies["lost_margin"].map("${:,.0f}".format)}))


def write(text: str, name: str) -> None:
    (REPORTS / name).write_text(text, encoding="utf-8")
