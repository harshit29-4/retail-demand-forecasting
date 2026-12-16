"""Phase 5: build the weekly dataset and log what each step keeps or removes."""
import pandas as pd

from .build_db import run_sql
from .config import PROCESSED, REPORTS


def prepare(con, cfg: dict) -> pd.DataFrame:
    weeks = cfg["calendar"]["complete_weeks"]
    con.execute("SET VARIABLE complete_weeks = ?", [weeks])
    run_sql(con, "03_weekly.sql")
    row = lambda sql: con.execute(sql).fetchone()
    log = pd.DataFrame([
        ("Daily sales", *row("SELECT count(*), sum(units) FROM fact_sales_daily")),
        ("Added up to weeks", *row("SELECT count(*), sum(units_sold) FROM weekly_all")),
        ("Dropped the incomplete last week",
         *row(f"SELECT count(*), sum(units_sold) FROM weekly_all WHERE week <= {weeks}")),
        ("Dropped weeks before a product was on sale",
         *row("SELECT count(*), sum(units_sold) FROM weekly_sales")),
    ], columns=["step", "rows", "units"]).astype({"rows": "int64", "units": "int64"})
    # Only the incomplete last week may remove units.
    if log["units"].iloc[0] != log["units"].iloc[1] or log["units"].iloc[2] != log["units"].iloc[3]:
        raise ValueError("Units were lost while building the weekly dataset:\n" + log.to_string())
    gaps = row("SELECT count(*) FROM (SELECT count(*) n, max(week) - min(week) + 1 AS span "
               "FROM weekly_sales GROUP BY item_id, store_id) WHERE n <> span")[0]
    if gaps:
        raise ValueError(f"{gaps} series have missing weeks")
    PROCESSED.mkdir(parents=True, exist_ok=True)
    weekly = con.execute("SELECT * FROM weekly_sales").df()
    weekly.to_parquet(PROCESSED / "weekly_sales.parquet", index=False)
    con.execute("SELECT * FROM zero_runs").df().to_parquet(PROCESSED / "zero_runs.parquet", index=False)
    log.to_csv(REPORTS / "transformation_log.csv", index=False)
    return weekly
