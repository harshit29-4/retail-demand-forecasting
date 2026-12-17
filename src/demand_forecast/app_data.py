"""Write the small files behind the Streamlit app to app/data/. They are safe to publish.

python -m demand_forecast.app_data

Kaggle's rules forbid passing the M5 data on. So every weekly figure is a total over at least 5 products (a few yearly
totals in sources.csv cover fewer). Weekly sales of a single product
become an index (usual week = 100), and no unit, price or money figure of a single product goes in.
"""
import json

import pandas as pd

from .config import METRICS, ROOT

FOLDER = ROOT / "app" / "data"
FEWEST = 5      # a total has to cover at least this many products, so that no row is one product's sales


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(METRICS / f"{name}.csv")


def index(watch: pd.DataFrame) -> pd.DataFrame:
    """Sales, forecast and range of each product as a share of its own average week, in whole points."""
    cols = ["sold", "model", "low", "high"]
    usual = watch.groupby("place")["sold"].transform("mean")
    out = watch[["place", "week", "price_moved"]].assign(short=watch["short"].fillna(0) > 0)
    for c in cols:
        out[c] = (watch[c] / usual * 100).round().astype("Int64")
    return out[["place", "week", *cols, "price_moved", "short"]]


def collect() -> dict[str, pd.DataFrame]:
    weekly, forecast, stock = read("kpi_weekly"), read("kpi_forecast"), read("kpi_stock")
    if min(weekly["lines_on_sale"].min(), forecast["forecasts"].min(), stock["lines"].min()) < FEWEST:
        raise SystemExit("A total covers too few products to publish")
    sources, snap, reasons, levels, risk = read("kpi_growth_sources"), read("patterns_snap"), read("final_test_error_segments"), read("final_test_levels"), read("stock_risk_lines")
    sources = sources[(sources["store_id"] != "All stores") & (sources["dept_id"] != "All departments") & (sources["speed"] != "all")]
    levels = levels[(levels["speed"] == "all") & levels["version"].isin(["locked", "average", "matched"])]
    return {
        "weekly": weekly.round({"value": 0}), "forecast": forecast.round({"model": 1, "average": 1, "model_miss": 1, "average_miss": 1}), "attention": read("kpi_attention"),
        "stock": stock[["rule", "service_target", "period", "store_id", "dept_id", "speed", "weeks", "units_wanted", "units_short", "stock_weeks", "stock_value", "lost_value"]].round({"stock_value": 1, "lost_value": 1}),
        "sources": sources[["store_id", "dept_id", "speed", "source", "units", "units_last_year"]], "saving": read("stock_saving_range"),
        "snap": snap[(snap["goods"] == "food") & (snap["method"] == "adjusted")][["state", "effect", "low", "high"]], "events": read("patterns_events")[["event", "when", "years", "adjusted", "low", "high"]],
        "prices": read("patterns_price_response")[["size", "changes", "effect", "low", "high"]], "levels": levels[["level", "version", "wape", "bias"]],
        "reasons": reasons[reasons["grouping"] == "why"][["segment", "share_of_forecasts", "share_of_error"]],
        "risk": risk[["place", "item_id", "store_id", "dept_id", "speed", "demand_met", "short_weeks", "suggested_action"]].round({"demand_met": 3}), "products": index(read("kpi_watch_lines")),
    }


def main() -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    out = collect()
    for old in FOLDER.glob("*"):
        old.unlink()
    for name, t in out.items():
        t.to_csv(FOLDER / f"{name}.csv", index=False)
        print(f"app/data/{name}.csv: {len(t):,} rows")
    print(json.dumps({"total_mb": round(sum(p.stat().st_size for p in FOLDER.glob("*.csv")) / 1e6, 2)}))


if __name__ == "__main__":
    main()
