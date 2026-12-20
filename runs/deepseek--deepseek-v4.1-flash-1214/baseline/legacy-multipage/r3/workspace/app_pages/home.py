import streamlit as st

from lib.data import RATES, SYMBOLS, load_orders

st.title("Store operations", icon=":material/storefront:")
st.write("Welcome! Use the sidebar to open a page.")

orders = load_orders()
currency = st.session_state.currency
col1, col2, col3 = st.columns(3)
col1.metric(
    "Revenue (YTD)",
    orders["revenue"].sum() * RATES[currency],
    format=f"{SYMBOLS[currency]}%,.0f",
    border=True,
)
col2.metric("Orders", len(orders), format="%,d", border=True)
col3.metric("Stores", orders["store"].nunique(), border=True)

st.subheader("Pages")
st.markdown(
    """
- **Sales**: revenue by region and month
- **Inventory**: stock levels and items to reorder
- **Settings**: the currency amounts are shown in
"""
)
