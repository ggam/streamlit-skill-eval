import streamlit as st

from lib.data import CURRENCIES

st.set_page_config(layout="centered")

st.title("Settings", icon=":material/settings:")

st.selectbox(
    "Display currency",
    CURRENCIES,
    key="currency",
    persist_state="session",
)

st.success(f"Amounts are shown in {st.session_state.currency}.")
