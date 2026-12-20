import streamlit as st

from lib.data import load_orders, money

st.caption("Welcome! Use the menu above to open a page.")

orders = load_orders()
currency = st.session_state.currency

col1, col2, col3 = st.columns(3)
col1.metric("Revenue (YTD)", money(orders["revenue"].sum(), currency), border=True)
col2.metric("Orders", f"{len(orders):,}", border=True)
col3.metric("Stores", orders["store"].nunique(), border=True)