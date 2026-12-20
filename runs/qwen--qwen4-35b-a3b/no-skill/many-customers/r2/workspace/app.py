import pandas as pd

import streamlit as st


@st.cache_data
def load_orders():
    orders = pd.read_csv("orders.csv", parse_dates=["date"])
    # Sort once so each customer's rows are a contiguous slice
    orders = orders.sort_values(["customer", "date"], ignore_index=True)
    # Map customer -> row positions for fast lookup (contiguous, since sorted)
    positions = orders.groupby("customer", sort=False).indices
    return orders, positions


orders, positions = load_orders()

st.title("Customer lookup")

customer = st.selectbox("Customer", sorted(orders["customer"].unique()))

positions = positions[customer]
rows = orders.iloc[positions.min() : positions.max() + 1]

col1, col2 = st.columns(2)
col1.metric("Orders", len(rows))
col2.metric("Revenue", f"${rows['revenue'].sum():,.2f}")
st.dataframe(
    rows.sort_values("date", ascending=False),
    hide_index=True,
)
