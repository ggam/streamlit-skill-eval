import streamlit as st

st.set_page_config(layout="wide")
st.session_state.setdefault("currency", "USD")

page = st.navigation(
    [
        st.Page(
            "app_pages/home.py",
            title="Home",
            icon=":material/home:",
            url_path="home",
            default=True,
            help=(
                "Store operations overview with revenue, orders, and store counts. "
                "Start here to open Sales, Inventory, or Settings."
            ),
        ),
        st.Page(
            "app_pages/sales.py",
            title="Sales",
            icon=":material/analytics:",
            url_path="Sales",
            help=(
                "Revenue and units sold by region and month. Filter by region and "
                "inspect the latest orders."
            ),
        ),
        st.Page(
            "app_pages/inventory.py",
            title="Inventory",
            icon=":material/inventory_2:",
            url_path="Inventory",
            help=(
                "Stock levels by category and items below their reorder level. "
                "Filter categories to focus on specific products."
            ),
        ),
        st.Page(
            "app_pages/settings.py",
            title="Settings",
            icon=":material/settings:",
            url_path="Settings",
            help="Choose the currency used for monetary amounts across the app.",
        ),
    ],
    position="top",
)

page.run()
