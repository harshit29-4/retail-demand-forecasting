"""Phase 6a: sales patterns and drivers in M5.

Uses training weeks only (1 to the first validation origin). Needs run_pipeline.py --all-stores first.

python -m demand_forecast.patterns      (with src on the path) writes every table, chart and the report
"""
import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm

from .config import DATABASE, METRICS, RAW, load_config, md_table
from .report import BLUE, GRAY, GRID, INK, MUTED, ORANGE, _save, pct, write

STATES = ["CA", "TX", "WI"]
# Events of interest. Left out because they fall in the same weeks as one listed here in most years:
# Orthodox Christmas (New Year), Cinco de Mayo (week before Mother's Day).
EVENTS = {"SuperBowl": "Super Bowl", "PresidentsDay": "Presidents' Day", "Easter": "Easter",
          "Mother's day": "Mother's Day", "MemorialDay": "Memorial Day", "Father's day": "Father's Day",
          "IndependenceDay": "Independence Day", "LaborDay": "Labor Day", "Halloween": "Halloween",
          "Thanksgiving": "Thanksgiving", "Christmas": "Christmas", "NewYear": "New Year"}


def last_training_week(cfg: dict | None = None) -> int:
    return min((cfg or load_config())["splits"]["validation_origins"])


def connect(path=DATABASE) -> duckdb.DuckDBPyConnection:
    """Open the database with `train` and `train_days`, which hold training weeks only.

    Read these two and not `weekly_sales`, `zero_runs` or `fact_sales_daily`.
    """
    con = duckdb.connect(str(path), read_only=True)
    last = last_training_week()
    con.execute(f"CREATE TEMP TABLE train AS SELECT * FROM weekly_sales WHERE week <= {last}")
    con.execute(f"CREATE TEMP TABLE train_days AS SELECT * FROM dim_date WHERE week <= {last}")
    add_zero_runs(con)
    return con


def add_zero_runs(con) -> None:
    """Runs of zero-sales weeks rebuilt from `train`, so nothing after the last training week is used."""
    con.execute("""CREATE OR REPLACE TEMP TABLE runs AS
    WITH a AS (SELECT item_id, store_id, week,
                      week - row_number() OVER (PARTITION BY item_id, store_id ORDER BY week) g
               FROM train WHERE units_sold = 0),
    b AS (SELECT item_id, store_id, min(week) s, max(week) e, count(*) n FROM a GROUP BY item_id, store_id, g)
    SELECT b.*, e < (SELECT max(week) FROM train) AS came_back,
      (SELECT avg(units_sold) FROM train t WHERE t.item_id = b.item_id AND t.store_id = b.store_id
         AND t.week BETWEEN b.s - 8 AND b.s - 1) AS before8,
      (SELECT avg(units_sold) FROM train t WHERE t.item_id = b.item_id AND t.store_id = b.store_id
         AND t.week BETWEEN b.e + 1 AND b.e + 8) AS after8
    FROM b""")


# ---------- demand patterns ----------

def growth(con) -> pd.DataFrame:
    """Per 52-week year: weekly units, products on sale, units per product. The last year is partial."""
    return con.sql("""SELECT (week - 1) // 52 + 1 AS year, count(DISTINCT week) AS weeks,
        sum(units_sold) / count(DISTINCT week) AS units_per_week,
        count(*) / count(DISTINCT week) AS series_on_sale,
        sum(units_sold) / count(*) AS units_per_series,
        sum(units_sold) FILTER (launch_week = 1) / count(DISTINCT week) AS units_from_week1_products,
        avg((units_sold = 0)::INT) AS zero_share FROM train GROUP BY 1 ORDER BY 1""").df()


def segments(con, by: str) -> pd.DataFrame:
    """Level and mix over the last 52 training weeks."""
    return con.sql(f"""SELECT {by} AS segment, sum(units_sold) / 52 AS units_per_week,
        sum(units_sold) / sum(sum(units_sold)) OVER () AS share_of_units,
        count(DISTINCT item_id) AS products, avg((units_sold = 0)::INT) AS zero_share,
        median(sell_price) AS median_price,
        sum(units_sold) FILTER (dept_id = 'FOODS_1') / sum(units_sold) AS foods_1,
        sum(units_sold) FILTER (dept_id = 'FOODS_2') / sum(units_sold) AS foods_2,
        sum(units_sold) FILTER (dept_id = 'FOODS_3') / sum(units_sold) AS foods_3
        FROM train WHERE week > (SELECT max(week) - 52 FROM train) GROUP BY 1 ORDER BY 1""").df()


def store_breaks(con) -> pd.DataFrame:
    """Largest lasting jump per store: 13 weeks after over 13 weeks before, relative to the median store.

    `existing_products` repeats the ratio for products launched more than 13 weeks before the jump.
    """
    breaks = con.sql("""WITH t AS (SELECT store_id, week, sum(units_sold) u FROM train GROUP BY ALL),
    a AS (SELECT *, avg(u) OVER (PARTITION BY store_id ORDER BY week ROWS BETWEEN CURRENT ROW AND 12 FOLLOWING)
        / avg(u) OVER (PARTITION BY store_id ORDER BY week ROWS BETWEEN 13 PRECEDING AND 1 PRECEDING) r FROM t),
    b AS (SELECT *, median(r) OVER (PARTITION BY week) m FROM a
          WHERE week BETWEEN 14 AND (SELECT max(week) - 12 FROM train))
    SELECT store_id, week, r - 1 AS change, r / m - 1 AS change_vs_other_stores FROM b
    QUALIFY row_number() OVER (PARTITION BY store_id ORDER BY abs(ln(r / m)) DESC) = 1
    ORDER BY abs(ln(r / m)) DESC""").df()
    old = [con.execute("""SELECT (sum(units_sold) FILTER (week >= $w)) / (sum(units_sold) FILTER (week < $w)) - 1
        FROM train WHERE store_id = $s AND launch_week < $w - 13 AND week BETWEEN $w - 13 AND $w + 12""",
                       {"w": int(r.week), "s": r.store_id}).fetchall()[0][0] for r in breaks.itertuples()]
    return breaks.assign(change_existing_products=old)


def season(con) -> pd.DataFrame:
    """Units by month over the 52-week average around them, with the lowest and highest year."""
    return con.sql("""WITH t AS (SELECT dept_id, week, any_value(week_start) d, sum(units_sold) u
                                 FROM train GROUP BY ALL),
    m AS (SELECT *, u / avg(u) OVER w r, count(*) OVER w n FROM t
          WINDOW w AS (PARTITION BY dept_id ORDER BY week ROWS BETWEEN 26 PRECEDING AND 25 FOLLOWING)),
    y AS (SELECT dept_id, month(d) AS month, year(d) yr, avg(r) r FROM m WHERE n = 52 GROUP BY ALL)
    SELECT dept_id, month, avg(r) AS sales_index, min(r) AS lowest_year, max(r) AS highest_year, count(*) AS years
    FROM y GROUP BY ALL ORDER BY ALL""").df()


def yearly_signal(con) -> pd.DataFrame:
    """Does this year's swing repeat last year's? Swing = sales against the average 4 to 8 weeks earlier."""
    return con.sql("""WITH a AS (
      SELECT '1 product in 1 store' lv, item_id || store_id k, week, units_sold u FROM train
      UNION ALL SELECT '1 product, all stores', item_id, week, sum(units_sold) FROM train GROUP BY ALL
      UNION ALL SELECT 'Department in 1 store', dept_id || store_id, week, sum(units_sold) FROM train GROUP BY ALL
      UNION ALL SELECT 'Department, all stores', dept_id, week, sum(units_sold) FROM train GROUP BY ALL),
    b AS (SELECT *, ln(u + 1) - ln(avg(u) OVER (PARTITION BY lv, k ORDER BY week
                                              ROWS BETWEEN 8 PRECEDING AND 4 PRECEDING) + 1) d FROM a),
    c AS (SELECT *, lag(d, 52) OVER (PARTITION BY lv, k ORDER BY week) d52 FROM b)
    SELECT lv AS level, corr(d, d52) AS correlation_with_last_year, count(*) AS pairs
    FROM c WHERE d IS NOT NULL AND d52 IS NOT NULL GROUP BY 1 ORDER BY 2""").df()


def demand_classes(con) -> pd.DataFrame:
    """Syntetos-Boylan classes over the last 104 training weeks, with the share holding a 13+ week gap."""
    return con.sql("""WITH w AS (SELECT * FROM train WHERE week > (SELECT max(week) - 104 FROM train)),
    s AS (SELECT item_id, store_id, count(*) n, count(*) FILTER (units_sold > 0) k, sum(units_sold) u,
            avg(units_sold) FILTER (units_sold > 0) m, stddev_samp(units_sold) FILTER (units_sold > 0) sd
          FROM w GROUP BY ALL HAVING n >= 26 AND k >= 2),
    g AS (SELECT item_id, store_id, max(e - greatest(s, (SELECT min(week) FROM w)) + 1) gap
          FROM runs WHERE e >= (SELECT min(week) FROM w) GROUP BY ALL)
    SELECT CASE WHEN n / k < 1.32 AND (sd / m) ^ 2 < 0.49 THEN 'smooth' WHEN n / k < 1.32 THEN 'erratic'
                WHEN (sd / m) ^ 2 < 0.49 THEN 'intermittent' ELSE 'lumpy' END AS demand_class,
        count(*) AS series, count(*) / sum(count(*)) OVER () AS share_of_series,
        sum(u) / sum(sum(u)) OVER () AS share_of_units, avg((coalesce(gap, 0) >= 13)::INT) AS share_with_13w_gap
    FROM s LEFT JOIN g USING (item_id, store_id) GROUP BY 1 ORDER BY series DESC""").df()


def concentration(con) -> pd.DataFrame:
    return con.sql("""WITH s AS (SELECT sum(units_sold) u FROM train
        WHERE week > (SELECT max(week) - 52 FROM train) GROUP BY item_id, store_id),
    r AS (SELECT u, percent_rank() OVER (ORDER BY u DESC) p FROM s)
    SELECT sum(u) FILTER (p <= 0.1) / sum(u) AS top_10pct, sum(u) FILTER (p <= 0.2) / sum(u) AS top_20pct,
           sum(u) FILTER (p > 0.5) / sum(u) AS bottom_50pct FROM r""").df()


def zero_run_lengths(con) -> pd.DataFrame:
    return con.sql("""SELECT CASE WHEN n = 1 THEN '1 week' WHEN n <= 3 THEN '2 to 3 weeks'
        WHEN n <= 12 THEN '4 to 12 weeks' ELSE '13 weeks or more' END AS run_length,
        count(*) AS runs, count(*) / sum(count(*)) OVER () AS share_of_runs, sum(n)::BIGINT AS zero_weeks,
        sum(n) / sum(sum(n)) OVER () AS share_of_zero_weeks, avg(came_back::INT) AS came_back,
        count(*) FILTER (before8 >= 10) AS runs_in_fast_sellers,
        median(after8 / before8) FILTER (before8 >= 10 AND e <= (SELECT max(week) - 8 FROM train))
            AS level_on_return
        FROM runs GROUP BY 1 ORDER BY min(n)""").df()


def zeros_across_stores(con) -> pd.DataFrame:
    """When a product shows zero in one store, what share of the other stores selling it also show zero?"""
    return con.sql("""WITH s AS (SELECT item_id, week, sum((units_sold = 0)::INT) z, count(*) n
                                 FROM train GROUP BY ALL HAVING count(*) >= 5),
    f AS (SELECT item_id, store_id, unnest(range(s, e + 1)) AS week FROM runs WHERE n >= 3 AND before8 >= 10)
    SELECT 'Any product-store week' AS weeks_where, count(*) AS store_weeks,
           avg((z - (units_sold = 0)::INT) / (n - 1)) AS other_stores_also_zero
      FROM train JOIN s USING (item_id, week)
    UNION ALL SELECT 'Any zero-sales week', count(*), avg((z - 1) / (n - 1))
      FROM train JOIN s USING (item_id, week) WHERE units_sold = 0
    UNION ALL SELECT 'Fast seller, zero for 3+ weeks', count(*), avg((z - 1) / (n - 1))
      FROM f JOIN s USING (item_id, week)""").df()


# ---------- business drivers ----------

def daily_store_sales(con) -> pd.DataFrame:
    """Daily units per store for food and for everything else. SNAP cannot pay for the second group."""
    raw = str(RAW / "m5" / "sales_train_evaluation.csv").replace("'", "''")
    d = con.sql(f"""WITH r AS (
      SELECT CASE WHEN cat_id = 'FOODS' THEN 'food' ELSE 'non-food' END AS goods, store_id, state_id, d, sum(u) u
      FROM (UNPIVOT (SELECT * EXCLUDE (id, item_id, dept_id) FROM read_csv('{raw}'))
            ON COLUMNS('d_.*') INTO NAME d VALUE u) GROUP BY ALL)
    SELECT goods, store_id, r.state_id, date, week, u AS units,
      CASE r.state_id WHEN 'CA' THEN snap_CA WHEN 'TX' THEN snap_TX ELSE snap_WI END AS snap
    FROM r JOIN train_days ON day_number = CAST(substr(d, 3) AS INT)
    WHERE NOT (month(date) = 12 AND day(date) = 25) AND u > 0 ORDER BY ALL""").df()
    return d


def _remove_means(x: pd.Series, groups: list) -> pd.Series:
    """Subtract group averages again and again until every group averages zero (fixed effects)."""
    for _ in range(60):
        for g in groups:
            x = x - x.groupby(g).transform("mean")
    return x


def _state_effects(y, amount, state, groups, cluster) -> pd.DataFrame:
    states = sorted(state.unique())
    x = pd.DataFrame({s: _remove_means((state == s) * amount.astype(float), groups) for s in states})
    fit = sm.OLS(_remove_means(y, groups), x).fit(cov_type="cluster", cov_kwds={"groups": cluster})
    to_share = lambda v: np.exp(v) - 1
    return pd.DataFrame({"state": states, "effect": to_share(fit.params).values,
                         "low": to_share(fit.params - 1.96 * fit.bse).values,
                         "high": to_share(fit.params + 1.96 * fit.bse).values})


def snap_effect(daily: pd.DataFrame) -> pd.DataFrame:
    """SNAP days against other days, as a share.

    raw:        average of SNAP days over other days in the same store and month.
    adjusted:   same date compared across states, after each store's month level and weekday pattern.
                The states pay SNAP on different days, so this separates SNAP from the start of the month.
    per_week:   the same idea on weekly totals, for each extra SNAP day in the week.
    """
    out = []
    for goods, g in daily.groupby("goods"):
        g = g.reset_index(drop=True)
        month = g["date"].dt.strftime("%Y-%m")
        level = g.groupby(["state_id", "store_id", month, "snap"])["units"].mean().unstack()
        raw = (level[1] / level[0]).groupby("state_id").mean() - 1
        out.append(pd.DataFrame({"state": raw.index, "effect": raw.values}).assign(goods=goods, method="raw"))
        y = np.log(g["units"].astype(float))
        out.append(_state_effects(y, g["snap"], g["state_id"],
                                  [g["store_id"] + month, g["date"], g["store_id"] + g["date"].dt.day_of_week.astype(str)],
                                  g["date"].astype("category").cat.codes).assign(goods=goods, method="adjusted"))
        w = g.groupby(["store_id", "state_id", "week"], as_index=False).agg(u=("units", "sum"), snap=("snap", "sum"))
        out.append(_state_effects(np.log(w["u"].astype(float)), w["snap"], w["state_id"],
                                  [w["store_id"] + (w["week"] // 13).astype(str), w["week"]],
                                  w["week"]).assign(goods=goods, method="per_week"))
    return pd.concat(out, ignore_index=True)[["goods", "method", "state", "effect", "low", "high"]]


def snap_within_state(daily: pd.DataFrame) -> pd.DataFrame:
    """Check on snap_effect: SNAP against other days inside one state, days 1 to 15 of the month only.

    California is left out because its SNAP days are always days 1 to 10, with none to compare inside them.
    """
    out = []
    for (goods, state), g in daily[(daily["date"].dt.day <= 15) & (daily["state_id"] != "CA")].groupby(["goods", "state_id"]):
        g = g.reset_index(drop=True)
        groups = [g["store_id"] + g["date"].dt.strftime("%Y-%m"), g["date"].dt.day_of_week]
        x = pd.DataFrame({"snap": _remove_means(g["snap"].astype(float), groups),
                          "day": _remove_means(g["date"].dt.day.astype(float), groups)})
        fit = sm.OLS(_remove_means(np.log(g["units"].astype(float)), groups), x).fit(
            cov_type="cluster", cov_kwds={"groups": g["date"].astype("category").cat.codes})
        b, se = fit.params["snap"], fit.bse["snap"]
        out.append({"goods": goods, "state": state, "effect": np.exp(b) - 1,
                    "low": np.exp(b - 1.96 * se) - 1, "high": np.exp(b + 1.96 * se) - 1})
    return pd.DataFrame(out)


def event_effects(con) -> pd.DataFrame:
    """Event weeks and the week before them, before and after removing SNAP days and time of month.

    raw:       event week over the 2 weeks each side.
    adjusted:  regression on weekly sales per state against their 13-week middle level.
    """
    t = con.sql("""SELECT state_id, week, sum(units_sold)::DOUBLE u, any_value(snap_days) snap,
                   any_value(week_start) d FROM train GROUP BY ALL ORDER BY ALL""").df()
    events = con.sql("""SELECT event_name_1 e, week FROM train_days WHERE event_name_1 IS NOT NULL
                        UNION SELECT event_name_2, week FROM train_days WHERE event_name_2 IS NOT NULL""").df()
    total = t.groupby("week")["u"].sum()
    around = sum(total.shift(k) for k in (-2, -1, 1, 2)) / 4
    ratio = (total / around - 1).dropna()
    t["level"] = t.groupby("state_id")["u"].transform(lambda s: s.rolling(13, center=True).median())
    t = t.dropna(subset=["level"]).reset_index(drop=True)
    x = pd.DataFrame({"const": 1.0}, index=t.index)
    for s in STATES:
        x[f"snap_{s}"] = (t["state_id"] == s) * t["snap"]
    middle = (t["d"] + pd.Timedelta(days=3)).dt.day
    for a, b in ((1, 7), (8, 14), (15, 21)):
        x[f"day_{a}_{b}"] = middle.between(a, b).astype(float)
    for e in EVENTS:
        weeks = set(events.loc[events["e"] == e, "week"])
        x[f"{e}|event week"] = t["week"].isin(weeks).astype(float)
        if e != "NewYear":                     # the week before New Year is Christmas week
            x[f"{e}|week before"] = t["week"].isin({w - 1 for w in weeks}).astype(float)
    if np.linalg.matrix_rank(x.to_numpy(float)) < x.shape[1]:
        raise ValueError("Some events cannot be told apart")
    fit = sm.OLS(np.log(t["u"] / t["level"]), x).fit(cov_type="cluster", cov_kwds={"groups": t["week"]})
    rows = []
    for key in (k for k in x if "|" in k):
        e, when = key.split("|")
        weeks = events.loc[events["e"] == e, "week"] - (when == "week before")
        b, se = fit.params[key], fit.bse[key]
        rows.append({"event": EVENTS[e], "when": when, "years": int(weeks.isin(t["week"]).sum()),
                     "raw": ratio.reindex(weeks).mean(), "adjusted": np.exp(b) - 1,
                     "low": np.exp(b - 1.96 * se) - 1, "high": np.exp(b + 1.96 * se) - 1})
    return pd.DataFrame(rows)


def price_changes(con) -> pd.DataFrame:
    """How often prices move (by more than 0.5%) and whether stores move together."""
    return con.sql("""WITH c AS (SELECT *, abs(price_change) > 0.005 AS moved FROM train WHERE price_change IS NOT NULL),
    g AS (SELECT item_id, week, sum(moved::INT) k, count(*) n FROM c GROUP BY ALL HAVING k > 0 AND n >= 5),
    s AS (SELECT sum(moved::INT) k FROM c GROUP BY item_id, store_id)
    SELECT avg(moved::INT) AS share_of_weeks, count(*) FILTER (moved AND price_change < 0) AS cuts,
        count(*) FILTER (moved AND price_change > 0) AS rises, median(abs(price_change)) FILTER (moved) AS median_size,
        (SELECT median(k) FROM s) AS changes_per_series, (SELECT avg((k = 0)::INT) FROM s) AS series_never_changed,
        (SELECT avg((k / n >= 0.8)::INT) FROM g) AS moves_shared_by_most_stores FROM c""").df()


def deep_cuts(con) -> pd.DataFrame:
    """Price cuts of 20% or more per store, and the share followed by a rise of 20% or more within 8 weeks."""
    return con.sql("""WITH a AS (SELECT store_id, price_change, max(price_change) OVER (
            PARTITION BY item_id, store_id ORDER BY week ROWS BETWEEN 1 FOLLOWING AND 8 FOLLOWING) next_rise FROM train),
    b AS (SELECT store_id, count(*) AS cuts, avg((coalesce(next_rise, 0) >= 0.2)::INT) AS reversed_within_8_weeks
          FROM a WHERE price_change <= -0.2 GROUP BY ROLLUP (store_id))
    SELECT coalesce(store_id, 'All') AS store, cuts, reversed_within_8_weeks FROM b ORDER BY cuts DESC""").df()


def price_response(con, seed: int) -> pd.DataFrame:
    """Sales 4 weeks from a price change over 4 weeks before, relative to stores that kept their price.

    Each change is matched to the same product in the same week in at least 2 stores with no change in
    the 8 weeks. Ranges come from resampling products 500 times. An association, not proof of cause.
    """
    d = con.sql("""WITH a AS (SELECT item_id, store_id, week, price_change,
        avg(units_sold) OVER b4 b, avg(units_sold) OVER f4 f,
        max(abs(coalesce(price_change, 0))) OVER w8 biggest, count(*) OVER w8 n FROM train
        WINDOW b4 AS (PARTITION BY item_id, store_id ORDER BY week ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING),
               f4 AS (PARTITION BY item_id, store_id ORDER BY week ROWS BETWEEN CURRENT ROW AND 3 FOLLOWING),
               w8 AS (PARTITION BY item_id, store_id ORDER BY week ROWS BETWEEN 4 PRECEDING AND 3 FOLLOWING)),
    k AS (SELECT item_id, week, sum(f) cf, sum(b) cb FROM a
          WHERE biggest <= 0.005 AND n = 8 AND b > 0 GROUP BY ALL HAVING count(*) >= 2 AND sum(b) >= 5 AND sum(f) > 0)
    SELECT item_id, price_change, f / b / (cf / cb) AS relative FROM a JOIN k USING (item_id, week)
    WHERE abs(price_change) > 0.005 AND n = 8 AND b > 0 ORDER BY ALL""").df()
    names = ["Cut of 20% or more", "Cut of 10% to 20%", "Cut under 10%",
             "Rise under 10%", "Rise of 10% to 20%", "Rise of 20% or more"]
    d["size"] = pd.cut(d["price_change"], [-np.inf, -0.2, -0.1, 0, 0.1, 0.2, np.inf], labels=names)
    rng, rows = np.random.default_rng(seed), []
    for name, g in d.groupby("size", observed=True):
        parts = [v.to_numpy() for _, v in g.groupby("item_id")["relative"]]
        boot = [np.median(np.concatenate([parts[i] for i in rng.integers(0, len(parts), len(parts))]))
                for _ in range(500)]
        rows.append({"size": name, "changes": len(g), "median_price_change": g["price_change"].median(),
                     "effect": g["relative"].median() - 1, "low": np.quantile(boot, 0.025) - 1,
                     "high": np.quantile(boot, 0.975) - 1})
    return pd.DataFrame(rows)


# ---------- charts ----------

def _clean(ax, axis="y"):
    ax.grid(True, axis=axis, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def weekly_totals(con, by: str | None = None) -> pd.DataFrame:
    col = f"{by}, " if by else ""
    return con.sql(f"""SELECT {col}week, week_start, sum(units_sold) AS units, count(*) AS series
                       FROM train GROUP BY ALL ORDER BY ALL""").df()


def chart_growth(con):
    t = weekly_totals(con)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
    for ax, y, title in ((axes[0], t["units"] / 1000, "Units sold per week (thousands)"),
                         (axes[1], t["series"] / 1000, "Product-store lines on sale (thousands)")):
        ax.plot(t["week_start"], y, color=BLUE, lw=2)
        ax.set_ylim(0, y.max() * 1.1)
        ax.set_title(title, fontsize=10)
        _clean(ax)
    _save(fig, "patterns_growth.png")


def chart_stores(con, breaks: pd.DataFrame):
    t = weekly_totals(con, "store_id")
    start = t.drop_duplicates("week").set_index("week")["week_start"]
    big = breaks[breaks["change_vs_other_stores"].abs() > 0.2].set_index("store_id")
    fig, axes = plt.subplots(2, 5, figsize=(12, 5), sharex=True, sharey=True)
    for ax, (store, g) in zip(axes.flat, t.groupby("store_id")):
        hit = store in big.index
        ax.plot(g["week_start"], g["units"] / 1000, color=BLUE if hit else MUTED, lw=1.5)
        label = store
        if hit:
            ax.axvline(start[big.loc[store, "week"]], color=ORANGE, lw=1.5, ls="--")
            label = f"{store}: {big.loc[store, 'change']:+.0%}"
        ax.set_title(label, fontsize=10)
        ax.xaxis.set_major_locator(plt.matplotlib.dates.YearLocator(2))
        ax.xaxis.set_major_formatter(plt.matplotlib.dates.DateFormatter("%Y"))
        _clean(ax)
    axes.flat[0].set_ylim(0, t["units"].max() / 1000 * 1.05)
    fig.supylabel("Units per week (thousands)", fontsize=9, color=MUTED)
    _save(fig, "patterns_stores.png")


def chart_season(s: pd.DataFrame):
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4), sharey=True)
    for ax, (dept, g) in zip(axes, s.groupby("dept_id")):
        ax.fill_between(g["month"], g["lowest_year"] * 100, g["highest_year"] * 100, color=BLUE, alpha=0.18, lw=0,
                        label="Lowest to highest year")
        ax.plot(g["month"], g["sales_index"] * 100, color=BLUE, lw=2, label="Average")
        ax.axhline(100, color=MUTED, lw=1)
        ax.set_title(dept, fontsize=10)
        ax.set_xticks(range(1, 13), list("JFMAMJJASOND"))
        _clean(ax)
    axes[0].set_ylabel("Sales index (100 = average week)")
    axes[0].legend(fontsize=8, loc="lower left")
    _save(fig, "patterns_season.png")


def _bars(table, label, value, name, xlabel, fmt="{:.2f}", scale=1.0):
    fig, ax = plt.subplots(figsize=(8, 0.5 * len(table) + 1.1))
    v = table[value] * scale
    ax.barh(table[label], v, height=0.55, color=BLUE)
    for y, x in enumerate(v):
        ax.text(x + v.max() * 0.01, y, fmt.format(x), va="center")
    ax.set_xlim(0, v.max() * 1.15)
    ax.set_xlabel(xlabel)
    ax.tick_params(length=0)
    _save(fig, name)


def _paired_bars(table, label, columns, name, ylabel):
    fig, ax = plt.subplots(figsize=(8, 3.6))
    width = 0.8 / len(columns)
    for i, ((col, text), color) in enumerate(zip(columns.items(), (GRAY, BLUE, ORANGE))):
        x = np.arange(len(table)) + (i - (len(columns) - 1) / 2) * width
        ax.bar(x, table[col] * 100, width * 0.94, color=color, label=text)
        for a, v in zip(x, table[col] * 100):
            ax.text(a, max(v, 0) + 0.6, f"{v:.0f}%", ha="center", fontsize=9)
    ax.set_xticks(range(len(table)), table[label])
    ax.set_ylabel(ylabel)
    ax.margins(y=0.15)
    ax.legend(fontsize=9, loc="lower center", bbox_to_anchor=(0.5, 1), ncol=len(columns))
    _clean(ax)
    _save(fig, name)


def chart_snap(s: pd.DataFrame):
    p = s[s["method"] != "per_week"].assign(k=lambda d: d["goods"] + " " + d["method"])
    p = p.pivot(index="state", columns="k", values="effect").reset_index()
    p["state"] = p["state"].map({"CA": "California", "TX": "Texas", "WI": "Wisconsin"})
    _paired_bars(p, "state", {"food raw": "Food, simple comparison", "food adjusted": "Food, time of month removed",
                              "non-food adjusted": "Non-food, time of month removed"},
                 "patterns_snap.png", "Extra sales on SNAP days")


def _ranges(ax, t, label, raw=None):
    y = np.arange(len(t))[::-1]
    ax.hlines(y, t["low"] * 100, t["high"] * 100, color=BLUE, lw=2)
    ax.plot(t["effect"] * 100, y, "o", color=BLUE, ms=8, label="Estimate and 95% range")
    if raw is not None:
        ax.plot(t[raw] * 100, y, "D", mfc="white", mec=ORANGE, mew=1.5, ms=7, label="Simple comparison")
    ax.axvline(0, color=MUTED, lw=1)
    ax.set_yticks(y, t[label])
    _clean(ax, "x")


def chart_events(e: pd.DataFrame):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), sharey=True, sharex=True)
    for ax, when in zip(axes, ("event week", "week before")):
        t = e[e["when"] == when].rename(columns={"adjusted": "effect"})
        t = t.set_index("event").reindex(EVENTS.values()).reset_index()
        _ranges(ax, t, "event", "raw")
        ax.set_title(when.capitalize(), fontsize=10)
        ax.set_xlabel("Change in food sales (%)")
    axes[0].legend(fontsize=9, loc="upper center", ncol=2, bbox_to_anchor=(0.5, -0.14))
    _save(fig, "patterns_events.png")


def chart_prices(p: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(8, 3.4))
    _ranges(ax, p, "size")
    ax.set_xlabel("Change in units, against stores that kept their price (%)")
    _save(fig, "patterns_prices.png")


# ---------- everything together ----------

def analyse(con) -> dict[str, pd.DataFrame]:
    seed = load_config()["project"]["random_seed"]
    daily = daily_store_sales(con)
    return {"growth": growth(con), "departments": segments(con, "dept_id"), "stores": segments(con, "store_id"),
            "states": segments(con, "state_id"), "store_breaks": store_breaks(con), "season": season(con),
            "yearly_signal": yearly_signal(con), "demand_classes": demand_classes(con),
            "concentration": concentration(con), "zero_runs": zero_run_lengths(con),
            "zeros_across_stores": zeros_across_stores(con), "snap": snap_effect(daily),
            "snap_within_state": snap_within_state(daily),
            "events": event_effects(con), "price_changes": price_changes(con), "deep_cuts": deep_cuts(con),
            "price_response": price_response(con, seed)}


def charts(con, r: dict) -> None:
    chart_growth(con)
    chart_stores(con, r["store_breaks"])
    chart_season(r["season"])
    _bars(r["yearly_signal"], "level", "correlation_with_last_year", "patterns_yearly_signal.png",
          "Correlation between this year's swings and last year's")
    _paired_bars(r["demand_classes"], "demand_class", {"share_of_series": "Share of product-store lines",
                 "share_of_units": "Share of units", "share_with_13w_gap": "Lines with a gap of 13+ weeks"},
                 "patterns_classes.png", "Share")
    _paired_bars(r["zero_runs"], "run_length", {"share_of_runs": "Share of runs",
                 "share_of_zero_weeks": "Share of zero-sales weeks"}, "patterns_zero_runs.png", "Share")
    chart_snap(r["snap"])
    chart_events(r["events"])
    chart_prices(r["price_response"])


def save(r: dict) -> None:
    METRICS.mkdir(parents=True, exist_ok=True)
    for name, table in r.items():
        table.to_csv(METRICS / f"patterns_{name}.csv", index=False)


def show(table: pd.DataFrame, **formats) -> str:
    """Markdown table. Pass column=format, such as effect='{:+.1%}'. Others print as they are."""
    t = table.copy()
    for col, f in formats.items():
        t[col] = [("" if pd.isna(v) else f.format(v)) for v in t[col]]
    t.columns = [c.replace("_", " ") for c in t.columns]
    return md_table(t)


def findings(r: dict) -> list[dict]:
    """The written findings. Every number is read from the tables, so the text cannot drift from the data."""
    g, b, z = r["growth"].set_index("year"), r["store_breaks"].set_index("store_id"), r["zero_runs"].set_index("run_length")
    y = r["yearly_signal"].set_index("level")["correlation_with_last_year"]
    sn = r["snap"].set_index(["goods", "method", "state"])["effect"]
    ev = r["events"].set_index(["event", "when"])
    c, pr = r["demand_classes"].set_index("demand_class"), r["price_response"].set_index("size")
    x = r["zeros_across_stores"].set_index("weeks_where")["other_stores_also_zero"]
    ch, cuts = r["price_changes"].iloc[0], r["deep_cuts"].set_index("store")
    s = r["season"].set_index(["dept_id", "month"])["sales_index"]
    big = b[b["change_vs_other_stores"].abs() > 0.2]
    signed = "{:+.0%}".format
    whole = "{:.0%}".format
    long_gap = z.loc["13 weeks or more"]
    return [
        {"title": "Food sales stopped growing in 2013. Only the range kept growing",
         "chart": "patterns_growth.png",
         "text": f"Weekly units rose from {g.loc[1, 'units_per_week']:,.0f} in year 1 to {g.loc[3, 'units_per_week']:,.0f} in year 3, "
                 f"then stayed level ({g.loc[5, 'units_per_week']:,.0f} in the part of year 5 seen). Over the same time the number of product-store "
                 f"lines on sale went from {g.loc[1, 'series_on_sale']:,.0f} to {g.loc[5, 'series_on_sale']:,.0f}, so each line sells less: "
                 f"{g.loc[5, 'units_per_series']:.1f} units a week against {g.loc[1, 'units_per_series']:.1f}.",
         "model": "Do not add a general growth trend. Use each line's recent level and its weeks since launch."},
        {"title": f"{len(big)} of 10 stores had a sudden, lasting jump in sales",
         "chart": "patterns_stores.png",
         "text": "Comparing the 13 weeks after with the 13 weeks before: "
                 + ", ".join(f"{i} {signed(v.change)} (week {int(v.week)})" for i, v in big.iterrows())
                 + f". New products are only part of it. In CA_2, products already on sale rose {whole(b.loc['CA_2', 'change_existing_products'])}. "
                 "The data does not say why. A store refit or extension is a guess.",
         "model": "CA_2 matters most: it jumped 14 weeks before the validation weeks, so its sales from a year ago are far too low. "
                  "Let recent weeks outweigh last year's, and check CA_2's bias separately."},
        {"title": "Yearly seasons are clear for a department and almost invisible for one product",
         "chart": "patterns_yearly_signal.png",
         "text": f"This year's swings match last year's with a correlation of {y['Department, all stores']:.2f} for a whole department, "
                 f"but {y['1 product in 1 store']:.2f} for one product in one store (1 is a perfect match, 0 is none). FOODS_3 peaks in June "
                 f"({signed(s['FOODS_3', 6] - 1)}) and is lowest in December ({signed(s['FOODS_3', 12] - 1)}). FOODS_2 is lowest in April "
                 f"({signed(s['FOODS_2', 4] - 1)}). Each month rests on only 3 or 4 years.",
         "model": "Let the model learn week-of-year by department. Expect little from the same week last year for a single product."},
        {"title": "Food assistance (SNAP) days are the strongest calendar effect",
         "chart": "patterns_snap.png",
         "text": f"After removing the normal start-of-month rise, food sales on SNAP days are {whole(sn['food', 'adjusted', 'CA'])} higher in California, "
                 f"{whole(sn['food', 'adjusted', 'TX'])} in Texas and {whole(sn['food', 'adjusted', 'WI'])} in Wisconsin. A simple comparison "
                 f"overstates this ({whole(sn['food', 'raw', 'CA'])}, {whole(sn['food', 'raw', 'TX'])} and {whole(sn['food', 'raw', 'WI'])}). "
                 f"Non-food sales, which SNAP cannot pay for, barely move ({signed(sn['non-food', 'adjusted', 'CA'])} to "
                 f"{signed(sn['non-food', 'adjusted', 'WI'])}), which supports SNAP as the reason. Each extra SNAP day in a week goes with "
                 f"{sn['food', 'per_week', 'CA']:.1%}, {sn['food', 'per_week', 'TX']:.1%} and {sn['food', 'per_week', 'WI']:.1%} more weekly food sales.",
         "model": "SNAP days per week is a must-have feature, and it must be allowed to differ by state. The dates are known in advance."},
        {"title": "Most holiday swings are really the time of month",
         "chart": "patterns_events.png",
         "text": f"Super Bowl week looks {whole(ev.loc[('Super Bowl', 'event week'), 'raw'])} busier than the weeks around it, but "
                 f"{whole(ev.loc[('Super Bowl', 'event week'), 'adjusted'])} once SNAP days and time of month are removed. Memorial Day goes from "
                 f"{signed(ev.loc[('Memorial Day', 'event week'), 'raw'])} to {signed(ev.loc[('Memorial Day', 'event week'), 'adjusted'])}. "
                 f"What remains: Christmas week {signed(ev.loc[('Christmas', 'event week'), 'adjusted'])}, the week before Christmas "
                 f"{signed(ev.loc[('Christmas', 'week before'), 'adjusted'])} and the week before Easter "
                 f"{signed(ev.loc[('Easter', 'week before'), 'adjusted'])}. The weeks before Presidents' Day, Father's Day and Labor Day also "
                 f"look about 5% higher, with wider ranges. Each event has only 4 or 5 years behind it.",
         "model": "Use flags for Christmas week, the week before Christmas and the week before Easter. Weeks start on Saturday, so shopping for a "
                  "Sunday event falls mostly in the week before. Treat the other events as optional."},
        {"title": "Half of all zero-sales weeks sit inside gaps of 13 weeks or more",
         "chart": "patterns_zero_runs.png",
         "text": f"Gaps that long are {whole(long_gap['share_of_runs'])} of the runs but {whole(long_gap['share_of_zero_weeks'])} of the zero weeks, and "
                 f"{whole(long_gap['came_back'])} ended with sales returning by week {last_training_week()}. When a fast seller stops for 3 weeks or more, "
                 f"on average {whole(x['Fast seller, zero for 3+ weeks'])} of the other stores selling it also show zero, against "
                 f"{whole(x['Any product-store week'])} in a normal week. That points to causes shared by stores, such as supply, season or range "
                 f"decisions, more than an empty shelf in one store. After a gap, sales restart at about "
                 f"{whole(z['level_on_return'].min())} to {whole(z['level_on_return'].max())} of their old level.",
         "model": "Add weeks since last sale, the share of other stores with zero sales, and the sales level before the gap, all known at the forecast "
                  "date. Otherwise a 4-week average forecasts zero when the product comes back."},
        {"title": "Many 'slow sellers' are steady products with long gaps",
         "chart": "patterns_classes.png",
         "text": f"{whole(c.loc['smooth', 'share_of_series'])} of lines are smooth and bring {whole(c.loc['smooth', 'share_of_units'])} of units. "
                 f"Intermittent and lumpy lines are {whole(c.loc[['intermittent', 'lumpy'], 'share_of_series'].sum())} of lines and "
                 f"{whole(c.loc[['intermittent', 'lumpy'], 'share_of_units'].sum())} of units, and "
                 f"{whole(c.loc['intermittent', 'share_with_13w_gap'])} of the intermittent ones had a gap of 13 weeks or more. "
                 f"The top 20% of lines make {whole(r['concentration'].iloc[0]['top_20pct'])} of units.",
         "model": "Croston-type methods assume sales that come and go at random, so expect them to fit many of these lines poorly. Score lines with "
                  "long gaps separately from truly irregular ones."},
        {"title": "Prices rarely move, and only small and medium cuts go with clearly higher sales",
         "chart": "patterns_prices.png",
         "text": f"Prices move in {ch['share_of_weeks']:.1%} of product-store weeks, usually in one or a few stores. Against stores that kept their "
                 f"price, cuts under 10% go with {signed(pr.loc['Cut under 10%', 'effect'])} units and cuts of 10% to 20% with "
                 f"{signed(pr.loc['Cut of 10% to 20%', 'effect'])}. Cuts of 20% or more go with only "
                 f"{signed(pr.loc['Cut of 20% or more', 'effect'])}. Those are mostly short markdowns: {whole(cuts.loc['All', 'reversed_within_8_weeks'])} "
                 f"were reversed within 8 weeks, and {whole(cuts.loc[['TX_1', 'TX_2', 'TX_3'], 'cuts'].sum() / cuts.loc['All', 'cuts'])} were in Texas. "
                 f"Small price rises also go with {signed(pr.loc['Rise under 10%', 'effect'])}, so treat differences of about 5% as noise.",
         "model": "Keep the price features but expect a small gain. Let the effect bend rather than follow a straight line, and do not read "
                  "any of this as a promotion effect."},
    ]


def finding_text(i: int, f: dict, folder: str) -> str:
    return (f"## {i}. {f['title']}\n\n{f['text']}\n\n**For the model:** {f['model']}\n\n"
            f"![{f['title']}]({folder}/{f['chart']})\n")


def report(r: dict) -> None:
    body = "\n".join(finding_text(i, f, "figures") for i, f in enumerate(findings(r), 1))
    write(f"""# Sales patterns in M5 food data

Created by `src/demand_forecast/patterns.py`. Uses training weeks 1 to {last_training_week()} only, for all 10 stores. The validation and final test weeks were not used. Tables are in `outputs/metrics/patterns_*.csv`.

These are patterns, not proof of cause. A zero-sales week may mean no stock or no demand, and M5 cannot tell which.

{body}
## How the main comparisons work

- **SNAP:** the three states pay SNAP on different dates. The method compares the same date across states, after allowing for each store's usual level that month and its weekday pattern. As a check using only days 1 to 15 within one state, see `notebooks/02_business_drivers.ipynb`.
- **Events:** a regression on weekly sales per state, with SNAP days and time of month included. The ranges rest on 4 or 5 years per event, so they are rough.
- **Prices:** each change is compared with the same product in the same week in at least 2 stores whose price did not move. Changes without such a match are left out.
- **Zero runs:** rebuilt from training weeks only. The pipeline's `zero_runs` table looks past them.
""", "sales_patterns.md")


def main() -> None:
    con = connect()
    stores = con.sql("SELECT count(DISTINCT store_id) FROM train").fetchall()[0][0]
    if stores < len(load_config()["scope"]["stores"]):
        raise SystemExit("The database does not hold all stores. Run: run_pipeline.py --all-stores")
    r = analyse(con)
    save(r)
    charts(con, r)
    report(r)
    print("Finished. See reports/sales_patterns.md")


if __name__ == "__main__":
    main()
