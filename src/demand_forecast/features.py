"""Phase 7: model features. Every feature for a forecast uses only what is known at the end of the origin week.

Sales, prices and stock signals come from weeks up to the origin. The calendar (dates, SNAP days, holidays) is
published in advance, so it may describe the target week. The target week's price is a separate, optional column.

A "gap" is a run of zero-sales weeks that looks like missing stock. M5 has no stock records, so it is a guess:
  long:      4 or more weeks in a row with no sales
  unlikely:  2 or more weeks, and at least 5 units would normally have sold in that time
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import RAW

CATEGORICAL = ["dept", "store", "state", "item"]
FIRST_ORIGIN = 53                        # earliest training origin, so that a year of history exists
STATES = ["CA", "TX", "WI"]


@dataclass
class Panel:
    """Weekly data as tables with one row per series and one column per week. Column 0 is week 1."""
    keys: pd.DataFrame                   # item_id, store_id, dept_id, state_id
    sales: np.ndarray                    # NaN before launch
    price: np.ndarray
    calendar: pd.DataFrame               # indexed by week, known in advance
    zero_run: np.ndarray                 # weeks without a sale up to and including this week
    level_before: np.ndarray             # average weekly sales in the 13 weeks before the current zero run
    daily: np.ndarray | None = None      # units per day, 7 columns per week. Only needed for daily_features

    @property
    def last_week(self) -> int:
        return self.sales.shape[1]


def calendar() -> pd.DataFrame:
    """Facts about each week that are published in advance. Contains no sales."""
    d = pd.read_csv(RAW / "m5" / "calendar.csv", parse_dates=["date"])
    d["week"] = d["wm_yr_wk"].rank(method="dense").astype(int)
    c = d.groupby("week").agg(start=("date", "min"), snap_CA=("snap_CA", "sum"), snap_TX=("snap_TX", "sum"), snap_WI=("snap_WI", "sum"),
                              events=("event_name_1", "count"), more=("event_name_2", "count"))
    has = lambda name: d[d["event_name_1"].eq(name) | d["event_name_2"].eq(name)]["week"].unique()
    middle = c["start"] + pd.Timedelta(days=3)
    return pd.DataFrame({
        "week_of_year": middle.dt.isocalendar().week.astype(int), "month": middle.dt.month, "day_of_month": middle.dt.day,
        "snap_CA": c["snap_CA"], "snap_TX": c["snap_TX"], "snap_WI": c["snap_WI"], "event_count": c["events"] + c["more"],
        "christmas_week": c.index.isin(has("Christmas")).astype(int), "week_before_christmas": c.index.isin(has("Christmas") - 1).astype(int),
        "week_before_easter": c.index.isin(has("Easter") - 1).astype(int)}, index=c.index)


def zero_run_state(sales: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Length of the zero run so far, and the sales level before it. Goes forward in time, so it never looks ahead."""
    n, weeks = sales.shape
    run, level = np.zeros((n, weeks), np.float32), np.full((n, weeks), np.nan, np.float32)
    length, before = np.zeros(n), np.full(n, np.nan)
    for w in range(weeks):
        zero = sales[:, w] == 0
        starts = zero & (length == 0)
        if w and starts.any():
            before = np.where(starts, row_mean(sales[:, max(0, w - 13):w]), before)
        length = np.where(zero, length + 1, 0)
        run[:, w], level[:, w] = length, np.where(zero, before, np.nan)
    return run, level


def build_panel(weekly: pd.DataFrame, last_week: int) -> Panel:
    """Weeks after `last_week` are dropped here, so nothing later can see them. Rows are in the order of backtest.sales_matrix."""
    seen = weekly[weekly["week"] <= last_week]
    wide = lambda c: seen.pivot(index=["item_id", "store_id"], columns="week", values=c).reindex(columns=range(1, last_week + 1))
    sales, price = wide("units_sold"), wide("sell_price")
    info = seen.drop_duplicates(["item_id", "store_id"]).set_index(["item_id", "store_id"])[["dept_id", "state_id"]]
    y = sales.to_numpy(np.float32)
    return Panel(info.loc[sales.index].reset_index(), y, price.to_numpy(np.float32), calendar(), *zero_run_state(y))


def cut(panel: Panel, week: int) -> Panel:
    """The same panel as it looked at the end of `week`."""
    return Panel(panel.keys, panel.sales[:, :week], panel.price[:, :week], panel.calendar,
                 panel.zero_run[:, :week], panel.level_before[:, :week],
                 None if panel.daily is None else panel.daily[:, :7 * week])


def row_mean(x: np.ndarray) -> np.ndarray:
    ok = ~np.isnan(x)
    count = ok.sum(1)
    return np.divide(np.where(ok, x, 0).sum(1), count, out=np.full(len(x), np.nan), where=count > 0)


def ratio(a, b):
    return np.divide(a, b, out=np.full(np.broadcast(a, b).shape, np.nan), where=np.nan_to_num(b) > 0)


def group_mean(values: np.ndarray, group: np.ndarray) -> np.ndarray:
    """Average per group, returned for every row. Blank values are skipped."""
    ok = ~np.isnan(values)
    return ratio(np.bincount(group, np.where(ok, values, 0)), np.bincount(group, ok).astype(float))[group]


def gap_weeks(panel: Panel, weeks: int, rule: str) -> np.ndarray:
    """True for weeks inside a gap, for the last `weeks` weeks, judged only by what is known at the panel's end."""
    run, level = panel.zero_run[:, -weeks:], panel.level_before[:, -weeks:]
    total = run.copy()
    for w in range(run.shape[1] - 2, -1, -1):            # carry each run's length back to its earlier weeks
        total[:, w] = np.where((run[:, w] > 0) & (run[:, w + 1] > run[:, w]), total[:, w + 1], run[:, w])
    if rule == "long":
        return total >= 4
    if rule == "unlikely":
        return (total >= 2) & (total * np.nan_to_num(level) >= 5)
    raise ValueError(rule)


def origin_features(full: Panel, origin: int, rule: str = "unlikely") -> pd.DataFrame:
    """Features that describe each series at the end of the origin week."""
    p = cut(full, origin)                                # nothing below can reach past the origin
    y, price = p.sales, p.price
    k = p.keys
    dept, store, item = (pd.factorize(k[c], sort=True)[0] for c in ("dept_id", "store_id", "item_id"))
    store_dept = store * 10 + dept
    last = lambda n: y[:, -n:]
    f = {"dept": dept, "store": store, "state": pd.factorize(k["state_id"], sort=True)[0], "item": item,
         "age": (~np.isnan(y)).sum(1) - 1}
    # Past sales. lag_1 is the origin week itself
    for lag in (1, 2, 3, 4, 8, 13):
        f[f"lag_{lag}"] = y[:, -lag]
    for n in (4, 13, 26):
        x = last(n)
        ok = ~np.isnan(x)
        f[f"mean_{n}"] = row_mean(x)
        f[f"std_{n}"] = np.sqrt(np.maximum(row_mean(x * x) - f[f"mean_{n}"] ** 2, 0))
        f[f"zero_share_{n}"] = row_mean(np.where(ok, x == 0, np.nan))
    f["mean_52"] = row_mean(last(52))
    # The same averages without weeks that look out of stock
    gap = gap_weeks(p, 52, rule)
    clean = np.where(gap, np.nan, last(52))
    for n in (4, 13, 26, 52):
        f[f"clean_mean_{n}"] = row_mean(clean[:, -n:])
    f["weeks_without_sale"] = p.zero_run[:, -1]
    f["level_before_gap"] = p.level_before[:, -1]
    f["gap_share_26"] = row_mean(np.where(np.isnan(last(26)), np.nan, gap[:, -26:]))
    zero_now = np.where(np.isnan(y[:, -1]), np.nan, y[:, -1] == 0)
    ok = ~np.isnan(zero_now)
    others = np.bincount(item, ok)[item] - ok
    f["other_stores_at_zero"] = ratio(np.bincount(item, np.nan_to_num(zero_now))[item] - np.nan_to_num(zero_now), others.astype(float))
    # Sudden changes of level: short average over long average, for the line and for what surrounds it
    f["shift_line"] = ratio(f["clean_mean_4"], f["clean_mean_26"])
    f["shift_line_13_52"] = ratio(f["clean_mean_13"], f["clean_mean_52"])
    for name, group in (("item", item), ("store_dept", store_dept)):
        short, middle, long = (group_mean(f[f"clean_mean_{n}"], group) for n in (4, 13, 52))
        f[f"{name}_mean_4"], f[f"{name}_mean_13"] = short, middle
        f[f"shift_{name}"] = ratio(short, group_mean(f["clean_mean_26"], group))
        f[f"shift_{name}_13_52"] = ratio(middle, long)
    # Price as known at the origin
    now = price[:, -1]
    f["price"] = now
    f["price_gap_to_high"] = 1 - ratio(now, np.fmax.reduce(price[:, -13:], axis=1))
    before, after = price[:, :-1], price[:, 1:]
    with np.errstate(invalid="ignore"):
        step = np.where(np.isnan(before) | np.isnan(after), 0, after / before - 1)
    moved = np.abs(step) > 0.005
    since = np.where(moved.any(1), moved[:, ::-1].argmax(1), 104)
    size = step[np.arange(len(step)), step.shape[1] - 1 - np.minimum(since, step.shape[1] - 1)] * moved.any(1)
    f["weeks_since_price_change"] = np.minimum(since, 104)
    f["last_price_cut"], f["last_price_rise"] = np.minimum(size, 0), np.maximum(size, 0)
    f["price_vs_department"] = ratio(now, pd.Series(now).groupby(store_dept).transform("median").to_numpy())
    return pd.DataFrame({c: np.asarray(v, np.float32) for c, v in f.items()})


def load_daily(keys: pd.DataFrame, last_week: int) -> np.ndarray:
    """Units per day from the raw file, in the order of `keys`. Later days are never read. Day 1 is a Saturday, the start of week 1."""
    days = [f"d_{i}" for i in range(1, 7 * last_week + 1)]
    d = pd.read_csv(RAW / "m5" / "sales_train_evaluation.csv", usecols=["item_id", "store_id", *days], dtype={c: np.float32 for c in days})
    return d.set_index(["item_id", "store_id"]).loc[pd.MultiIndex.from_frame(keys[["item_id", "store_id"]]), days].to_numpy(np.float32)


DAILY = [*[f"day_{i}" for i in range(1, 8)], "days_since_sale", "zero_days_28", "last_3_days_vs_usual", "weekend_share"]
NEARBY = ["state_mean_1", "state_mean_4", "others_mean_1", "others_mean_4", "others_shift"]


def daily_features(full: Panel, origin: int) -> pd.DataFrame:
    """The last days before the forecast. day_1 is the origin week's Friday."""
    d = cut(full, origin).daily
    f = {f"day_{i}": d[:, -i] for i in range(1, 8)}
    sold = d[:, -182:] > 0
    f["days_since_sale"] = np.where(sold.any(1), sold[:, ::-1].argmax(1), 182)
    f["zero_days_28"] = (d[:, -28:] == 0).mean(1)
    weeks = d[:, -35:].reshape(len(d), 5, 7)
    f["last_3_days_vs_usual"] = ratio(weeks[:, 4, 4:].sum(1), weeks[:, :4, 4:].sum(2).mean(1))
    recent = d[:, -56:].reshape(len(d), 8, 7).sum(1)
    f["weekend_share"] = ratio(recent[:, :2].sum(1), recent.sum(1))
    return pd.DataFrame({c: np.asarray(v, np.float32) for c, v in f.items()})


def nearby_features(full: Panel, origin: int) -> pd.DataFrame:
    """Recent sales of the same product in its state, and in all the other stores."""
    p = cut(full, origin)
    item, state = (pd.factorize(p.keys[c])[0] for c in ("item_id", "state_id"))
    f = {}
    for n in (1, 4):
        m = row_mean(p.sales[:, -n:])
        f[f"state_mean_{n}"] = group_mean(m, item * 10 + state)
        ok = ~np.isnan(m)
        total, count = np.bincount(item, np.nan_to_num(m))[item] - np.nan_to_num(m), np.bincount(item, ok)[item] - ok
        f[f"others_mean_{n}"] = ratio(total, count.astype(float))
    f["others_shift"] = ratio(f["others_mean_1"], f["others_mean_4"])
    return pd.DataFrame({c: np.asarray(v, np.float32) for c, v in f.items()})


def target_features(full: Panel, origin: int, horizon: int, future_price: bool = False) -> pd.DataFrame:
    """Features about the week being forecast: its calendar, and the same time last year."""
    if not 1 <= horizon <= 4:
        raise ValueError("Horizon must be 1 to 4 weeks")
    p, target = cut(full, origin), origin + horizon
    day = full.calendar.loc[target]
    k = p.keys
    state = k["state_id"].to_numpy()
    snap = full.calendar[[f"snap_{s}" for s in STATES]].to_numpy(float)
    column = np.array([STATES.index(s) for s in state])
    f = {c: np.full(len(k), day[c]) for c in ("week_of_year", "month", "day_of_month", "event_count", "christmas_week",
                                              "week_before_christmas", "week_before_easter")}
    f["snap_days"] = snap[target - 1][column]
    f["snap_vs_last_4"] = f["snap_days"] - snap[origin - 4:origin].mean(0)[column]
    f["snap_vs_last_week"] = f["snap_days"] - snap[origin - 1][column]
    y, year_ago = p.sales, target - 52                   # year_ago is at least 48 weeks before the origin
    blank = np.full(len(k), np.nan)
    f["lag_52"] = y[:, year_ago - 1] if year_ago >= 1 else blank
    # How much the whole department in this state moved at this time last year
    f["season_last_year"] = blank
    if origin - 52 - 3 >= 1:
        group = pd.factorize(k["state_id"] + k["dept_id"])[0]
        base = y[:, origin - 52 - 4:origin - 52]
        then = y[:, year_ago - 1]
        both = ~np.isnan(then) & ~np.isnan(base).any(1)  # only lines on sale in both periods
        total = lambda v: np.bincount(group, np.where(both, np.nan_to_num(v), 0))
        f["season_last_year"] = ratio(total(then), total(base.mean(1)))[group]
    if future_price:                                     # only for measuring what knowing the price is worth
        f["target_price"] = full.price[:, target - 1]
        f["target_price_change"] = ratio(f["target_price"], p.price[:, -1])
    return pd.DataFrame({c: np.asarray(v, np.float32) for c, v in f.items()})


def line_scale(f: pd.DataFrame) -> np.ndarray:
    """Usual weekly sales of each line, without gaps. Used to put fast and slow sellers on one scale."""
    s = f["clean_mean_13"].fillna(f["clean_mean_52"]).fillna(f["level_before_gap"]).fillna(f["mean_52"])
    return np.maximum(s.fillna(0).to_numpy(float), 0.1)
