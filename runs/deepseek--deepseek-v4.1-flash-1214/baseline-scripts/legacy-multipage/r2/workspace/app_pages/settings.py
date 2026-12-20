import streamlit as st

st.set_page_config(page_title="Settings", page_icon=":material/settings:")

st.title("Settings", icon=":material/settings:")

currencies = ["USD", "EUR", "GBP"]
choice = st.segmented_control(
    "Display currency",
    currencies,
    key="currency",
    required=True,
    persist_state="session",
)
choice = choice or st.session_state.currency

st.success(f"Amounts are shown in {choice}.")
