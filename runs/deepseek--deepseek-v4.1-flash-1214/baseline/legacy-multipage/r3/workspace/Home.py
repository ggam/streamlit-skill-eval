import streamlit as st

st.set_page_config(layout="wide")
st.session_state.setdefault("currency", "USD")

page = st.navigation(
    [
        st.Page(
            "app_pages/home.py",
            title="Home",
            icon=":material/home:",
            url_path="Home",
            help=(
                "Overview of revenue, orders, and stores, plus a guide to the "
                "other pages."
            ),
        ),
        st.Page(
            "app_pages/sales.py",
            title="Sales",
            icon=":material/analytics:",
            url_path="Sales",
            help=(
                "Revenue and units sold by region and month, with the latest orders."
            ),
        ),
        st.Page(
            "app_pages/inventory.py",
            title="Inventory",
            icon=":material/inventory_2:",
            url_path="Inventory",
            help=(
                "Stock levels by category and items that are below their reorder level."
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
