import streamlit as st

import ui

ui.header("How this was made", "A data analyst project: from raw sales data to a recommendation on how much to order.")
steps, limits = st.columns(2)
with steps:
    ui.card("The steps").markdown("""
1. **Load and check** 5 years of daily sales in a SQL database (DuckDB), with 11 data quality checks.
2. **Find what moves sales:** stores, departments, food assistance days, holidays and prices.
3. **Forecast** weekly units for 14,370 lines. A line is one product in one store. The model is LightGBM, compared with a simple 4-week average.
4. **Test once** on 12 weeks that were kept aside.
5. **Simulate orders** to see what the forecast is worth in stock.
6. **Measure** with KPIs written in SQL. 18 checks compare them with the raw data and earlier results.
""")
with limits:
    ui.card("What to keep in mind").markdown("""
- **Sales are not demand.** A product that was out of stock shows as zero.
- **Stock results are simulated.** Delivery takes 2 weeks, products come in cases of 6, and costs are assumptions.
- **The final test covers 12 spring weeks.** It says nothing about Christmas.
- **Two choices were made after seeing results.** We dropped one step of the forecast after the final test, and changed how safety stock is sized after the first simulation.
- **The data ends in May 2016.** Use the method today, not the numbers.
""")
words = {"Forecast error": "error", "Bias": "bias", "Service target": "target", "Demand met": "met", "Weeks of stock": "weeks", "Fast and slow sellers": "speed", "Weeks with no sales": "empty"}
ui.card("Words used here").markdown("\n".join(f"- **{word}:** {ui.TERMS[key]}" for word, key in words.items()))
ui.card("Data credit").markdown("""
**M5 Forecasting Accuracy**, Walmart sales data from the [Kaggle competition](https://www.kaggle.com/competitions/m5-forecasting-accuracy), downloaded from [Zenodo](https://zenodo.org/records/12636070).
Used for non-commercial learning. This app holds summaries, not the original files. Walmart did not make or check this dashboard.
""")
