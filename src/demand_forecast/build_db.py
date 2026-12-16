"""Phase 3: build the DuckDB star schema from the raw M5 files."""
import duckdb

from .config import DATABASE, RAW, ROOT


def run_sql(con: duckdb.DuckDBPyConnection, name: str) -> None:
    con.execute((ROOT / "sql" / name).read_text(encoding="utf-8"))


def build(cfg: dict, stores: list[str]) -> duckdb.DuckDBPyConnection:
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DATABASE))
    con.execute("SET VARIABLE raw_dir = ?", [(RAW / "m5").as_posix()])
    con.execute("SET VARIABLE category = ?", [cfg["scope"]["category"]])
    con.execute("SET VARIABLE stores = ?", [stores])
    run_sql(con, "01_dimensions.sql")
    run_sql(con, "02_facts.sql")
    return con
