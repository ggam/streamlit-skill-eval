import streamlit as st

currencies = ["USD", "EUR", "GBP"]
choice = st.selectbox(
    "Display currency",
    currencies,
    index=currencies.index(st.session_state.currency),
    key="currency_choice",
)
st.session_state.currency = choice

st.success(f"Amounts are shown in {choice}.")