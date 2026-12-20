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

filtered = inventory[inventory["category"].isin(categories or [])]
low = filtered[filtered["stock"] < filtered["reorder_level"]]

st.warning(f"{len(low)} items are below their reorder level.", icon=":material/warning:")

st.subheader("Stock by category")
by_category = filtered.groupby("category", as_index=False)["stock"].sum()
if len(by_category):
    top = by_category.loc[by_category["stock"].idxmax(), "category"]
    leader = f"; {top} holds the most units"
else:
    leader = ""
st.echarts_chart(
    {
        "tooltip": {"valueFormatter": "%,d"},
        "dataset": {"source": by_category},
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value"},
        "series": [
            {
                "type": "bar",
                "name": "Units in stock",
                "encode": {"x": "category", "y": "stock"},
            }
        ],
    },
    alt=f"Stock on hand by category{leader}.",
)

st.subheader("Items to reorder")
st.dataframe(low, alt="Items below their reorder level")