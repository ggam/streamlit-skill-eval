import streamlit as st

from lib.data import load_orders, money

st.set_page_config(page_title="Store Operations", page_icon="🏬", layout="wide")

st.markdown(
    """
    <style>
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    .big-title {font-size: 42px; font-weight: 700; color: #1f4e79;}
    </style>
    """,
    unsafe_allow_html=True,
)

if "currency" not in st.session_state:
    st.session_state.currency = "USD"

st.markdown('<p class="big-title">🏬 Store Operations</p>', unsafe_allow_html=True)
st.write("Welcome! Use the sidebar to open a page.")

orders = load_orders()
col1, col2, col3 = st.columns(3)
col1.metric("Revenue (YTD)", money(orders["revenue"].sum(), st.session_state.currency))
col2.metric("Orders", f"{len(orders):,}")
col3.metric("Stores", orders["store"].nunique())

st.markdown(
    """
### 📌 Pages
- **📈 Sales**: revenue by region and month
- **📦 Inventory**: stock levels and items to reorder
- **⚙️ Settings**: the currency amounts are shown in
"""
)
