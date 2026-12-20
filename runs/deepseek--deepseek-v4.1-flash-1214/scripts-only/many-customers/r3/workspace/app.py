import pandas as pd

import streamlit as st


@st.cache_data(max_entries=1)
def load_orders():
    orders = pd.read_csv("orders.csv", parse_dates=["date"])
    customers = sorted(orders["customer"].unique())
    return orders, customers


@st.cache_data(max_entries=128)
def get_customer_data(_orders, customer):
    rows = _orders[_orders["customer"] == customer]
    return rows.sort_values("date", ascending=False), len(rows), rows["revenue"].sum()


st.title("Customer lookup")

orders, customers = load_orders()
customer = st.selectbox("Customer", customers)

rows, order_count, revenue = get_customer_data(orders, customer)
col1, col2 = st.columns(2)
col1.metric("Orders", order_count)
col2.metric("Revenue", f"${revenue:,.2f}")
st.dataframe(
    rows,
    hide_index=True,
    alt=f"Orders for {customer}, newest first",
)
