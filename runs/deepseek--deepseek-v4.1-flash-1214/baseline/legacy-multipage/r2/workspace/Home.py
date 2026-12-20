import streamlit as st

st.session_state.setdefault("currency", "USD")

page = st.navigation(
    [
        st.Page(
            "app_pages/home.py",
            title="Home",
            icon=":material/storefront:",
            default=True,
            help="Overview of key store metrics and a guide to the app's pages.",
        ),
        st.Page(
            "app_pages/sales.py",
            title="Sales",
            icon=":material/analytics:",
            url_path="Sales",
            help="Revenue by region and month, with the latest orders.",
        ),
        st.Page(
            "app_pages/inventory.py",
            title="Inventory",
            icon=":material/inventory_2:",
            url_path="Inventory",
            help="Stock levels by category and items below their reorder level.",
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
