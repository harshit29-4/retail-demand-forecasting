"""Phase 13: build dashboard/index.html, one file that opens with a double-click. The page itself is dashboard/template.html.

python -m demand_forecast.dashboard

It reads only the small summary tables in outputs/metrics/. No raw M5 data goes in.
"""
import json

import pandas as pd

from .config import METRICS, ROOT, load_config

FOLDER = ROOT / "dashboard"
CELL = ["store_id", "dept_id", "speed"]


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(METRICS / f"{name}.csv")


def columns(t: pd.DataFrame, digits: int = 6) -> dict:
    """A table as lists, one per column. Blank cells become null."""
    t = t.copy()
    for c in t.select_dtypes("float"):
        t[c] = t[c].round(digits)
    return {c: [None if pd.isna(v) else v for v in t[c].tolist()] for c in t}


def cube(t: pd.DataFrame, cells: pd.DataFrame, index: str, values: list[str], digits: int = 0) -> dict:
    """values[column][cell][week], in the order of `cells`."""
    out = {}
    for v in values:
        wide = t.pivot(index=CELL, columns=index, values=v).reindex(pd.MultiIndex.from_frame(cells[CELL]))
        if wide.isna().any().any():
            raise SystemExit(f"{v} has gaps")
        wide = wide.round(digits)
        out[v] = (wide.astype(int) if digits == 0 else wide).to_numpy().tolist()
    return out


def collect() -> dict:
    cfg = load_config()
    weekly, forecast, stock = read("kpi_weekly"), read("kpi_forecast"), read("kpi_stock")
    cells = weekly[["state_id", *CELL]].drop_duplicates().sort_values(CELL).reset_index(drop=True)
    place = {tuple(k): i for i, k in enumerate(cells[CELL].itertuples(index=False))}
    stock["cell"] = [place[k] for k in stock[CELL].itertuples(index=False, name=None)]
    sources = read("kpi_growth_sources")
    sources = sources[(sources["store_id"] != "All stores") & (sources["dept_id"] != "All departments") & (sources["speed"] != "all")].copy()
    sources["cell"] = [place[k] for k in sources[CELL].itertuples(index=False, name=None)]
    snap, gain = read("patterns_snap"), read("stock_saving_range")
    reasons = read("final_test_error_segments")
    risk, watch = read("stock_risk_lines"), read("kpi_watch_lines")
    level = read("final_test_levels").query("speed == 'all' and version == 'matched'").set_index("level")["wape"]
    keep = ["week", "sold", "model", "low", "high", "stock", "short", "price_moved"]
    inv = cfg["inventory"]
    return {
        "cells": cells.values.tolist(),
        "week_start": weekly.drop_duplicates("week").sort_values("week")["week_start"].str[:10].tolist(),
        "first_forecast_week": int(forecast["week"].min()), "first_test_week": min(cfg["splits"]["test_origins"]) + 1,
        "sales": cube(weekly, cells, "week", ["units", "value", "lines_on_sale", "lines_without_sales", "price_changes"]),
        "forecast": cube(forecast, cells, "week", ["forecasts", "sold", "inside_range"]) | cube(forecast, cells, "week", ["model", "average", "model_miss", "average_miss"], 2),
        "stock": columns(stock[["cell", "rule", "service_target", "period", "weeks", "units_wanted", "units_short", "stock_weeks", "stock_value", "lost_value"]], 2),
        "sources": columns(sources[["cell", "source", "units", "units_last_year"]]),
        "snap": columns(snap[(snap["goods"] == "food") & (snap["method"] == "adjusted")][["state", "effect", "low", "high"]]),
        "events": columns(read("patterns_events")[["event", "when", "years", "adjusted", "low", "high"]]),
        "prices": columns(read("patterns_price_response")[["size", "changes", "effect", "low", "high"]]),
        "reasons": columns(reasons[reasons["grouping"] == "why"][["segment", "wape", "share_of_forecasts", "share_of_error"]]),
        "attention": columns(read("kpi_attention")), "saving": columns(gain),
        "risk": columns(risk), "matched": {"dept": level["One department in one store"], "store": level["One store"]},
        "watch": {int(p): columns(g[keep].astype({"price_moved": int}), 1) for p, g in watch.groupby("place")},
        "costs": {"margin": inv["gross_margin"], "holding": inv["holding_rate_per_year"]},
    }


def main() -> None:
    page = (FOLDER / "template.html").read_text(encoding="utf-8")
    data = json.dumps(collect(), separators=(",", ":"), allow_nan=False).replace("</", "<\\/")
    if page.count("/*DATA*/null") != 1:
        raise SystemExit("The template has lost its data marker")
    (FOLDER / "index.html").write_text(page.replace("/*DATA*/null", data), encoding="utf-8")
    print(f"dashboard/index.html: {(FOLDER / 'index.html').stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
