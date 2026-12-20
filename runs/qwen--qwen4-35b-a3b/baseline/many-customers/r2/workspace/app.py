import pandas as pd

import streamlit as st

st.set_page_config(page_title="Customer lookup")

MAX_MATCHES = 50


@st.cache_data
def load_orders() -> pd.DataFrame:
    return pd.read_csv("orders.csv", parse_dates=["date"])


@st.cache_data
def customer_names() -> list[str]:
    return sorted(load_orders()["customer"].unique().tolist())


st.title("Customer lookup")

term = st.text_input(
    "Customer",
    type="search",
    placeholder="Type to search…",
    live="300ms",
)

customer = None
if len(term.strip()) >= 2:
    needle = term.casefold()
    matches = [name for name in customer_names() if needle in name.casefold()][
        :MAX_MATCHES
    ]
    if matches:
        customer = st.selectbox(
            "Matching customers",
            options=matches,
            index=None,
            label_visibility="collapsed",
            placeholder="Choose a customer…",
        )
    else:
        st.info(f"No customers match “{term}”. Try fewer characters.")
else:
    st.caption("Type at least two characters to search for a customer.")

if customer is not None:
    orders = load_orders()
    rows = orders[orders["customer"] == customer].sort_values(
        "date", ascending=False
    )
    col1, col2 = st.columns(2)
    col1.metric("Orders", len(rows))
    col2.metric("Revenue", f"${rows['revenue'].sum():,.2f}")
    st.dataframe(
        rows,
        hide_index=True,
        alt=f"Orders for {customer}, most recent first",
    )