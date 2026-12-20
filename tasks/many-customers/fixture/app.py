import pandas as pd

import streamlit as st

st.title("Customer lookup")

orders = pd.read_csv("orders.csv", parse_dates=["date"])

customer = st.selectbox("Customer", sorted(orders["customer"].unique()))

rows = orders[orders["customer"] == customer]
col1, col2 = st.columns(2)
col1.metric("Orders", len(rows))
col2.metric("Revenue", f"${rows['revenue'].sum():,.2f}")
st.dataframe(rows.sort_values("date", ascending=False), hide_index=True)
