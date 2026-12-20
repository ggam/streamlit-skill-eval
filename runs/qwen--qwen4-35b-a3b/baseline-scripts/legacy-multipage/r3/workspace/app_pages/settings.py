import streamlit as st

from lib.data import RATES

# Keyed widget writes straight to the shared "currency" state initialized
# in Home.py, so no manual session-state syncing is needed.
choice = st.segmented_control("Display currency", list(RATES), key="currency")

st.success(f"Amounts are shown in {choice}.")