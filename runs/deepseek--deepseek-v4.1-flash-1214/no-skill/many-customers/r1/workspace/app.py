import unicodedata

import pandas as pd
import streamlit as st

# Keep the option list sent to the browser small: a selectbox with tens of
# thousands of options is expensive to serialize and render on every rerun.
MAX_SELECT_OPTIONS = 100


def _normalize(value):
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


@st.cache_data
def load_orders():
    orders = pd.read_csv("orders.csv", parse_dates=["date"])
    customers = sorted(orders["customer"].unique())
    # Precompute normalized search keys once so filtering doesn't have to
    # re-scan / normalize all customer names on every interaction.
    search_keys = [_normalize(customer) for customer in customers]
    return orders, customers, search_keys


@st.cache_data
def get_customer_rows(customer):
    orders, _, _ = load_orders()
    rows = orders.loc[orders["customer"] == customer]
    return rows.sort_values("date", ascending=False)


st.title("Customer lookup")

orders, customers, search_keys = load_orders()

query = st.text_input(
    "Search customer",
    placeholder="Type a name or customer number",
    key="customer_search",
)

normalized_query = _normalize(query.strip())
if normalized_query:
    matches = [
        customer
        for customer, key in zip(customers, search_keys)
        if normalized_query in key
    ]
else:
    matches = customers

if not matches:
    st.info(f"No customers match {query!r}.")
    st.stop()

visible_matches = matches[:MAX_SELECT_OPTIONS]
if len(matches) > len(visible_matches):
    st.caption(
        f"Showing {len(visible_matches):,} of {len(matches):,} matching "
        "customers. Keep typing to narrow the list."
    )

customer = st.selectbox("Customer", visible_matches)

rows = get_customer_rows(customer)
col1, col2 = st.columns(2)
col1.metric("Orders", len(rows))
col2.metric("Revenue", f"${rows['revenue'].sum():,.2f}")
st.dataframe(rows, hide_index=True)
