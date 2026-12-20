import pandas as pd

import streamlit as st

st.title("Customer lookup")


@st.cache_data
def load_orders() -> pd.DataFrame:
    return pd.read_csv("orders.csv", parse_dates=["date"])


@st.cache_data
def customer_list(orders: pd.DataFrame):
    return sorted(orders["customer"].unique())


orders = load_orders()
customer = st.selectbox("Customer", customer_list(orders))

rows = orders[orders["customer"] == customer]
col1, col2 = st.columns(2)
col1.metric("Orders", len(rows))
col2.metric("Revenue", f"${rows['revenue'].sum():,.2f}")
st.dataframe(rows.sort_values("date", ascending=False), hide_index=True)