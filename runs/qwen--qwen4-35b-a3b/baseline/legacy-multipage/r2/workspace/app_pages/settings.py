import streamlit as st

from lib.data import RATES

# The widget is keyed to the shared "currency" session-state variable that
# the other pages read, so no manual syncing is needed.
choice = st.selectbox("Display currency", list(RATES), key="currency")

st.success(f"Amounts are shown in {choice}.")
