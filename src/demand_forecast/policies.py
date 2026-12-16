"""Run the stock simulation for each ordering policy on the validation weeks."""
import numpy as np
import pandas as pd

from .inventory import fixed_targets, forecast_targets, simulate, summarise


def eligible_series(sales: pd.DataFrame, origin: int, lead_time: int) -> tuple[pd.Series, dict]:
    """Keep products with enough history to measure forecast error, and that still sell."""
    first_needed = origin - 52 - 2 * (lead_time + 1) - 4
    has_history = sales.loc[:, first_needed:origin].notna().all(axis=1)
    selling = sales.loc[:, origin - 12:origin].sum(axis=1) > 0
    counts = {"all": len(sales), "too_new": int((~has_history).sum()),
              "stopped_selling": int((has_history & ~selling).sum()),
              "simulated": int((has_history & selling).sum())}
    return has_history & selling, counts


def compare(sales: pd.DataFrame, price: pd.Series, types: pd.Series, cfg: dict,
            lead_time: int, last_week: int) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    inv = cfg["inventory"]
    origin = min(cfg["splits"]["validation_origins"])
    keep, counts = eligible_series(sales, origin, max(inv["lead_time_weeks"]["test"]))
    units = sales[keep].loc[:, :last_week].to_numpy()
    price, types = price[keep].to_numpy(), types[keep].to_numpy()
    first, last = origin, last_week - 1     # column of week w is w - 1
    demand = units[:, first:last + 1]
    period = lead_time + 1
    base_level = inv["service_level"]["base"]

    policies = {}
    for level in inv["service_level"]["test"]:
        policies[("4-week average", f"{level:.0%} target")] = forecast_targets(units, first, last, lead_time, level)
    for extra in (0.5, 1, 2, 3):
        cover = period + extra
        policies[("Fixed rule", f"{cover:g} weeks of cover")] = fixed_targets(units, first - 1, last - 1, cover)

    # Every policy starts with the same stock and is scored after the same warm-up.
    start = np.ceil(forecast_targets(units, first - 1, first - 1, lead_time, base_level)[:, 0])
    rows, segment_rows = [], []
    for (policy, setting), target in policies.items():
        result = simulate(demand, target, start, lead_time,
                          inv["case_pack"]["base"], inv["min_order_cases"]["base"])
        args = (period, inv["gross_margin"]["base"], inv["holding_rate_per_year"]["base"])
        label = {"policy": policy, "setting": setting, "lead_time": lead_time}
        rows.append(label | summarise(result, price, *args))
        for kind in ("steady", "medium", "slow"):
            m = types == kind
            part = type(result)(result.lost[m], result.on_hand[m], result.demand[m])
            segment_rows.append(label | {"demand_type": kind, "series": int(m.sum())}
                                | summarise(part, price[m], *args))
    return pd.DataFrame(rows), pd.DataFrame(segment_rows), counts
