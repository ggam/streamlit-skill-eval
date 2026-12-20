import streamlit as st

from lib.data import load_inventory

st.title("Inventory", anchor=False)

inventory = load_inventory()
all_categories = sorted(inventory["category"].unique())
categories = st.pills(
    "Category", all_categories, selection_mode="multi", default=all_categories
)
inventory = inventory[inventory["category"].isin(categories)]

low = inventory[inventory["stock"] < inventory["reorder_level"]]
st.warning(f"{len(low)} items are below their reorder level", icon=":material/warning:")

stock = inventory.groupby("category", as_index=False)["stock"].sum()
with st.card("Stock by category"):
    st.echarts_chart(
        {
            "dataset": {"source": stock},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value"},
            "tooltip": {"trigger": "axis"},
            "series": [{"type": "bar", "encode": {"x": "category", "y": "stock"}}],
        },
        alt="Units in stock per category",
    )

with st.card("Items to reorder"):
    st.dataframe(low, hide_index=True, alt="Items whose stock is below the reorder level")
