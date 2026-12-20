import streamlit as st

from lib.data import load_orders, money

orders = load_orders()
currency = st.session_state.currency

st.caption(
    "Year-to-date revenue, order volume, and store count. "
    "Open Sales, Inventory, or Settings from the menu above."
)

col1, col2, col3 = st.columns(3)
col1.metric("Revenue (YTD)", money(orders["revenue"].sum(), currency), border=True)
col2.metric("Orders", f"{len(orders):,}", border=True)
col3.metric("Stores", orders["store"].nunique(), border=True)