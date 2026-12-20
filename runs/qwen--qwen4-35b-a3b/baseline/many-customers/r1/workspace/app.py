import pandas as pd

import streamlit as st

st.title("Customer lookup")


@st.cache_data
def load_orders() -> pd.DataFrame:
    return pd.read_csv("orders.csv", parse_dates=["date"])


@st.cache_data
def customer_names(orders: pd.DataFrame) -> list[str]:
    # Precompute the sorted unique customer list once, not on every rerun.
    return sorted(orders["customer"].unique())


orders = load_orders()
names = customer_names(orders)

term = st.text_input(
    "Customer",
    type="search",
    live="300ms",
    placeholder="Type to search…",
)

customer = None
if len(term) >= 2:
    needle = term.lower()
    matches = [name for name in names if needle in name.lower()][:50]
    if matches:
        customer = st.selectbox("Matches", matches, index=None)
    else:
        st.caption(f"No customers match “{term}”.")

if customer is not None:
    rows = orders[orders["customer"] == customer]
    col1, col2 = st.columns(2)
    col1.metric("Orders", len(rows))
    col2.metric("Revenue", f"${rows['revenue'].sum():,.2f}")
    st.dataframe(
        rows.sort_values("date", ascending=False),
        hide_index=True,
        alt=f"Orders for {customer}",
    )