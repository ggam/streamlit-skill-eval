import streamlit as st

from lib.data import load_orders, money

st.title("Store operations", icon=":material/storefront:")
st.markdown("Welcome! Use the sidebar to open a page.")

orders = load_orders()
with st.container(horizontal=True):
    st.metric(
        "Revenue (YTD)",
        money(orders["revenue"].sum(), st.session_state.currency),
        border=True,
    )
    st.metric("Orders", len(orders), format="%,d", border=True)
    st.metric("Stores", orders["store"].nunique(), border=True)

st.markdown(
    """
### Pages
- **Sales**: revenue by region and month
- **Inventory**: stock levels and items to reorder
- **Settings**: the currency amounts are shown in
"""
)
