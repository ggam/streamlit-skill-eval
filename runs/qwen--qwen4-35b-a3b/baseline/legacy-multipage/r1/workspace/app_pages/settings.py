import streamlit as st

from lib.data import RATES

choice = st.selectbox(
    "Display currency",
    list(RATES),
    key="currency",
    persist_state="session",
)
st.success(f"Amounts are shown in {choice}.")
