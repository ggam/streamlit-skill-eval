import pandas as pd

import streamlit as st


@st.cache_resource
def load_orders():
    orders = pd.read_csv("orders.csv", parse_dates=["date"])
    return orders.sort_values("date", ascending=False).reset_index(drop=True)


@st.cache_data
def customer_names():
    return sorted(load_orders()["customer"].unique())


@st.cache_data
def customer_rows(customer):
    orders = load_orders()
    return orders[orders["customer"] == customer]


st.title("Customer lookup")

customer = st.selectbox("Customer", customer_names())

rows = customer_rows(customer)
col1, col2 = st.columns(2)
col1.metric("Orders", len(rows))
col2.metric("Revenue", f"${rows['revenue'].sum():,.2f}")
st.dataframe(rows, hide_index=True)
