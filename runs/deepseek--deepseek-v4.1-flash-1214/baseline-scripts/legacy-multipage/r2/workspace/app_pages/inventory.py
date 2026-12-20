import streamlit as st

from lib.data import load_inventory

st.set_page_config(page_title="Inventory", page_icon=":material/inventory_2:")

st.title("Inventory", icon=":material/inventory_2:")

inventory = load_inventory()
all_categories = sorted(inventory["category"].unique())
categories = st.pills(
    "Category",
    all_categories,
    selection_mode="multi",
    default=all_categories,
)
inventory = inventory[inventory["category"].isin(categories or [])]

low = inventory[inventory["stock"] < inventory["reorder_level"]]
st.warning(
    f"{len(low)} items are below their reorder level.",
    title="Low stock",
)

st.subheader("Stock by category")
stock_by_category = (
    inventory.groupby("category", as_index=False)["stock"].sum().sort_values("category")
)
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
    alt="Total stock on hand by product category",
)

st.subheader("Items to reorder")
st.dataframe(
    low,
    hide_index=True,
    alt="Inventory items whose stock is below their reorder level",
)
