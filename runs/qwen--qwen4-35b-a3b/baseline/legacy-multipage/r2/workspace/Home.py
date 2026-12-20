import streamlit as st

st.set_page_config(page_icon="🏬", layout="wide")

# Shared user preference, initialized once for every page.
st.session_state.setdefault("currency", "USD")

page = st.navigation(
    [
        st.Page(
            "app_pages/home.py",
            title="Store operations",
            icon=":material/storefront:",
            default=True,
            help=(
                "Year-to-date revenue, order count, and store count across "
                "every region."
            ),
        ),
        st.Page(
            "app_pages/sales.py",
            title="Sales",
            icon=":material/trending_up:",
            # Keep the URL path bookmarks used before the migration.
            url_path="Sales",
            help=(
                "Monthly revenue and units sold with a region filter that is "
                "saved in the URL, so filtered views can be bookmarked."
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
    ],
    position="top",
)

st.title(page.title, icon=page.icon)
page.run()
