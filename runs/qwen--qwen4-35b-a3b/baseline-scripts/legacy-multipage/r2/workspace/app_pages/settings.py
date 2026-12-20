import streamlit as st

from lib.data import RATES

# The key matches the session-state entry initialized in Home.py;
# persist_state="session" keeps the choice after leaving this page.
choice = st.selectbox(
    "Display currency",
    list(RATES),
    key="currency",
    persist_state="session",
    help="Sets the currency used for revenue amounts across the app.",
)

st.success(f"Amounts are shown in {choice}.")