import streamlit as st

st.set_page_config(page_icon=":material/storefront:", layout="wide")

# Display currency, shared by every page; the Settings page owns the widget.
st.session_state.setdefault("currency", "USD")

page = st.navigation(
    [
        st.Page(
            "app_pages/home.py",
            title="Store operations",
            icon=":material/storefront:",
            default=True,
            help=(
                "Year-to-date revenue, order count, and store count across all regions."
            ),
        ),
        st.Page(
            "app_pages/sales.py",
            title="Sales",
            icon=":material/trending_up:",
            url_path="Sales",
            help=(
                "Revenue by region and month with the latest orders. The "
                "region filter is kept in the URL, so filtered views can be "
                "bookmarked and shared."
            ),
        ),
        st.Page(
            "app_pages/inventory.py",
            title="Inventory",
            icon=":material/inventory:",
            url_path="Inventory",
            help=(
                "Stock levels by category and the items that have fallen "
                "below their reorder level."
            ),
        ),
        st.Page(
            "app_pages/settings.py",
            title="Settings",
            icon=":material/settings:",
            url_path="Settings",
            help="Choose the currency that amounts are displayed in.",
        ),
    ]
)

st.title(page.title, icon=page.icon)
page.run()
