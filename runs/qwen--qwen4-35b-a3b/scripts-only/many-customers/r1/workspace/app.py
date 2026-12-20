import pandas as pd

import streamlit as st

st.title("Customer lookup")


@st.cache_data(max_entries=1)
def load_orders():
    return pd.read_csv("orders.csv", parse_dates=["date"])


@st.cache_data(max_entries=64)
def customer_rows(customer):
    return load_orders().query("customer == @customer").sort_values(
        "date", ascending=False
    )


orders = load_orders()

customer = st.selectbox("Customer", sorted(orders["customer"].unique()))

rows = customer_rows(customer)
col1, col2 = st.columns(2)
col1.metric("Orders", len(rows))
col2.metric("Revenue", f"${rows['revenue'].sum():,.2f}")
st.dataframe(rows, hide_index=True, alt="Recent orders for the selected customer")
