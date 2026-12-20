from __future__ import annotations

import streamlit as st

st.set_page_config(layout="wide")

if "currency" not in st.session_state:
    st.session_state.currency = "USD"

page = st.navigation(
    [
        st.Page(
            "app_pages/home.py",
            title="Home",
            icon=":material/storefront:",
            default=True,
            help=(
                "Overview of year-to-date revenue, order count, and active stores, "
                "with a guide to the other pages."
            ),
        ),
        st.Page(
            "app_pages/sales.py",
            title="Sales",
            icon=":material/analytics:",
            url_path="Sales",
            help=(
                "Revenue by region and month, with the latest orders. "
                "Filter by region and bookmark the view."
            ),
        ),
        st.Page(
            "app_pages/inventory.py",
            title="Inventory",
            icon=":material/inventory_2:",
            url_path="Inventory",
            help=(
                "Stock levels by category and items below their reorder level. "
                "Filter by product category."
            ),
        ),
        st.Page(
            "app_pages/settings.py",
            title="Settings",
            icon=":material/settings:",
            url_path="Settings",
            help="Choose the currency used to display monetary amounts.",
        ),
    ]
)
page.run()
