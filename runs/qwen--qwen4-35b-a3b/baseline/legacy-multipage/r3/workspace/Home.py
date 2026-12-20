import streamlit as st

st.set_page_config(page_icon="🏬", layout="wide")

# No config option hides the "Made with Streamlit" footer, so this one CSS
# rule stays; the old `#MainMenu` rule is replaced by `toolbarMode` in
# .streamlit/config.toml.
st.html("<style>footer {visibility: hidden;}</style>")

# Display currency, shared across pages and set on the Settings page.
st.session_state.setdefault("currency", "USD")

page = st.navigation(
    [
        st.Page(
            "app_pages/home.py",
            title="Home",
            icon=":material/storefront:",
            help="Overview of year-to-date revenue, order count, and store count.",
        ),
        st.Page(
            "app_pages/sales.py",
            title="Sales",
            icon=":material/trending_up:",
            url_path="Sales",  # Keep the bookmarked /Sales URLs working.
            help="Revenue by region and month, plus the latest orders.",
        ),
        st.Page(
            "app_pages/inventory.py",
            title="Inventory",
            icon=":material/inventory_2:",
            url_path="Inventory",
            help="Stock levels by category and items to reorder.",
        ),
        st.Page(
            "app_pages/settings.py",
            title="Settings",
            icon=":material/settings:",
            url_path="Settings",
            help="Choose the currency that amounts are shown in.",
        ),
    ],
    position="top",
)

# One shared page header; the page scripts themselves don't repeat titles.
st.title(page.title, icon=page.icon)
page.run()