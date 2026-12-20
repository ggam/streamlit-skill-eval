import streamlit as st

from lib.data import load_orders, money

st.caption("Welcome! Use the navigation above to open a page.")

orders = load_orders()
col1, col2, col3 = st.columns(3)
col1.metric(
    "Revenue (YTD)",
    money(orders["revenue"].sum(), st.session_state.currency),
    border=True,
    height="stretch",
)
col2.metric("Orders", f"{len(orders):,}", border=True, height="stretch")
col3.metric("Stores", orders["store"].nunique(), border=True, height="stretch")