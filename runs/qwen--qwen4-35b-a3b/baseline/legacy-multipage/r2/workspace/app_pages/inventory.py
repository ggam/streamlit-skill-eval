import streamlit as st

from lib.data import load_inventory

inventory = load_inventory()
categories = sorted(inventory["category"].unique())
selected = st.pills(
    "Category",
    categories,
    selection_mode="multi",
    default=categories,
    key="inventory_categories",
)
inventory = inventory[inventory["category"].isin(selected)]

low = inventory[inventory["stock"] < inventory["reorder_level"]]
st.warning(f"{len(low)} items are below their reorder level.")

by_category = inventory.groupby("category", as_index=False)["stock"].sum()
st.subheader("Stock by category")
if by_category.empty:
    chart_alt = "No stock to chart for the selected categories."
else:
    top = by_category.loc[by_category["stock"].idxmax()]
    chart_alt = (
        f"Stock on hand by category; {top['category']} holds the most "
        f"with {int(top['stock']):,} units."
    )
st.echarts_chart(
    {
        "dataset": {"source": by_category},
        "tooltip": {"trigger": "axis", "valueFormatter": "%,d"},
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value"},
        "series": [{"type": "bar"}],
    },
    alt=chart_alt,
)

st.subheader("Items to reorder")
st.dataframe(
    low,
    hide_index=True,
    alt="Items whose stock has fallen below their reorder level.",
)
