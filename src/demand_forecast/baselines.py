"""Phase 9: six simple forecasts.

Each function gets `history`: one row per series, one column per week, ending at the
forecast origin. Weeks before a product's launch are blank (NaN). Each returns one
column per week ahead. The functions never receive data from after the origin.
"""
import numpy as np
import pandas as pd


def _repeat(values: pd.Series, horizon: int) -> np.ndarray:
    return np.repeat(values.to_numpy(float)[:, None], horizon, axis=1)


def last_week(history, dept, horizon):
    return _repeat(history.iloc[:, -1], horizon)


def average_4_weeks(history, dept, horizon):
    return _repeat(history.iloc[:, -4:].mean(axis=1), horizon)


def same_week_last_year(history, dept, horizon):
    """52 weeks before each target week. Newer products use their 4-week average."""
    n = history.shape[1]
    last_year = history.iloc[:, n - 52:n - 52 + horizon].to_numpy(float)
    return np.where(np.isnan(last_year), average_4_weeks(history, dept, horizon), last_year)


def department_median(history, dept, horizon):
    recent = history.iloc[:, -4:].mean(axis=1)
    return _repeat(recent.groupby(dept).transform("median"), horizon)


def product_store_average(history, dept, horizon):
    return _repeat(history.mean(axis=1), horizon)


def always_zero(history, dept, horizon):
    return np.zeros((len(history), horizon))


BASELINES = {
    "Last week": last_week,
    "4-week average": average_4_weeks,
    "Same week last year": same_week_last_year,
    "Department median": department_median,
    "Product-store average": product_store_average,
    "Always zero": always_zero,
}
