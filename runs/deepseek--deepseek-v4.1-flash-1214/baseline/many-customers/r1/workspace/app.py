import pandas as pd

import streamlit as st

MAX_MATCHES = 50


@st.cache_data
def load_orders():
    orders = pd.read_csv("orders.csv", parse_dates=["date"])
    return orders.sort_values("date", ascending=False).reset_index(drop=True)


@st.cache_data
def load_customers():
    return sorted(load_orders()["customer"].unique())


st.title("Customer lookup")

orders = load_orders()
customers = load_customers()


@st.fragment
def customer_lookup():
    term = st.text_input(
        "Search customers",
        type="search",
        live="300ms",
        placeholder="Type at least 2 characters…",
    ).strip()

    if len(term) < 2:
        st.caption("Type at least 2 characters to find a customer.")
        return

    term_key = term.casefold()
    matches = [customer for customer in customers if term_key in customer.casefold()]

    if not matches:
        st.warning(f"No customers match “{term}”.")
        return

    shown = matches[:MAX_MATCHES]
    if len(matches) > len(shown):
        st.caption(
            f"Showing first {len(shown)} of {len(matches):,} matches. "
            "Keep typing to narrow the list."
        )

    customer = st.selectbox(
        "Customer",
        shown,
        index=None,
        placeholder="Select a customer",
    )
    if customer is None:
        return

    rows = orders[orders["customer"] == customer]
    col1, col2 = st.columns(2)
    col1.metric("Orders", len(rows))
    col2.metric("Revenue", f"${rows['revenue'].sum():,.2f}")
    st.dataframe(rows, hide_index=True, alt=f"Orders for {customer}")


customer_lookup()
