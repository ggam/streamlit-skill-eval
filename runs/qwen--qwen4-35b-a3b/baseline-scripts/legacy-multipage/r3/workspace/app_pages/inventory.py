import streamlit as st

from lib.data import load_inventory

inventory = load_inventory()
all_categories = sorted(inventory["category"].unique())
categories = st.multiselect("Category", all_categories, default=all_categories)
inventory = inventory[inventory["category"].isin(categories)]

low = inventory[inventory["stock"] < inventory["reorder_level"]]
st.warning(f"{len(low)} items are below their reorder level.")

st.subheader("Stock by category")
by_category = inventory.groupby("category", as_index=False)["stock"].sum()
st.echarts_chart(
    {
        "tooltip": {"valueFormatter": "%,d"},
        "dataset": {"source": by_category},
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value"},
        "series": [{"type": "bar", "encode": {"x": "category", "y": "stock"}}],
    },
    alt="Stock on hand by category",
)

st.subheader("Items to reorder")
st.dataframe(low, alt="Items below their reorder level")