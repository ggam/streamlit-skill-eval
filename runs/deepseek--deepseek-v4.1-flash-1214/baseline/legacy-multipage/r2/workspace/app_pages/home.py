import streamlit as st

from lib.data import load_orders, money

st.set_page_config(layout="wide")

st.title("Store operations", icon=":material/storefront:")
st.write("Welcome! Use the sidebar to open a page.")

orders = load_orders()
col1, col2, col3 = st.columns(3)
col1.metric(
    "Revenue (YTD)",
    money(orders["revenue"].sum(), st.session_state.currency),
    border=True,
)
col2.metric("Orders", f"{len(orders):,}", border=True)
col3.metric("Stores", orders["store"].nunique(), border=True)

st.subheader("Pages")
st.markdown(
    """
- **Sales**: revenue by region and month
- **Inventory**: stock levels and items to reorder
- **Settings**: the currency amounts are shown in
"""
)
