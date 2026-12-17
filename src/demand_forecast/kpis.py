"""Phase 13: business KPIs in SQL. The queries are in sql/05_kpis.sql, the definitions in docs/kpi_definitions.md.

python -m demand_forecast.kpis

Reads the database, the locked forecasts and the saved stock simulation. Nothing is refitted or simulated again.
"""
import duckdb
import pandas as pd

from . import segments
from .config import DATABASE, METRICS, ROOT, load_config
from .stock import AVERAGE, MODEL, SAVED, rates
from .train import FORECASTS

SQL = ROOT / "sql" / "05_kpis.sql"
KEYS = ["item_id", "store_id", "week"]


def load_scored() -> pd.DataFrame:
    """Every locked forecast of weeks 242 to 277 next to the 4-week average and what was sold."""
    cols = [*KEYS, "dept_id", "model", "average", "low", "high", "actual"]
    test = pd.read_parquet(FORECASTS / "final_test_scored.parquet").rename(columns={"locked": "model"})
    earlier = pd.read_parquet(FORECASTS / "final_validation.parquet").rename(columns={"forecast": "model"})
    simple = pd.read_parquet(FORECASTS / "baselines_all_stores.parquet", filters=[("model", "==", AVERAGE)])
    earlier = earlier.merge(simple[[*KEYS, "forecast"]].rename(columns={"forecast": "average"}), on=KEYS, validate="1:1")
    both = pd.concat([earlier[cols], test[cols]], ignore_index=True)
    if both[cols].isna().any().any() or both.duplicated(KEYS).any() or (both[["model", "average", "low"]] < 0).any().any():
        raise SystemExit("A forecast is missing, repeated or negative")
    return both


def analyse(con: duckdb.DuckDBPyConnection, tables: dict[str, pd.DataFrame], cfg: dict) -> dict[str, pd.DataFrame]:
    """`con` needs the star schema attached as `db`."""
    speed, (first, last) = cfg["segments"]["high_velocity_units"], cfg["segments"]["velocity_weeks"]
    for name, value in {"last_week": cfg["calendar"]["complete_weeks"], "high_units": float(speed), "speed_from": first, "speed_to": last,
                        "test_from": min(cfg["splits"]["test_origins"]) + 1}.items():
        con.execute(f"SET VARIABLE {name} = {value}")
    for name, t in tables.items():
        con.register(name, t)
    out = {}
    for name, body in segments.blocks(SQL.read_text(encoding="utf-8")):
        if name:
            out[name] = con.execute(body).df()
        else:
            con.execute(body)
    return out


def checks(con: duckdb.DuckDBPyConnection, out: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """Each KPI table against a number made somewhere else in the project."""
    one = lambda q: con.execute(q).fetchall()[0][0]
    last = cfg["calendar"]["complete_weeks"]
    weekly, growth, sources, split = out["weekly"], out["growth"], out["growth_sources"], out["price_and_volume"]
    food = growth[growth["level"] == "All food"].iloc[0]
    everything = split[split["store_id"] == "All stores"].iloc[0]
    levels = pd.read_csv(METRICS / "final_test_levels.csv")
    levels = levels[levels["speed"] == "all"].pivot(index="level", columns="version", values="wape")
    curves = pd.read_csv(METRICS / "stock_curves.csv")
    curves = curves[(curves["speed"] == "all") & curves["rule"].isin([MODEL, AVERAGE])].set_index(["rule", "service_target", "period"]).sort_index()
    stock = out["stock"].groupby(["rule", "service_target", "period"])[["units_wanted", "units_short", "stock_weeks"]].sum()
    rows = [("Units: KPI table against raw daily sales", weekly["units"].sum(), one(f"SELECT SUM(units) FROM db.fact_sales_daily WHERE week <= {last}"), 0)]
    rows += [(f"Units this year: sum by {level.lower()} against all food", growth.loc[growth["level"] == level, "units"].sum(), food["units"], 0)
             for level in ("State", "Store", "Department", "Store and department")]
    rows += [("Growth by source adds up to the change in units", sources.loc[(sources["store_id"] == "All stores") & (sources["dept_id"] == "All departments") & (sources["speed"] == "all"), "change"].sum(), food["units"] - food["units_last_year"], 0),
             ("Price and quantity parts add up to the change in value", everything["from_prices"] + everything["from_quantities"], food["value"] - food["value_last_year"], 0.01),
             ("Units sold in the forecast table against raw daily sales, weeks 242 to 277", out["forecast"]["sold"].sum(),
              one(f"SELECT SUM(units) FROM db.fact_sales_daily WHERE week BETWEEN 242 AND {last}"), 0)]
    for r in out["forecast_levels"].itertuples():
        name = r.level[3:]
        name = {"One product in one store": next(n for n in levels.index if "product in one store" in n.lower())}.get(name, name)
        rows += [(f"Model error, {r.level[3:].lower()}, against the final test", r.model_error, levels.loc[name, "locked"], 1e-6),
                 (f"4-week average error, {r.level[3:].lower()}, against the final test", r.average_error, levels.loc[name, "average"], 1e-6)]
    for rule in (MODEL, AVERAGE):
        s = stock.loc[(rule, 0.95, "test")]
        rows.append((f"Simulated demand met, {rule.lower()}, against Phase 12", 1 - s["units_short"] / s["units_wanted"], curves.loc[(rule, 0.95, "test"), "demand_met"], 1e-6))
    t = pd.DataFrame(rows, columns=["check", "kpi", "expected", "allowed_difference"])
    t["passed"] = (t["kpi"].astype(float) - t["expected"].astype(float)).abs() <= t["allowed_difference"]
    return t


def main() -> None:
    cfg = load_config()
    stock = {n: pd.read_parquet(SAVED[n]) for n in ("stock_lines", "stock_runs", "stock_keys", "sim_inventory")}
    runs = stock["stock_runs"]
    chosen = runs[(runs["scenario"] == "Base") & (runs["rule"] == MODEL) & (runs["service_target"] == cfg["inventory"]["service_level"]["base"])]["run"].iloc[0]
    tables = {"scored": load_scored(), "stock_lines": stock["stock_lines"], "stock_runs": runs, "stock_keys": stock["stock_keys"].reset_index(names="line"), "rates": rates(cfg),
              "risk": pd.read_csv(METRICS / "stock_risk_lines.csv"), "detail": stock["sim_inventory"].query("run == @chosen")}
    con = duckdb.connect()
    con.execute("SET memory_limit = '6GB'")
    con.execute(f"ATTACH '{DATABASE.as_posix()}' AS db (READ_ONLY)")
    if con.execute("SELECT COUNT(*) FROM db.dim_store").fetchall()[0][0] != len(cfg["scope"]["stores"]):
        raise SystemExit("The database does not hold all stores. Run run_pipeline.py --all-stores first")
    out = analyse(con, tables, cfg)
    out["checks"] = checks(con, out, cfg)
    con.close()
    for name, t in out.items():
        t.to_csv(METRICS / f"kpi_{name}.csv", index=False)
        print(f"kpi_{name}.csv: {len(t):,} rows")
    if not out["checks"]["passed"].all():
        raise SystemExit(out["checks"][~out["checks"]["passed"]].to_string())
    print(f"All {len(out['checks'])} checks passed")


if __name__ == "__main__":
    main()
