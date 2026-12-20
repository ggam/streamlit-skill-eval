import pandas as pd

import streamlit as st


@st.cache_data
def load_orders():
    orders = pd.read_csv("orders.csv", parse_dates=["date"])
    customers = sorted(orders["customer"].unique())
    return orders, customers


st.title("Customer lookup")

orders, customers = load_orders()

customer = st.selectbox("Customer", customers)

rows = orders.loc[orders["customer"] == customer]
col1, col2 = st.columns(2)
col1.metric("Orders", len(rows))
col2.metric("Revenue", f"${rows['revenue'].sum():,.2f}")
st.dataframe(rows.sort_values("date", ascending=False), hide_index=True)
