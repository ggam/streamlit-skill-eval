import streamlit as st

currencies = ["USD", "EUR", "GBP"]

# The "currency" key is initialized in the entrypoint and kept across page
# switches, so the other pages pick the new currency up immediately.
choice = st.segmented_control(
    "Display currency",
    currencies,
    key="currency",
    persist_state="session",
)

st.success(f"Amounts are shown in {choice}.")