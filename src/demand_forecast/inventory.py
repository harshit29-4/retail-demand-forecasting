"""Phase 12: weekly ordering simulation.

Timing: stores count stock and order at the end of each week. An order placed at the end
of week t with a lead time of L weeks is on the shelf at the start of week t + L + 1. The
order must therefore cover L + 1 weeks of demand, called the protection period.
"""
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np


@dataclass
class SimulationResult:
    lost: np.ndarray       # units short, per series and week
    on_hand: np.ndarray    # stock left at the end of the week
    demand: np.ndarray
    ordered: np.ndarray | None = None      # units ordered at the end of the week


def simulate(demand, target, start_stock, lead_time, case_pack=1, min_order_cases=1) -> SimulationResult:
    """`target` is the stock level (on hand plus on order) to order up to each week."""
    demand, target = np.asarray(demand, float), np.asarray(target, float)
    n, weeks = demand.shape
    stock = np.asarray(start_stock, float).copy()
    arrivals = np.zeros((n, weeks + lead_time + 1))
    lost, on_hand, ordered = (np.zeros((n, weeks)) for _ in range(3))
    for t in range(weeks):
        stock += arrivals[:, t]
        sold = np.minimum(stock, demand[:, t])
        lost[:, t] = demand[:, t] - sold
        stock -= sold
        on_hand[:, t] = stock
        on_order = arrivals[:, t + 1:].sum(axis=1)
        need = np.maximum(target[:, t] - stock - on_order, 0)
        cases = np.ceil(need / case_pack)
        cases = np.where(cases > 0, np.maximum(cases, min_order_cases), 0)
        ordered[:, t] = cases * case_pack
        arrivals[:, t + lead_time + 1] += ordered[:, t]
    return SimulationResult(lost, on_hand, demand, ordered)


def average_forecast(sales: np.ndarray, t: int) -> np.ndarray:
    """4-week average known at the end of column t."""
    return np.nanmean(sales[:, max(0, t - 3):t + 1], axis=1)


def forecast_targets(sales, first, last, lead_time, service_level, history=52):
    """Expected demand over the protection period plus safety stock, for each order week.

    Safety stock = z * standard deviation of the TOTAL forecast error over that period,
    measured only on past forecasts whose outcome was already known.
    """
    period = lead_time + 1
    z = NormalDist().inv_cdf(service_level)
    start = first - history - period
    forecasts = {t: average_forecast(sales, t) for t in range(start, last + 1)}
    errors = {t: sales[:, t + 1:t + 1 + period].sum(axis=1) - period * forecasts[t]
              for t in range(start, last - period + 1)}
    targets = []
    for t in range(first, last + 1):
        known = np.column_stack([errors[s] for s in range(t - period - history + 1, t - period + 1)])
        targets.append(period * forecasts[t] + z * known.std(axis=1, ddof=1))
    return np.maximum(np.column_stack(targets), 0)


def fixed_targets(sales, first, last, weeks_of_cover):
    """A fixed rule: keep a set number of weeks of last year's average demand, never updated."""
    level = weeks_of_cover * sales[:, first - 51:first + 1].mean(axis=1)
    return np.repeat(level[:, None], last - first + 1, axis=1)


def summarise(result: SimulationResult, price, warmup, margin, holding_rate) -> dict:
    """Costs are simulated and depend on the placeholder margin and holding rate."""
    lost, stock, demand = (x[:, warmup:] for x in (result.lost, result.on_hand, result.demand))
    weeks = demand.shape[1]
    unit_cost = price * (1 - margin)
    return {
        "demand_units": demand.sum(), "lost_units": lost.sum(),
        "unmet_demand": lost.sum() / demand.sum(),
        "weeks_without_stockout": float((lost == 0).mean()),
        "average_stock_units": stock.sum() / weeks,
        "weeks_of_stock": stock.sum() / demand.sum(),
        "holding_cost": float((stock.sum(axis=1) * unit_cost).sum() * holding_rate / 52),
        "lost_margin": float((lost.sum(axis=1) * price * margin).sum()),
    }
