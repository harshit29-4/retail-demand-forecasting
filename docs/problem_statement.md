# Problem statement

## The problem

Each week a store has to decide how much of every product to order. Order too little and shelves run empty. Order too much and money is tied up in stock, and fresh food may be thrown away. Both decisions depend on a forecast of how much will sell.

This project forecasts weekly unit sales for each food product in each store, 1 to 4 weeks ahead. It then simulates ordering to show what a forecast is worth.

## Who uses the results

| User | Decision | What they get from this project |
|---|---|---|
| Replenishment planner | How much to order this week | Weekly forecast, safety stock and order-up-to level for each product and store |
| Category manager | Which products need attention | List of high-risk products, price-change findings and promotion findings |
| Operations lead | What service level to aim for | Curve of missed demand against stock held |

## In scope

- 1,437 food products in 10 Walmart stores in California, Texas and Wisconsin, 29 January 2011 to 20 May 2016
- Weekly forecasts, 1 to 4 weeks ahead
- Simulated weekly ordering with stated assumptions

## Out of scope

- Daily or hourly forecasts, new-store planning, price setting and supplier negotiation
- Real inventory, supplier, cost, staffing or footfall data, because none is available
- Food waste, because the data has no expiry dates
- Commercial use, because of the M5 data rules

## What success looks like

The targets are in section 3 of [PLAN.md](../PLAN.md). In short: beat the best simple forecast, keep total bias within 5%, and show the effect on stock and missed demand.
