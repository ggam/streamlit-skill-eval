from datetime import date

import streamlit as st

from warehouse import daily_sales

st.title("Sales")

sales = daily_sales(date(2025, 1, 1), date(2026, 11, 30))

st.write("Total revenue:", round(sales["revenue"].sum(), 2))
st.write("Orders:", int(sales["orders"].sum()))

st.dataframe(sales)
