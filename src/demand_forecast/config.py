"""Settings and folder paths shared by every step."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
METRICS = ROOT / "outputs" / "metrics"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
DATABASE = INTERIM / "retail.duckdb"


def load_config() -> dict:
    return yaml.safe_load((ROOT / "config" / "config.yaml").read_text(encoding="utf-8"))


def last_validation_week(cfg: dict) -> int:
    """Weeks after this one belong to the final test and must stay unseen."""
    return max(cfg["splits"]["validation_origins"]) + cfg["forecast"]["horizon_weeks"]


def md_table(df) -> str:
    """Format a DataFrame as a Markdown table."""
    rows = [list(map(str, df.columns)), ["---"] * len(df.columns)]
    rows += [[str(v) for v in row] for row in df.itertuples(index=False)]
    return "\n".join("| " + " | ".join(r) + " |" for r in rows)
