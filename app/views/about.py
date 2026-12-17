import streamlit as st

import ui

ui.header("About this project", "**The question:** how much should 10 stores order each week, and where should managers look first? "
          "This page explains what each part of the dashboard does, how the forecast and the stock planner work, and how it was all built.")
pages, works, built, limits = st.tabs(["What each page does", "How it works", "How it was built", "Limits and words"])

PAGES = [
    ("views/overview.py", "Overview", ":material/home:", "Where should I look first?",
     "Shows sales, forecast error and stock service in five numbers, then ranks the 30 store departments.",
     "A department gets a mark for each limit it passes: units down more than 5%, forecast error above 10%, forecast more than 5% too high or too low, or demand met more than 0.5 points below all food. Most marks come first."),
    ("views/sales.py", "Sales", ":material/trending_up:", "What changed, and why?",
     "Compares the last 52 weeks with the 52 before, and shows what moves sales: food assistance days, holidays and prices.",
     "Each product in each store goes into one group: new, launched last year, long gap, or sold steadily. The change of each group adds up to the total change."),
    ("views/forecast.py", "Forecast", ":material/query_stats:", "Can I trust the forecast?",
     "Puts units sold next to what we forecast, and compares our error with a simple 4-week average.",
     "Scores use only the last 12 weeks, which were kept aside until the end. You can also look at 50 single products, shown as an index where 100 is a usual week."),
    ("views/stock.py", "Stock planner", ":material/inventory_2:", "How much stock do we need?",
     "Lets you set a service target, margin and holding cost, and shows the stock, the missed demand and whether more service pays.",
     "The orders were simulated beforehand for each target. Your margin and costs are applied to those results when you move a slider."),
]
with pages:
    st.markdown("Each page opens with its answer in one sentence. Filters for state, store, department and sales speed work on all four pages, and the answer changes with them. On a phone, open them with the arrows at the top left.")
    for pair in (PAGES[:2], PAGES[2:]):
        for column, (path, title, icon, question, does, how) in zip(st.columns(2), pair):
            with column:
                box = ui.card(title, question)
                box.markdown(f"**What it does.** {does}\n\n**How it works.** {how}")
                box.page_link(path, label=f"Open {title}", icon=icon)

with works:
    forecast, stock = st.columns(2)
    with forecast:
        ui.card("The forecast", "How many units will each product sell in each store, 1 to 4 weeks from now?").markdown("""
1. **Start from what is known.** For each of 14,370 lines (one product in one store), the model gets 72 facts known that day: recent sales, gaps in sales, price, holidays, food assistance days, and how the product sells in other stores.
2. **Learn from the past.** LightGBM, a machine learning method built from many small decision trees, learns which facts came before high or low sales. There is one model for each week ahead.
3. **Average three runs.** Each model is trained three times with different random starts, and the results are averaged.
4. **Add a likely range.** Past misses show how far off a forecast of that size usually is. The range is meant to hold sales 8 times out of 10.
5. **Compare with something simple.** The average of the last 4 weeks is the method to beat. If it is better in your view, the Forecast page says so.
""")
    with stock:
        ui.card("The stock planner", "How much should each store order, and what does better service cost?").markdown("""
1. **Count once a week.** Each store adds up the stock on its shelf and on its way.
2. **Set a level to fill up to.** This is the forecast for the next 3 weeks plus safety stock. Three weeks, because delivery takes 2 and the next order is 1 week later.
3. **Size the safety stock from past misses.** At a 95% target, it is the amount that would have been enough in 95% of similar past cases.
4. **Order full cases of 6.** Units that run short are lost sales. They do not come back later.
5. **Repeat for 36 weeks, with both methods.** The first 4 weeks are a warm-up and are not scored. The gap between our forecast and the 4-week average shows what a better forecast is worth.
""")

with built:
    st.markdown("Six steps, from raw files to this dashboard.")
    steps = [
        ("1. Clean", "SQL, DuckDB", "Loads 5 years of daily sales into a database and runs 11 checks, such as missing days, duplicates and wrong prices. Then adds days up to weeks."),
        ("2. Explore", "SQL, pandas", "Finds what moves sales. A second dataset, fresh food in China, is used for offers and empty shelves, because the Walmart data does not record them."),
        ("3. Forecast", "LightGBM", "Compares simple methods, classic statistics and machine learning on 6 past periods of 4 weeks. The best one is then frozen."),
        ("4. Test", "One time only", "Scores the frozen model on 12 weeks it had never seen. The rules were written down before the result was known."),
        ("5. Simulate", "NumPy, SQL", "Places weekly orders with each method, to turn forecast error into stock, missed sales and money."),
        ("6. Report", "SQL, Streamlit", "Calculates the KPIs in SQL. 18 checks compare them with the raw data and earlier results. This app reads the small summary tables that come out."),
    ]
    for row in (steps[:3], steps[3:]):
        for column, (title, tools, text) in zip(st.columns(3), row):
            with column:
                ui.card(title, tools).markdown(text)
    ui.card("How mistakes are caught").markdown("""
- **No peeking at the future.** A test scrambles all later sales and checks that the forecast does not move.
- **The same number everywhere.** Tests compare this app with the KPI tables.
- **Known answers.** The methods are tried on made-up data where the right answer is known.
""")

with limits:
    ui.card("What to keep in mind").markdown("""
- **Sales are not demand.** A product that was out of stock shows as zero.
- **Stock results are simulated.** Delivery time, case size, margin and holding cost are assumptions. Food that spoils is not counted.
- **The final test covers 12 spring weeks.** It says nothing about Christmas.
- **Two choices were made after seeing results.** We dropped one step of the forecast after the final test, and changed how safety stock is sized after the first simulation.
- **The likely range is too wide.** It was meant to hold sales in 75% to 85% of weeks, and held them in 89%.
- **The data ends in May 2016.** Use the method today, not the numbers.
""")
    words = {"Forecast error": "error", "Bias": "bias", "Service target": "target", "Demand met": "met", "Weeks of stock": "weeks", "Margin": "margin", "Holding cost": "holding", "Fast and slow sellers": "speed", "Weeks with no sales": "empty"}
    ui.card("Words used here").markdown("\n".join(f"- **{word}:** {ui.TERMS[key]}" for word, key in words.items()))
    ui.card("Data credit").markdown("""
- **M5 Forecasting Accuracy**, Walmart sales data from the [Kaggle competition](https://www.kaggle.com/competitions/m5-forecasting-accuracy), downloaded from [Zenodo](https://zenodo.org/records/12636070).
- **FreshRetailNet-50K**, fresh food sales by Dingdong-Inc, from [Hugging Face](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K).

Used for non-commercial learning. This app holds summaries, not the original files. Walmart did not make or check this dashboard.
""")
