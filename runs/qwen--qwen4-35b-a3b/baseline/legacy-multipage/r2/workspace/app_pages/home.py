import streamlit as st

from lib.data import load_orders, money

orders = load_orders()
currency = st.session_state.currency

c1, c2, c3 = st.columns(3)
c1.metric("Revenue (YTD)", money(orders["revenue"].sum(), currency), border=True)
c2.metric("Orders", f"{len(orders):,}", border=True)
c3.metric("Stores", f"{orders['store'].nunique():,}", border=True)

st.caption(
    f"Amounts are shown in {currency}. Change the currency on the Settings page."
)
