import streamlit as st

st.set_page_config(page_icon="🏬", layout="wide")

# Display currency shared across pages; the Settings page changes it.
st.session_state.setdefault("currency", "USD")

# Hide the Streamlit menu and footer; there is no native option for this.
st.html(
    """
    <style>
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    </style>
    """
)

# Page URLs match the bookmarked legacy paths (/, /Sales, /Inventory,
# /Settings), so existing links keep working.
page = st.navigation(
    [
        st.Page(
            "app_pages/home.py",
            title="Store Operations",
            icon=":material/storefront:",
            help=(
                "Overview of revenue, order count, and store count. "
                "Starting point for the app."
            ),
        ),
        st.Page(
            "app_pages/sales.py",
            title="Sales",
            icon=":material/trending_up:",
            url_path="Sales",
            help=(
                "Monthly revenue and units sold, filterable by region. "
                "The region filter is kept in the URL so views can be "
                "bookmarked and shared."
            ),
        ),
        st.Page(
            "app_pages/inventory.py",
            title="Inventory",
            icon=":material/inventory_2:",
            url_path="Inventory",
            help="Stock levels by category and the items that need reordering.",
        ),
        st.Page(
            "app_pages/settings.py",
            title="Settings",
            icon=":material/settings:",
            url_path="Settings",
            help="Choose the currency that amounts are displayed in across the app.",
        ),
    ],
    position="top",
)

st.title(page.title, icon=page.icon)
page.run()