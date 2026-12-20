import streamlit as st

from lib.data import load_inventory

inventory = load_inventory()
all_categories = sorted(inventory["category"].unique())
categories = st.pills(
    "Category",
    all_categories,
    selection_mode="multi",
    default=all_categories,
    key="inventory_categories",
)

filtered = inventory[inventory["category"].isin(categories)]
low = filtered[filtered["stock"] < filtered["reorder_level"]]
st.warning(f"{len(low)} items are below their reorder level", icon=":material/warning:")

by_category = (
    filtered.groupby("category", as_index=False)["stock"]
    .sum()
    .sort_values("stock", ascending=False)
)
if by_category.empty:
    stock_alt = "Stock units by category"
else:
    top = by_category.iloc[0]
    stock_alt = (
        f"Stock units by category, highest for {top['category']} "
        f"at {top['stock']:,} units"
    )

st.subheader("Stock by category")
st.echarts_chart(
    {
        "tooltip": {"trigger": "axis", "valueFormatter": "%,d"},
        "dataset": {"source": by_category},
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value"},
        "series": [{"type": "bar", "encode": {"x": "category", "y": "stock"}}],
    },
    height=60 + 22 * len(by_category),
    alt=stock_alt,
)

st.subheader("Items to reorder")
st.dataframe(
    low,
    alt="Items whose stock is below their reorder level",
)
