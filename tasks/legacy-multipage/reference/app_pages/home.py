import streamlit as st

from lib.data import load_orders, money

st.title("Store operations", anchor=False)
st.caption("Open a page from the navigation at the top.")

orders = load_orders()
with st.container(horizontal=True):
    st.metric(
        "Revenue (YTD)",
        money(orders["revenue"].sum(), st.session_state.currency),
        border=True,
    )
    st.metric("Orders", f"{len(orders):,}", border=True)
    st.metric("Stores", orders["store"].nunique(), border=True)

st.markdown(
    """
- :material/trending_up: **Sales**: revenue by region and month
- :material/inventory_2: **Inventory**: stock levels and items to reorder
- :material/settings: **Settings**: the currency amounts are shown in
"""
)
