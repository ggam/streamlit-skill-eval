import streamlit as st

st.title("Settings", icon=":material/settings:")

currencies = ["USD", "EUR", "GBP"]
choice = st.selectbox(
    "Display currency",
    currencies,
    key="currency",
    persist_state="session",
)
st.success(f"Amounts are shown in {choice}.")
