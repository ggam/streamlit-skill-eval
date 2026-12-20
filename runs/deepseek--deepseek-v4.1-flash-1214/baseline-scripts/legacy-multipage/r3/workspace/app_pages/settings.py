import streamlit as st

st.title("Settings", icon=":material/settings:")

currencies = ["USD", "EUR", "GBP"]
choice = st.segmented_control(
    "Display currency",
    currencies,
    required=True,
    key="currency",
    persist_state="session",
)
st.success(f"Amounts are shown in {choice}.")
