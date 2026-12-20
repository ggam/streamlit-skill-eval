import pandas as pd

import streamlit as st

MAX_SUGGESTIONS = 100


@st.cache_data(ttl=3600)
def load_data():
    orders = pd.read_csv("orders.csv", parse_dates=["date"])
    customers = sorted(orders["customer"].unique().tolist())
    return orders, customers


st.title("Customer lookup")

orders, customers = load_data()

query = st.text_input("Search customers", placeholder="Type a name or number").strip()

if query:
    query_folded = query.casefold()
    matches = [c for c in customers if query_folded in c.casefold()]
else:
    matches = customers

total_matches = len(matches)
matches = matches[:MAX_SUGGESTIONS]

if not matches:
    st.info("No customers match your search.")
    st.stop()

if total_matches > len(matches):
    st.caption(
        f"Showing {len(matches):,} of {total_matches:,} matching customers. "
        "Refine your search to see more."
    )

customer = st.selectbox("Customer", matches)

rows = orders[orders["customer"] == customer]
col1, col2 = st.columns(2)
col1.metric("Orders", len(rows))
col2.metric("Revenue", f"${rows['revenue'].sum():,.2f}")
st.dataframe(rows.sort_values("date", ascending=False), hide_index=True)
