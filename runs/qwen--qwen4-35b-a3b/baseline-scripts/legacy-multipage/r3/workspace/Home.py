import streamlit as st

st.set_page_config(page_title="Store Operations", page_icon="🏬", layout="wide")

# Display currency, shared across pages; changed on the Settings page.
st.session_state.setdefault("currency", "USD")

# Streamlit has no config option for hiding the main menu and footer, so
# keep this one minimal CSS rule; all other styling is native.
st.html("<style>#MainMenu, footer {visibility: hidden;}</style>")

page = st.navigation(
    [
        st.Page(
            "app_pages/home.py",
            title="Home",
            icon=":material/home:",
            default=True,
            help=(
                "Year-to-date revenue, order count, and store count across all "
                "stores."
            ),
        ),
        st.Page(
            "app_pages/sales.py",
            title="Sales",
            url_path="Sales",
            icon=":material/analytics:",
            help=(
                "Revenue and units sold with a monthly trend and the latest "
                "orders. Filter by region; the filter is kept in the URL so "
                "views can be bookmarked."
            ),
        ),
        st.Page(
            "app_pages/inventory.py",
            title="Inventory",
            url_path="Inventory",
            icon=":material/inventory:",
            help=(
                "Stock levels by category and the items that are below their "
                "reorder level. Filter by category."
            ),
        ),
        st.Page(
            "app_pages/settings.py",
            title="Settings",
            url_path="Settings",
            icon=":material/settings:",
            help="Choose the currency that amounts are shown in across the app.",
        ),
    ],
    position="top",
)

st.title(page.title, icon=page.icon)
page.run()