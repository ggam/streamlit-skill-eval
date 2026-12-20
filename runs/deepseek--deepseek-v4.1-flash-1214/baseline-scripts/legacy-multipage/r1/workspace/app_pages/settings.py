import streamlit as st

from lib.data import RATES

st.title("Settings", icon=":material/settings:")

choice = st.segmented_control(
    "Display currency",
    list(RATES),
    key="currency",
    persist_state="session",
    required=True,
)
st.success(f"Amounts are shown in {choice}.")
