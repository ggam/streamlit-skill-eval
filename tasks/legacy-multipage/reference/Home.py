import streamlit as st

st.set_page_config(
    page_title="Store operations", page_icon=":material/storefront:", layout="wide"
)

if "currency" not in st.session_state:
    st.session_state.currency = "USD"

# url_path keeps the addresses of the old pages/ files, so bookmarks still work.
page = st.navigation(
    [
        st.Page(
            "app_pages/home.py",
            title="Home",
            icon=":material/home:",
            default=True,
            help="Headline numbers for the year and what each page shows.",
        ),
        st.Page(
            "app_pages/sales.py",
            title="Sales",
            icon=":material/trending_up:",
            url_path="Sales",
            help="Revenue by month and the latest orders, for all regions or one.",
        ),
        st.Page(
            "app_pages/inventory.py",
            title="Inventory",
            icon=":material/inventory_2:",
            url_path="Inventory",
            help="Stock by category and the items below their reorder level.",
        ),
        st.Page(
            "app_pages/settings.py",
            title="Settings",
            icon=":material/settings:",
            url_path="Settings",
            help="The currency amounts are shown in.",
        ),
    ],
    position="top",
)
page.run()
