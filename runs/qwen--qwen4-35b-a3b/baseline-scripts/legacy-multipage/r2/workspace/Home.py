import streamlit as st

st.set_page_config(layout="wide", menu_items={})

# Currency preference shared by every page; initialized once per session.
st.session_state.setdefault("currency", "USD")

# Hiding the "Made with Streamlit" footer has no native option yet, so this
# is the one CSS rule that remains. Everything else (menu hiding, theme)
# moved to native settings in .streamlit/config.toml.
st.html("<style>footer { visibility: hidden; }</style>")

nav = st.navigation(
    [
        st.Page(
            "app_pages/home.py",
            title="Home",
            icon=":material/storefront:",
            default=True,
            help=(
                "Store operations overview: year-to-date revenue, order "
                "count, and store count."
            ),
        ),
        st.Page(
            "app_pages/sales.py",
            title="Sales",
            icon=":material/monitoring:",
            url_path="Sales",
            help=(
                "Monthly revenue and the latest orders, filterable by region. "
                "The region filter lives in the URL, so filtered views can be "
                "bookmarked and shared."
            ),
        ),
        st.Page(
            "app_pages/inventory.py",
            title="Inventory",
            icon=":material/inventory_2:",
            url_path="Inventory",
            help="Stock levels by category and the items below their reorder level.",
        ),
        st.Page(
            "app_pages/settings.py",
            title="Settings",
            icon=":material/settings:",
            url_path="Settings",
            help="Choose the currency used to display revenue amounts across the app.",
        ),
    ],
    position="top",
)

st.title(nav.title, icon=nav.icon)
nav.run()