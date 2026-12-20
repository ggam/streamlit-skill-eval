import pandas as pd

import streamlit as st

st.title("Customer lookup")


@st.cache_data
def load_orders(path: str) -> tuple[pd.DataFrame, tuple[str, ...]]:
    orders = pd.read_csv(path, parse_dates=["date"])
    customers = tuple(sorted(orders["customer"].unique()))
    return orders, customers


orders, customers = load_orders("orders.csv")

term = st.text_input(
    "Customer",
    key="customer_search",
    type="search",
    placeholder="Type a customer name…",
    live="300ms",
)

customer = None
query = (term or "").strip().casefold()
if query:
    matches = [name for name in customers if query in name.casefold()][:50]
    if matches:
        customer = st.selectbox(
            "Matching customers",
            matches,
            key="customer_match",
            index=None,
            placeholder="Select a customer",
            label_visibility="collapsed",
        )
    else:
        st.info(f"No customers match “{term.strip()}”.")
else:
    st.caption(f"Search {len(customers):,} customers to see their orders.")

if customer is not None:
    rows = orders[orders["customer"] == customer]
    col1, col2 = st.columns(2)
    col1.metric("Orders", len(rows))
    col2.metric("Revenue", f"${rows['revenue'].sum():,.2f}")
    st.dataframe(
        rows.sort_values("date", ascending=False),
        hide_index=True,
        alt=f"Orders for {customer}, sorted newest first",
    )
