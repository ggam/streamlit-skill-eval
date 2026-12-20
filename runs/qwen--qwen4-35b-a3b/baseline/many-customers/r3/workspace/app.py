import pandas as pd

import streamlit as st

st.title("Customer lookup")


@st.cache_data
def load_data():
    # Cache only the flat frame and name list: serializing tens of thousands
    # of grouped DataFrames through st.cache_data costs more per access than
    # recomputing. Per-customer filtering below is cheap by comparison.
    orders = pd.read_csv("orders.csv", parse_dates=["date"])
    customers: list[str] = sorted(orders["customer"].unique().tolist())
    return orders, customers


orders, customers = load_data()

# 37k+ customers is far too many to send to the browser as dropdown options,
# so search first and only offer a bounded list of matches.
term = st.text_input(
    "Customer",
    type="search",
    live="300ms",
    placeholder="Type at least 2 characters to search…",
)

customer = None
if len(term.strip()) >= 2:
    query = term.casefold()
    matches = [name for name in customers if query in name.casefold()]
    if matches:
        if len(matches) > 50:
            st.caption(f"Showing the first 50 of {len(matches)} matches.")
        customer = st.selectbox(
            "Matches",
            matches[:50],
            index=None,
            label_visibility="collapsed",
        )
    else:
        st.caption(f"No customers match “{term}”.")

if customer is not None:
    rows = orders[orders["customer"] == customer].sort_values(
        "date", ascending=False
    )
    col1, col2 = st.columns(2)
    col1.metric("Orders", len(rows))
    col2.metric("Revenue", f"${rows['revenue'].sum():,.2f}")
    st.dataframe(
        rows,
        hide_index=True,
        key=f"orders_{customer}",
    )