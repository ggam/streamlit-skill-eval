import pandas as pd

import streamlit as st


@st.cache_data
def load_orders():
    orders = pd.read_csv("orders.csv", parse_dates=["date"])
    orders = orders.sort_values("date", ascending=False)
    return orders


@st.cache_data
def customers():
    return sorted(load_orders()["customer"].unique())


@st.cache_data
def orders_for(customer):
    rows = load_orders()
    return rows[rows["customer"] == customer]


st.title("Customer lookup")

customer = st.selectbox("Customer", customers())

rows = orders_for(customer)
col1, col2 = st.columns(2)
col1.metric("Orders", len(rows))
col2.metric("Revenue", f"${rows['revenue'].sum():,.2f}")
st.dataframe(rows, hide_index=True)