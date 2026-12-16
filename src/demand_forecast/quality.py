"""Phase 4: data quality checks. Any failed check stops the pipeline."""
import csv

import pandas as pd

from .config import RAW, REPORTS, md_table


def raw_total(category: str, stores: list[str]) -> int:
    """Add up units straight from the raw file, without using the database."""
    total = 0
    with open(RAW / "m5" / "sales_train_evaluation.csv", newline="") as f:
        rows = csv.reader(f)
        head = next(rows)
        cat, store, first = head.index("cat_id"), head.index("store_id"), head.index("d_1")
        for r in rows:
            if r[cat] == category and r[store] in stores:
                total += sum(map(int, r[first:]))
    return total


def run_checks(con, cfg: dict, stores: list[str]) -> pd.DataFrame:
    one = lambda sql: con.execute(sql).fetchone()[0]
    raw = raw_total(cfg["scope"]["category"], stores)
    db = one("SELECT sum(units) FROM fact_sales_daily")
    zero_checks = [
        ("Missing calendar dates", "SELECT max(date) - min(date) + 1 - count(*) FROM dim_date"),
        ("Missing days in a product-store series",
         "SELECT count(*) FROM (SELECT count(*) n FROM fact_sales_daily GROUP BY item_id, store_id) "
         "WHERE n <> (SELECT count(DISTINCT date) FROM fact_sales_daily)"),
        ("Duplicate product, store and day rows",
         "SELECT count(*) - count(DISTINCT (item_id, store_id, date)) FROM fact_sales_daily"),
        ("Duplicate product, store and week prices",
         "SELECT count(*) - count(DISTINCT (item_id, store_id, week)) FROM fact_price_weekly"),
        ("Duplicate product keys", "SELECT count(*) - count(DISTINCT item_id) FROM dim_product"),
        ("Stores listed with more than one state", "SELECT count(*) - count(DISTINCT store_id) FROM dim_store"),
        ("Negative or blank quantities",
         "SELECT count(*) FROM fact_sales_daily WHERE units IS NULL OR units < 0"),
        ("Zero, negative or blank prices",
         "SELECT count(*) FROM fact_price_weekly WHERE sell_price IS NULL OR sell_price <= 0"),
        ("Sales rows with an unknown product or store",
         "SELECT count(*) FROM fact_sales_daily s LEFT JOIN dim_product p USING (item_id) "
         "LEFT JOIN dim_store t USING (store_id) WHERE p.item_id IS NULL OR t.store_id IS NULL"),
        ("Units sold in weeks with no price",
         "SELECT coalesce(sum(s.units), 0) FROM fact_sales_daily s "
         "ANTI JOIN fact_price_weekly p USING (item_id, store_id, week)"),
    ]
    rows = [("Units in database minus units in raw file", db - raw)]
    rows += [(name, one(sql)) for name, sql in zero_checks]
    checks = pd.DataFrame(rows, columns=["Check (should be 0)", "Found"])
    checks["Result"] = checks["Found"].eq(0).map({True: "pass", False: "FAIL"})
    return checks


def review_items(con) -> pd.DataFrame:
    """Things that are allowed but need a decision."""
    one = lambda sql: con.execute(sql).fetchone()[0]
    return pd.DataFrame([
        ("Product-store series with a price below $0.50 at some point",
         one("SELECT count(DISTINCT (item_id, store_id)) FROM fact_price_weekly WHERE sell_price < 0.5"),
         "Accept. Price does not feed the simple forecasts. Review before building price features"),
        ("Series with a price below 20% of their usual price",
         one("SELECT count(*) FROM (SELECT min(sell_price) lo, median(sell_price) mid "
             "FROM fact_price_weekly GROUP BY item_id, store_id) WHERE lo < 0.2 * mid"),
         "Flag. Review before building price features"),
        ("Largest units for one product in one day",
         one("SELECT max(units) FROM fact_sales_daily"), "Accept. No evidence that it is an error"),
        ("Units sold on the five Christmas Days",
         one("SELECT sum(units) FROM fact_sales_daily WHERE month(date) = 12 AND day(date) = 25"),
         "Accept. Stores are effectively closed, so that week is lower"),
    ], columns=["Finding", "Count", "Decision"])


def write_report(checks: pd.DataFrame, review: pd.DataFrame, stores: list[str]) -> None:
    (REPORTS / "data_quality_report.md").write_text(
        "# Data quality report\n\n"
        f"Created by `run_pipeline.py`. Stores: {', '.join(stores)}.\n\n"
        "## Checks\n\n" + md_table(checks) +
        "\n\n## Reviewed and decided\n\n" + md_table(review) + "\n", encoding="utf-8")


def run(con, cfg: dict, stores: list[str]) -> pd.DataFrame:
    checks = run_checks(con, cfg, stores)
    write_report(checks, review_items(con), stores)
    failed = checks[checks["Result"] == "FAIL"]
    if len(failed):
        raise ValueError("Data quality checks failed:\n" + failed.to_string(index=False))
    return checks
