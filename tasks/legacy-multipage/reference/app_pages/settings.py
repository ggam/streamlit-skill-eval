import streamlit as st

st.title("Settings", anchor=False)

choice = st.segmented_control(
    "Display currency",
    ["USD", "EUR", "GBP"],
    key="currency",
    persist_state="session",
    required=True,
)

st.success(f"Amounts are shown in {choice}.", icon=":material/check:")
