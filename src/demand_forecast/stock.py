"""Phase 12: the stock simulation on the locked forecasts. The rules are in docs/stock_simulation_rules.md.

python -m demand_forecast.stock run       simulate every ordering rule and scenario, then write the tables. Needs stock_forecasts.py "weekly"
python -m demand_forecast.stock tables    redo only the tables from the saved simulation

Every result is simulated. M5 has no stock, cost or delivery records, and recorded sales stand in for demand.
Arrays have one row per line (a product in a store) and one column per week, where column 0 is week 1.
"""
import sys
from dataclasses import dataclass

import duckdb
import numpy as np
import pandas as pd

from . import backtest, segments
from .calibrate import MIN_GROUP, SIZE_EDGES
from .config import METRICS, PROCESSED, ROOT, load_config
from .features import Panel, gap_weeks, zero_run_state
from .inventory import simulate
from .stock_forecasts import HORIZONS, WARMUP, WEEKLY
from .train import FORECASTS

SQL = ROOT / "sql" / "08_stock_kpis.sql"
SAVED = {n: FORECASTS / f"{n}.parquet" for n in ("stock_lines", "stock_runs", "stock_keys", "sim_inventory")}
MODEL, AVERAGE, FIXED = "Locked model", "4-week average", "Fixed weeks of cover"
GROUPED = ", grouped safety stock"                 # the first version, see "Added after seeing results" in the rules
UNITS, BUSIEST, FLOOR = "Set number of units", "Busiest 3 weeks", "Locked model, at least 1 case"
LEVELS = [0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 0.98, 0.99]
COVERS, SHELF, LOOKBACKS = [2, 3, 4, 5, 6, 7, 8], [3, 6, 9, 12, 18, 24, 36], [13, 26, 52]
HISTORY = 52                                        # most order weeks of past errors behind each safety stock. The model only has them from WARMUP
GROUPED_HISTORY = 26
WARM_WEEKS = 4                                      # simulated but not scored
PROMO_EVERY = 8
GROUPS = 4 * (len(SIZE_EDGES) + 1)


@dataclass
class Data:
    """Everything the simulation reads. `forecasts` holds lines x order weeks x 4 weeks ahead, starting at order week WARMUP."""
    keys: pd.DataFrame                              # item_id, store_id, dept_id, state_id, velocity
    sales: np.ndarray
    price: np.ndarray
    forecasts: dict[str, np.ndarray]
    first: int                                      # first order week. Its order is the starting stock, the same for every rule
    last: int                                       # last week of demand
    split: int                                      # last validation week

    @property
    def order_weeks(self) -> range:
        return range(self.first, self.last)


def load() -> tuple[Data, dict]:
    cfg = load_config()
    start, last = cfg["inventory"]["simulation_weeks"]
    first = start - 1
    weekly = pd.read_parquet(PROCESSED / "weekly_sales.parquet", filters=[("week", "<=", last)])
    sales, info = backtest.sales_matrix(weekly, last)
    on_sale = sales[first].notna()
    old_enough = sales.loc[:, first - 25:first].notna().all(axis=1)
    selling = sales.loc[:, first - 12:first].sum(axis=1) > 0
    keep = old_enough & selling
    recent = sales.loc[:, first - 25:first].sum(axis=1)
    counts = {"lines_on_sale": int(on_sale.sum()), "too_new": int((on_sale & ~old_enough).sum()),
              "stopped_selling": int((old_enough & ~selling).sum()), "simulated": int(keep.sum()), "share_of_units": float(recent[keep].sum() / recent.sum())}
    speed = backtest.velocity(sales, cfg["segments"]["high_velocity_units"], cfg["segments"]["velocity_weeks"])
    keys = info.loc[keep, ["dept_id"]].join(speed).reset_index()
    keys["state_id"] = keys["store_id"].map(weekly.drop_duplicates("store_id").set_index("store_id")["state_id"])
    index = pd.MultiIndex.from_frame(keys[["item_id", "store_id"]])
    price = weekly.pivot(index=["item_id", "store_id"], columns="week", values="sell_price").reindex(index=index, columns=range(1, last + 1)).to_numpy(float)
    y = sales.loc[index].to_numpy()
    made = pd.read_parquet(WEEKLY).set_index(["order_week", "item_id", "store_id"])[HORIZONS]
    model = np.stack([made.loc[t].reindex(index).to_numpy() for t in range(WARMUP, last)], axis=1)
    if np.isnan(model).any() or np.isnan(y[:, first - 25:]).any() or np.isnan(price[:, first:]).any():
        raise SystemExit("A forecast, sale or price is missing")
    return Data(keys, y, price, {MODEL: model, AVERAGE: average(y, last)}, first, last, max(cfg["splits"]["validation_origins"]) + 4), counts


def average(sales: np.ndarray, last: int) -> np.ndarray:
    """The 4-week average from each order week, the same for all 4 weeks ahead."""
    return np.stack([np.repeat(sales[:, t - 4:t].mean(1)[:, None], 4, axis=1) for t in range(WARMUP, last)], axis=1)


# Safety stock from past errors
def gaps_known_at(sales: np.ndarray, week: int, weeks: int) -> np.ndarray:
    """Weeks that look like an empty shelf, judged at the end of `week`. Covers the last `weeks` weeks."""
    y = sales[:, :week].astype(np.float32)
    return gap_weeks(Panel(None, y, None, None, *zero_run_state(y)), weeks, "unlikely")


def group_of(forecast: np.ndarray, recent: np.ndarray) -> np.ndarray:
    """Forecast size and unsteadiness, as in the model's likely range. `forecast` is units a week."""
    mean = np.nanmean(recent, axis=1)
    variation = np.divide(np.nanstd(recent, axis=1), mean, out=np.ones(len(mean)), where=mean > 0)
    return np.searchsorted(SIZE_EDGES, forecast, side="right") * 4 + np.searchsorted([0.35, 0.6, 1.0], variation, side="right")


def error_targets(d: Data, source: str, lead: int, levels: list[float]) -> np.ndarray:
    """Stock target for each line, order week and service level: forecast + spread x factor.

    Spread is the standard deviation of the line's own past errors, each over the whole period (delivery time plus 1 week).
    The factor is read from all lines' past errors, in units of their spread, so it needs no bell curve and adds back a low
    forecast. Only outcomes known in the order week are used. Periods that look like an empty shelf do not set the factor.
    """
    period = lead + 1
    expected = lambda t: d.forecasts[source][:, t - WARMUP, :period].sum(1) if source == MODEL else period * d.sales[:, t - 4:t].mean(1)
    start = WARMUP if source == MODEL else d.first - period - HISTORY + 1
    error = {t: d.sales[:, t:t + period].sum(1) - expected(t) for t in range(start, d.last - period)}
    out = np.empty((len(d.sales), len(d.order_weeks), len(levels)))
    for i, t in enumerate(d.order_weeks):
        past = range(max(start, t - period - HISTORY + 1), t - period + 1)
        e = np.column_stack([error[s] for s in past])
        spread = np.maximum(np.nanstd(e, axis=1, ddof=1), 0.5)
        gaps = gaps_known_at(d.sales, t, t - past[0])
        empty = np.column_stack([gaps[:, s - past[0]:s - past[0] + period].any(1) for s in past])
        factor = np.nanquantile(np.where(empty, np.nan, e / spread[:, None]), levels)
        out[:, i] = np.ceil(np.maximum(expected(t)[:, None] + spread[:, None] * factor, 0) - 1e-9)
    return out


def grouped_targets(d: Data, source: str, lead: int, levels: list[float]) -> np.ndarray:
    """The first version, kept for comparison: the level that covered that share of past cases among lines of similar size and unsteadiness.

    A case is demand over the whole period (delivery time plus 1 week) divided by its forecast.
    """
    period, f = lead + 1, d.forecasts[source]
    expected = {t: np.maximum(f[:, t - WARMUP, :period].sum(1), 0.05 * period) for t in range(WARMUP, d.last)}
    group = {t: group_of(expected[t] / period, d.sales[:, t - 26:t]) for t in range(WARMUP, d.last)}
    out = np.empty((len(d.sales), len(d.order_weeks), len(levels)))
    for i, t in enumerate(d.order_weeks):
        past = range(max(WARMUP, t - period - GROUPED_HISTORY + 1), t - period + 1)       # every outcome is known by week t
        empty = gaps_known_at(d.sales, t, t - past[0])
        ratios, groups = [], []
        for s in past:
            use = ~empty[:, s - past[0]:s - past[0] + period].any(1)
            ratios.append((d.sales[:, s:s + period].sum(1) / expected[s])[use])
            groups.append(group[s][use])
        table = quantile_table(np.concatenate(ratios), np.concatenate(groups), levels)
        out[:, i] = np.ceil(table[group[t]] * expected[t][:, None] - 1e-9)
    return out


def quantile_table(ratios: np.ndarray, groups: np.ndarray, levels: list[float]) -> np.ndarray:
    table = np.tile(np.quantile(ratios, levels), (GROUPS, 1))
    for g in np.unique(groups):
        mine = ratios[groups == g]
        if len(mine) >= MIN_GROUP:                                                # smaller groups borrow the spread of all lines
            table[g] = np.quantile(mine, levels)
    return table


# Simple rules
def fixed_cover(d: Data, weeks: float) -> np.ndarray:
    level = weeks * np.nanmean(d.sales[:, d.first - 52:d.first], axis=1)
    return np.repeat(np.ceil(level - 1e-9)[:, None], len(d.order_weeks), axis=1)


def busiest(d: Data, lookback: int, period: int) -> np.ndarray:
    """The highest total of `period` weeks in a row within the last `lookback` weeks."""
    out = []
    for t in d.order_weeks:
        x = np.nan_to_num(d.sales[:, t - lookback:t])
        out.append(np.lib.stride_tricks.sliding_window_view(x, period, axis=1).sum(2).max(1))
    return np.column_stack(out)


# Changed demand for the scenarios. Seeds are fixed, so every rule meets the same demand
def shock(demand: np.ndarray, change: float, seed: int) -> np.ndarray:
    """Each unit is copied or dropped at random, so that demand stays in whole units."""
    return demand + np.sign(change) * np.random.default_rng(seed).binomial(demand.astype(int), abs(change))


def promo_weeks(lines: int, weeks: int) -> np.ndarray:
    """True in the weeks a line is on offer: one week in 8, spread evenly over lines."""
    turn = np.random.default_rng(1).permutation(lines) % PROMO_EVERY
    return (np.arange(weeks)[None, :] % PROMO_EVERY) == turn[:, None]


def promote(demand: np.ndarray, on: np.ndarray, uplift: float, dip: float, seed: int) -> np.ndarray:
    """Extra units in offer weeks. `dip` is the share of them that comes out of the following week."""
    extra = np.where(on, np.random.default_rng(seed).poisson(uplift * demand), 0).astype(float)
    out = demand + extra
    out[:, 1:] = np.maximum(out[:, 1:] - np.round(dip * extra[:, :-1]), 0)
    return out


def promo_stock(d: Data, source: str, on: np.ndarray, uplift: float, period: int) -> np.ndarray:
    """Extra stock ordered in advance for offers inside the weeks each order must cover."""
    f, extra = d.forecasts[source], np.zeros(on.shape)
    for i, t in enumerate(d.order_weeks):
        for h in range(min(period, on.shape[1] - i)):
            extra[:, i] += on[:, i + h] * uplift * f[:, t - WARMUP, h]
    return np.ceil(extra - 1e-9)


def hidden_demand(sales: np.ndarray, weeks: int, seed: int) -> np.ndarray:
    """Recorded sales, plus demand put back in most weeks that look like empty shelves. Uses hindsight, for the scenario only."""
    y = sales.astype(np.float32)
    run, level = zero_run_state(y)
    empty = gap_weeks(Panel(None, y, None, None, run, level), y.shape[1], "unlikely")
    length = run.copy()
    for w in range(run.shape[1] - 2, -1, -1):
        length[:, w] = np.where((run[:, w] > 0) & (run[:, w + 1] > run[:, w]), length[:, w + 1], run[:, w])
    first_week = np.maximum(np.arange(y.shape[1])[None, :] - run, 0).astype(int)  # the same for every week of one run
    chance = np.take_along_axis(np.random.default_rng(seed).random(y.shape), first_week, axis=1)
    back = empty & (length <= 8) & (chance < 0.74)
    return np.where(back, np.random.default_rng(seed + 1).poisson(np.nan_to_num(level)), y)[:, -weeks:].astype(float)


def uplift_range() -> dict[str, tuple[float, float]]:
    """Low (strict) and high (main) lift for each discount, as measured in the fresh food data."""
    t = pd.read_csv(METRICS / "fresh_promo_uplift.csv").set_index("depth")
    return {k: (t.loc[k, "strict"], t.loc[k, "main"]) for k in ("10% to 20%", "20% to 30%", "30% to 40%")}


# Runs
class Simulation:
    def __init__(self, d: Data, cfg: dict):
        self.d, self.inv, self.demand = d, cfg["inventory"], d.sales[:, d.first:d.last]
        self.runs, self.lines, self.detail, self.targets = [], [], [], {}
        self.weeks = np.arange(d.first + 1, d.last + 1)
        self.periods = {"validation": (self.weeks > d.first + WARM_WEEKS) & (self.weeks <= d.split), "test": self.weeks > d.split}
        self.prices = d.price[:, d.first:d.last]

    def target(self, source: str, level: float, lead: int) -> np.ndarray:
        if (source, lead) not in self.targets:
            grouped = source.endswith(GROUPED)
            self.targets[source, lead] = (grouped_targets if grouped else error_targets)(self.d, source.removesuffix(GROUPED), lead, LEVELS)
        return self.targets[source, lead][:, :, LEVELS.index(level)]

    def run(self, scenario: str, rule: str, setting: str, target: np.ndarray, level: float | None = None, lead: int | None = None,
            demand: np.ndarray | None = None, case: int | None = None, cases: int | None = None, promo: np.ndarray | None = None, detail: bool = False) -> None:
        lead = self.inv["lead_time_weeks"]["base"] if lead is None else lead
        demand = self.demand if demand is None else demand
        case, cases = case or self.inv["case_pack"]["base"], cases or self.inv["min_order_cases"]["base"]
        start = self.target(AVERAGE, 0.95, lead)[:, 0]                            # the same for every rule
        orders = np.column_stack([target[:, 1:], target[:, -1:]])                 # column 0 of demand is the week after `first`. The last order never arrives
        r = simulate(demand, orders, start, lead, case, cases)
        n, count, period = len(self.runs), len(demand), lead + 1
        self.runs.append({"run": n, "scenario": scenario, "rule": rule, "setting": setting, "service_target": level, "lead_time": lead, "case_pack": case, "min_cases": cases})
        windows = lambda x: np.lib.stride_tricks.sliding_window_view(x, period, axis=1).sum(2)
        excess = np.maximum(r.on_hand - windows(np.pad(demand, ((0, 0), (0, period)), mode="edge"))[:, 1:], 0)   # more than sells before the next order arrives
        covered = np.zeros(demand.shape)                                          # did the target cover the weeks it was meant for? Booked in the last of them
        covered[:, lead:] = target[:, :demand.shape[1] - lead] >= windows(demand)
        for name, w in self.periods.items():
            on = w[None, :] & (promo if promo is not None else np.zeros(demand.shape, bool))
            t = {k: x[:, w].sum(1) for k, x in {
                "demand": demand, "lost": r.lost, "stock": r.on_hand, "short_weeks": r.lost > 0, "orders": r.ordered > 0, "excess": excess, "covered": covered,
                "demand_value": demand * self.prices, "lost_value": r.lost * self.prices, "stock_value": r.on_hand * self.prices}.items()}
            t |= {"promo_demand": (demand * on).sum(1), "promo_lost": (r.lost * on).sum(1)}
            self.lines.append(pd.DataFrame({k: v.astype("float32") for k, v in t.items()}).assign(
                run=np.int16(n), line=np.arange(count, dtype="int32"), period=pd.Categorical([name] * count, ["validation", "test"]), weeks=np.int16(w.sum())))
        if detail:
            t = {"demand": demand, "lost": r.lost, "on_hand": r.on_hand, "ordered": r.ordered, "target": orders}
            self.detail.append(pd.DataFrame({k: v.ravel().astype("float32") for k, v in t.items()}).assign(
                run=np.int16(n), line=np.repeat(np.arange(count, dtype="int32"), demand.shape[1]), week=np.tile(self.weeks, count).astype("int16")))

    def by_forecast(self, scenario: str, levels: list[float], extra=None, lead: int | None = None, **more) -> None:
        for source in (AVERAGE, MODEL):
            for q in levels:
                target = self.target(source, q, lead or self.inv["lead_time_weeks"]["base"])
                self.run(scenario, source, f"{q:.0%}", target + (extra(source) if extra else 0), q, lead=lead, **more)


def run_all(d: Data, cfg: dict) -> Simulation:
    s, inv, seed = Simulation(d, cfg), cfg["inventory"], cfg["project"]["random_seed"]
    base, tested, best, case = inv["lead_time_weeks"]["base"], inv["service_level"]["test"], inv["service_level"]["base"], inv["case_pack"]["base"]
    # Service against stock for every rule
    for w in COVERS:
        s.run("Base", FIXED, f"{w} weeks", fixed_cover(d, w), detail=w == 5)
    for source in (AVERAGE, MODEL, AVERAGE + GROUPED, MODEL + GROUPED):
        for q in LEVELS:
            s.run("Base", source, f"{q:.0%}", s.target(source, q, base), q, detail=q in tested and not source.endswith(GROUPED))
    for u in SHELF:
        s.run("Base", UNITS, f"{u} units", np.full((len(d.sales), len(d.order_weeks)), float(u)))
    for n in LOOKBACKS:
        s.run("Base", BUSIEST, f"of the last {n}", busiest(d, n, base + 1))
    for q in LEVELS:
        s.run("Base", FLOOR, f"{q:.0%}", np.maximum(s.target(MODEL, q, base), case), q)
    # Scenarios
    for lead in inv["lead_time_weeks"]["test"]:
        if lead != base:
            s.by_forecast(f"Delivery in {lead} week{'s' if lead > 1 else ''}", LEVELS, lead=lead)
    for size in inv["case_pack"]["test"]:
        if size != case:
            s.by_forecast("Single units" if size == 1 else f"Cases of {size}", LEVELS, case=size)
    s.by_forecast("Minimum order of 2 cases", tested, cases=max(inv["min_order_cases"]["test"]))
    for change in inv["demand_shock"]:
        s.by_forecast(f"Demand {change:+.0%}", tested, demand=shock(s.demand, change, seed))
    s.by_forecast("Hidden demand", tested, demand=hidden_demand(d.sales, s.demand.shape[1], seed))
    on = promo_weeks(*s.demand.shape)
    for depth, (low, high) in uplift_range().items():
        planned = lambda source, lift=(low + high) / 2: promo_stock(d, source, on, lift, base + 1)
        for size, lift in (("low", low), ("high", high)):
            demand = promote(s.demand, on, lift, 0, seed)
            s.by_forecast(f"{depth} off, {size} lift, nothing extra ordered", [best], demand=demand, promo=on)
            s.by_forecast(f"{depth} off, {size} lift, extra ordered", [best], planned, demand=demand, promo=on)
        if depth == "20% to 30%":
            s.by_forecast(f"{depth} off, high lift, extra ordered, dip after", [best], planned, demand=promote(s.demand, on, high, 0.5, seed), promo=on)
    return s


# Tables
def rates(cfg: dict) -> pd.DataFrame:
    """Low, base and high costs. "worst" is the case least in favour of holding more stock."""
    i = cfg["inventory"]
    m, k, h = i["gross_margin"], i["lost_sale_margin_multiple"], i["holding_rate_per_year"]
    return pd.DataFrame([("low", min(m["test"]), min(k["test"]), min(h["test"])), ("base", m["base"], k["base"], h["base"]),
                         ("high", max(m["test"]), max(k["test"]), max(h["test"])), ("worst", min(m["test"]), min(k["test"]), max(h["test"]))],
                        columns=["costs", "margin", "lost_sale_multiple", "holding_rate"])


def analyse(tables: dict[str, pd.DataFrame], assumed: pd.DataFrame) -> dict[str, pd.DataFrame]:
    con = duckdb.connect()
    con.execute("SET memory_limit = '4GB'")
    for name, t in (tables | {"rates": assumed}).items():
        con.register(name, t)
    out = {}
    for name, body in segments.blocks(SQL.read_text(encoding="utf-8")):
        if name:
            out[name] = con.execute(body).df()
        else:
            con.execute(body)
    con.close()
    return out


def stock_at(met: np.ndarray, value: np.ndarray, wanted: np.ndarray) -> np.ndarray:
    """Stock value needed for a share of demand met, read from a rule's curve between its settings. One row per sample."""
    out = np.full(len(met), np.nan)
    for i in range(len(met)):
        o = np.argsort(met[i])
        if met[i][o[0]] <= wanted[i] <= met[i][o[-1]]:
            out[i] = np.interp(wanted[i], met[i][o], value[i][o])
    return out


def saving_range(lines: pd.DataFrame, runs: pd.DataFrame, keys: pd.DataFrame, samples: int = 500, seed: int = 42) -> pd.DataFrame:
    """How much less stock the model needs than the average at the same demand met. The range comes from resampling whole products."""
    base = runs[(runs["scenario"] == "Base") & runs["rule"].isin([MODEL, AVERAGE])]
    t = lines[lines["run"].isin(base["run"])].merge(keys.reset_index(names="line")[["line", "item_id", "velocity"]], on="line")
    rng, parts = np.random.default_rng(seed), []
    for period in ("validation", "test"):
        for speed in ("all", "high", "low"):
            u = t[(t["period"] == period) & ((speed == "all") | (t["velocity"] == speed))]
            g = u.astype({c: float for c in ("demand", "lost", "stock_value")}).groupby(["item_id", "run"])[["demand", "lost", "stock_value"]].sum().unstack()
            n = len(g)
            draws = np.vstack([np.ones(n), rng.multinomial(n, np.full(n, 1 / n), samples)])                   # the first row is the real sample
            total = {c: draws @ g[c].to_numpy() for c in ("demand", "lost", "stock_value")}
            met, at = 1 - total["lost"] / total["demand"], list(g["lost"].columns)
            pick = lambda rule: [at.index(r) for r in base[base["rule"] == rule]["run"]]
            reference = at.index(base[(base["rule"] == AVERAGE) & (base["service_target"] == 0.95)]["run"].iloc[0])
            need = stock_at(met[:, pick(MODEL)], total["stock_value"][:, pick(MODEL)], met[:, reference])
            saving = 1 - need / total["stock_value"][:, reference]
            parts.append({"period": period, "speed": speed, "demand_met": met[0, reference], "stock_saving": saving[0],
                          "low": np.nanquantile(saving[1:], 0.025), "high": np.nanquantile(saving[1:], 0.975), "samples": int(np.isfinite(saving[1:]).sum())})
    return pd.DataFrame(parts)


def write_tables() -> None:
    saved = {n: pd.read_parquet(p) for n, p in SAVED.items()}
    lines, runs, keys = saved["stock_lines"], saved["stock_runs"], saved["stock_keys"]
    out = analyse({"lines": lines, "runs": runs, "keys": keys.reset_index(names="line"), "detail": saved["sim_inventory"]}, rates(load_config()))
    out["saving_range"] = saving_range(lines, runs, keys)
    for name, t in out.items():
        t.to_csv(METRICS / f"stock_{name}.csv", index=False)
        print(f"stock_{name}.csv: {len(t):,} rows")


def main() -> None:
    if sys.argv[1:] == ["run"]:
        d, counts = load()
        pd.DataFrame([counts]).to_csv(METRICS / "stock_lines_used.csv", index=False)
        s = run_all(d, load_config())
        for name, t in zip(SAVED, (pd.concat(s.lines, ignore_index=True), pd.DataFrame(s.runs), d.keys, pd.concat(s.detail, ignore_index=True))):
            t.to_parquet(SAVED[name], index=False)
        print(f"{len(s.runs)} simulations of {len(d.keys):,} lines saved", flush=True)
    elif sys.argv[1:] != ["tables"]:
        raise SystemExit(__doc__)
    write_tables()


if __name__ == "__main__":
    main()
