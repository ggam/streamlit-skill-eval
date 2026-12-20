import streamlit as st

from lib.data import load_inventory

st.title("Inventory", icon=":material/inventory_2:")

inventory = load_inventory()
all_categories = sorted(inventory["category"].unique())
categories = st.multiselect("Category", all_categories, default=all_categories)
inventory = inventory[inventory["category"].isin(categories)]

low = inventory[inventory["stock"] < inventory["reorder_level"]]
st.warning(
    f"{len(low)} items are below their reorder level.",
    icon=":material/warning:",
)

stock_by_category = inventory.groupby("category", as_index=False)["stock"].sum()
st.subheader("Stock by category")
st.echarts_chart(
    {
        "dataset": {"source": stock_by_category},
        "tooltip": {"trigger": "axis"},
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value"},
        "series": [
            {
                "type": "bar",
                "name": "Stock",
                "encode": {"x": "category", "y": "stock"},
            }
        ],
    },
    alt="Total stock on hand by inventory category",
)

st.subheader("Items to reorder")
st.dataframe(
    low,
    hide_index=True,
    alt="Inventory items with stock below their reorder level",
)
