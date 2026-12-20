import streamlit as st

from lib.data import load_inventory

st.title("Inventory", icon=":material/inventory_2:")

inventory = load_inventory()
all_categories = sorted(inventory["category"].unique())
categories = st.pills(
    "Category",
    all_categories,
    default=all_categories,
    selection_mode="multi",
    key="categories",
)
inventory = inventory[inventory["category"].isin(categories)]

low = inventory[inventory["stock"] < inventory["reorder_level"]]
st.warning(
    f"**{len(low):,}** items are below their reorder level",
    icon=":material/warning:",
)

st.subheader("Stock by category")
stock_by_category = inventory.groupby("category", as_index=False)["stock"].sum()
if stock_by_category.empty:
    st.info("No stock to display for the selected categories.")
else:
    top_category = stock_by_category.loc[
        stock_by_category["stock"].idxmax(), "category"
    ]
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": stock_by_category},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value"},
            "series": [{"type": "bar", "name": "Stock"}],
        },
        alt=f"Total stock by category, highest in {top_category}",
    )

st.subheader("Items to reorder")
st.dataframe(
    low,
    hide_index=True,
    alt="Items with stock below their reorder level",
)
