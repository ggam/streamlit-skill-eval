import pandas as pd

import streamlit as st


@st.cache_data
def load_orders() -> tuple[pd.DataFrame, list[str]]:
    orders = pd.read_csv("orders.csv", parse_dates=["date"])
    customers = sorted(orders["customer"].unique())
    return orders, customers


def find_customers(customers: list[str], query: str, limit: int = 50) -> list[str]:
    needle = query.strip().casefold()
    if not needle:
        return []
    return [customer for customer in customers if needle in customer.casefold()][:limit]


st.title("Customer lookup")

orders, customers = load_orders()

query = st.text_input(
    "Customer",
    type="search",
    placeholder="Type a name or customer number…",
    live="300ms",
)

customer = None
if len(query.strip()) < 2:
    st.caption("Type at least 2 characters to search for a customer.")
else:
    matches = find_customers(customers, query)
    if matches:
        customer = st.selectbox(
            "Matching customers",
            matches,
            index=None,
            placeholder="Select a customer",
        )
    else:
        st.info(f"No customers match “{query.strip()}”.")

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
