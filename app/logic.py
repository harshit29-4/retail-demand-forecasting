"""The numbers behind each page. No Streamlit in here, so that the tests can check it on its own."""
from functools import cache
from pathlib import Path

import pandas as pd

DATA = Path(__file__).parent / "data"
MODEL, AVERAGE = "Locked model", "4-week average"
OURS = "Our forecast"
STATES = {"CA": "California", "TX": "Texas", "WI": "Wisconsin"}
SPEEDS = {"high": "Fast sellers", "low": "Slow sellers"}
PERIODS = {"All 32 weeks": None, "Weeks 246 to 265": "validation", "Weeks 266 to 277": "test"}
LAST, TEST = 277, 266       # last full week, first week of the final test
CELL = ["store_id", "dept_id", "speed"]


@cache
def load(name: str) -> pd.DataFrame:
    """Do not change the result in place: every visitor shares it."""
    t = pd.read_csv(DATA / f"{name}.csv")
    return t.assign(week_start=pd.to_datetime(t["week_start"])) if "week_start" in t else t


@cache
def week_dates() -> pd.Series:
    return load("weekly").drop_duplicates("week").set_index("week")["week_start"]


def pick(t: pd.DataFrame, f: dict) -> pd.DataFrame:
    """Rows of the chosen state, store, department and speed. A filter the table has no column for is skipped."""
    for key, column in (("store", "store_id"), ("dept", "dept_id"), ("speed", "speed")):
        if f.get(key) and column in t:
            t = t[t[column] == f[key]]
    return t[t["store_id"].str[:2] == f["state"]] if f.get("state") else t


def name(f: dict) -> str:
    parts = [SPEEDS.get(f.get("speed"), "").lower(), f.get("dept"), f.get("store") or STATES.get(f.get("state"))]
    text = ", ".join(p for p in parts if p)
    return text[:1].upper() + text[1:] if text else "All food"


def years(sales: pd.DataFrame, column: str, by: str | None = None) -> pd.DataFrame:
    """This year (last 52 weeks), last year, change and growth. One row for each group, or one row in all."""
    group = sales[by] if by else pd.Series("all", index=sales.index)
    t = pd.DataFrame({"now": sales[column].where(sales["week"] > LAST - 52, 0).groupby(group).sum(),
                      "before": sales[column].where(sales["week"].between(LAST - 103, LAST - 52), 0).groupby(group).sum()})
    return t.assign(change=t["now"] - t["before"], growth=t["now"] / t["before"] - 1)


def errors(forecast: pd.DataFrame, level: str = "product") -> dict:
    """Error and bias on the final test weeks. Misses cancel out inside a department or a store, not between them."""
    t = forecast[forecast["week"] >= TEST]
    sold = t["sold"].sum()
    if level == "product":
        miss = t[["model_miss", "average_miss"]].sum()
        ours, simple = miss["model_miss"], miss["average_miss"]
    else:
        g = t.groupby(["week", "store_id"] + (["dept_id"] if level == "department" else []))[["sold", "model", "average"]].sum()
        ours, simple = (g["model"] - g["sold"]).abs().sum(), (g["average"] - g["sold"]).abs().sum()
    return {"ours": ours / sold, "average": simple / sold, "bias": t["model"].sum() / sold - 1, "inside": t["inside_range"].sum() / t["forecasts"].sum()}


def stock(t: pd.DataFrame, rule: str, target: float, margin: float, period: str | None = None) -> dict:
    """Simulated results of one ordering rule at one service target. Money is at cost, a year at a time."""
    t = t[(t["rule"] == rule) & (t["service_target"] == target)]
    t = t[t["period"] == period] if period else t
    weeks, q = t.drop_duplicates("period")["weeks"].sum(), t[["units_wanted", "units_short", "stock_weeks", "stock_value", "lost_value"]].sum()
    return {"rule": rule, "target": target, "met": 1 - q["units_short"] / q["units_wanted"], "weeks_of_stock": q["stock_weeks"] / q["units_wanted"],
            "stock": q["stock_value"] / weeks * (1 - margin), "margin_lost": q["lost_value"] / weeks * 52 * margin}


def targets(t: pd.DataFrame) -> list[float]:
    return sorted(t["service_target"].unique())


def saving(t: pd.DataFrame, target: float, margin: float, period: str | None = None) -> float | None:
    """How much less stock our forecast needs to meet the share of demand the 4-week average meets at this target."""
    simple = stock(t, AVERAGE, target, margin, period)
    curve = sorted((stock(t, MODEL, x, margin, period) for x in targets(t)), key=lambda p: p["met"])
    for a, b in zip(curve, curve[1:]):
        if a["met"] <= simple["met"] <= b["met"] and b["met"] > a["met"]:
            return 1 - (a["stock"] + (b["stock"] - a["stock"]) * (simple["met"] - a["met"]) / (b["met"] - a["met"])) / simple["stock"]
    return None


def steps(t: pd.DataFrame, margin: float, holding: float, period: str | None = None) -> pd.DataFrame:
    """What each step up in the service target earns and costs in a year."""
    points = [stock(t, MODEL, x, margin, period) for x in (0.85, 0.90, 0.95, 0.98, 0.99)]
    rows = [{"from": a["target"], "to": b["target"], "extra_margin": a["margin_lost"] - b["margin_lost"], "extra_holding": (b["stock"] - a["stock"]) * holding} for a, b in zip(points, points[1:])]
    out = pd.DataFrame(rows)
    return out.assign(left_over=out["extra_margin"] - out["extra_holding"], pays=out["extra_margin"] > out["extra_holding"])


def best_target(s: pd.DataFrame) -> float | None:
    """The last target before the first step that does not pay."""
    good = s[s["pays"].cumprod().astype(bool)]
    return None if good.empty else good["to"].iloc[-1]


def flagged_stores(a: pd.DataFrame) -> list[str]:
    """Stores where all 3 departments are past at least one limit, worst first."""
    g = a.groupby("store_id")["flags"].agg(["min", "sum", "size"])
    return g[(g["min"] > 0) & (g["size"] == 3)].sort_values("sum", ascending=False).index.tolist()


def joined(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
