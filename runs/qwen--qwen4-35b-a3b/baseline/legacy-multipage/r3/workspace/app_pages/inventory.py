import streamlit as st

from lib.data import load_inventory

inventory = load_inventory()
all_categories = sorted(inventory["category"].unique())
categories = st.pills(
    "Category",
    all_categories,
    selection_mode="multi",
    default=all_categories,
    key="category",
)
inventory = inventory[inventory["category"].isin(categories or [])]

low = inventory[inventory["stock"] < inventory["reorder_level"]]
st.warning(f"{len(low)} items are below their reorder level.")

stock_by_category = (
    inventory.groupby("category")["stock"].sum().rename("stock").reset_index()
)

st.subheader("Stock by category")
st.echarts_chart(
    {
        "tooltip": {"trigger": "axis"},
        "dataset": {"source": stock_by_category},
        "xAxis": {"type": "category"},
        "yAxis": {},
        "series": [{"type": "bar"}],
    },
    alt="Total stock units by category",
)

st.subheader("Items to reorder")
st.dataframe(low, alt="Items whose stock is below their reorder level")