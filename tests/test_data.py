"""Checks on the real weekly dataset. Skipped until run_pipeline.py has been run."""
import pandas as pd
import pytest

from demand_forecast.config import PROCESSED, REPORTS, last_validation_week, load_config

FILE = PROCESSED / "weekly_sales.parquet"
pytestmark = pytest.mark.skipif(not FILE.exists(), reason="run run_pipeline.py first")


@pytest.fixture(scope="module")
def weekly():
    return pd.read_parquet(FILE)


def test_one_row_per_product_store_week(weekly):
    assert not weekly.duplicated(["item_id", "store_id", "week"]).any()


def test_dates_match_the_plan(weekly):
    cfg = load_config()
    starts = weekly.groupby("week")["week_start"].first()
    assert str(starts.loc[1].date()) == "2011-01-29"
    assert (pd.Timestamp(cfg["calendar"]["last_complete_week_end"]) - starts.loc[277]).days == 6
    assert weekly["week"].max() == cfg["calendar"]["complete_weeks"]
    assert str(starts.loc[242].date()) == "2015-09-12"
    assert last_validation_week(cfg) == min(cfg["splits"]["test_origins"]) == 265


def test_target_is_complete(weekly):
    assert weekly["units_sold"].notna().all() and (weekly["units_sold"] >= 0).all()
    assert weekly["sell_price"].notna().all()


def test_log_matches_dataset(weekly):
    log = pd.read_csv(REPORTS / "transformation_log.csv")
    assert log["rows"].iloc[-1] == len(weekly)
    assert log["units"].iloc[-1] == weekly["units_sold"].sum()
