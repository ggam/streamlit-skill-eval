import streamlit as st

from lib.data import load_inventory

st.title("Inventory", icon=":material/inventory_2:")

inventory = load_inventory()
all_categories = sorted(inventory["category"].unique())
categories = (
    st.pills(
        "Category",
        all_categories,
        default=all_categories,
        selection_mode="multi",
        key="inventory_categories",
    )
    or []
)
inventory = inventory[inventory["category"].isin(categories)]

low = inventory[inventory["stock"] < inventory["reorder_level"]]
st.warning(f"**{len(low)}** items are below their reorder level.")

stock_by_category = inventory.groupby("category")["stock"].sum().reset_index()
st.subheader("Stock by category")
st.echarts_chart(
    {
        "tooltip": {"trigger": "axis"},
        "dataset": {"source": stock_by_category},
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
    alt="Stock on hand by category for the selected categories",
)

st.subheader("Items to reorder")
st.dataframe(
    low,
    hide_index=True,
    alt="Items below their reorder level",
)
