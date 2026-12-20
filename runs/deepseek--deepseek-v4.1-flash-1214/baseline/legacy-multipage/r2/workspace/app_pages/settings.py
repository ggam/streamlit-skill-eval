import streamlit as st

st.set_page_config(layout="centered")

st.title("Settings", icon=":material/settings:")

currencies = ["USD", "EUR", "GBP"]
choice = st.segmented_control(
    "Display currency",
    currencies,
    key="currency",
    persist_state="session",
    required=True,
)
choice = choice or st.session_state.currency

st.success(f"Amounts are shown in {choice}.")
