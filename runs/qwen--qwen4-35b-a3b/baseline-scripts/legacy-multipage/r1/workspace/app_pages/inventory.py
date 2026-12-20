import streamlit as st

from lib.data import load_inventory

inventory = load_inventory()
all_categories = sorted(inventory["category"].unique())
categories = st.pills(
    "Category",
    all_categories,
    selection_mode="multi",
    default=all_categories,
)
inventory = inventory[inventory["category"].isin(categories)]

low = inventory[inventory["stock"] < inventory["reorder_level"]]
st.warning(f"{len(low)} items are below their reorder level.")

st.subheader("Stock by category")
stock_by_category = inventory.groupby("category", as_index=False)["stock"].sum()
st.echarts_chart(
    {
        "dataset": {"source": stock_by_category},
        "tooltip": {"trigger": "axis"},
        "xAxis": {"type": "category"},
        "yAxis": {},
        "series": [{"type": "bar", "encode": {"x": "category", "y": "stock"}}],
    },
    alt="Stock on hand by product category",
)

st.subheader("Items to reorder")
st.dataframe(low, hide_index=True, alt="Items below their reorder level")