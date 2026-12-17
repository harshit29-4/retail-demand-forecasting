"""The dashboard. From the main folder: streamlit run app/streamlit_app.py"""
import streamlit as st

import ui

st.set_page_config(page_title="Retail demand dashboard", page_icon=":material/storefront:", layout="wide")
page = st.navigation([
    st.Page("views/overview.py", title="Overview", icon=":material/home:", default=True),
    st.Page("views/sales.py", title="Sales", icon=":material/trending_up:"),
    st.Page("views/forecast.py", title="Forecast", icon=":material/query_stats:"),
    st.Page("views/stock.py", title="Stock planner", icon=":material/inventory_2:"),
    st.Page("views/about.py", title="About", icon=":material/info:"),
], position="top")
st.session_state["filters"] = ui.filters()
page.run()
st.divider()
st.caption("Food in 10 Walmart stores, from the public M5 data, 29 January 2011 to 20 May 2016. Used for non-commercial learning. Sales are not demand: a product that was out of stock shows as zero. "
           "Everything about stock is simulated, and its costs are assumptions.")
