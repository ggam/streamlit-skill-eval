import streamlit as st

st.set_page_config(layout="wide")

if "currency" not in st.session_state:
    st.session_state.currency = "USD"

page = st.navigation(
    [
        st.Page(
            "app_pages/home.py",
            title="Home",
            icon=":material/home:",
            default=True,
            help="Store operations overview with revenue, order, and store totals.",
        ),
        st.Page(
            "app_pages/sales.py",
            title="Sales",
            icon=":material/analytics:",
            url_path="Sales",
            help="Revenue and units sold by region, with monthly trends and recent orders.",
        ),
        st.Page(
            "app_pages/inventory.py",
            title="Inventory",
            icon=":material/inventory_2:",
            url_path="Inventory",
            help="Stock levels by category and items that need to be reordered.",
        ),
        st.Page(
            "app_pages/settings.py",
            title="Settings",
            icon=":material/settings:",
            url_path="Settings",
            help="Choose the currency used to display amounts across the app.",
        ),
    ]
)
page.run()
