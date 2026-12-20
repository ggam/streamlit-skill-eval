import streamlit as st

st.set_page_config(page_title="Settings", page_icon="⚙️")

st.title("⚙️ Settings")

if "currency" not in st.session_state:
    st.session_state.currency = "USD"

currencies = ["USD", "EUR", "GBP"]
choice = st.selectbox(
    "Display currency", currencies, index=currencies.index(st.session_state.currency)
)
st.session_state.currency = choice

st.success(f"Amounts are shown in {choice}.")
