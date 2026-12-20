import streamlit as st

from lib.data import load_inventory

st.set_page_config(layout="wide")

st.title("Inventory", icon=":material/inventory_2:")

inventory = load_inventory()
all_categories = sorted(inventory["category"].unique())
categories = st.pills(
    "Category",
    all_categories,
    selection_mode="multi",
    default=all_categories,
    key="inventory_categories",
)
inventory = inventory[inventory["category"].isin(categories or [])]

low = inventory[inventory["stock"] < inventory["reorder_level"]]
st.warning(f"**{len(low)}** items are below their reorder level.")

st.subheader("Stock by category")
stock_by_category = (
    inventory.groupby("category", as_index=False)["stock"]
    .sum()
    .sort_values("category")
)
if stock_by_category.empty:
    stock_alt = "Total stock by category, with no categories selected"
else:
    top_category = stock_by_category.loc[stock_by_category["stock"].idxmax()]
    stock_alt = (
        f"Total stock by category, highest in {top_category['category']} "
        f"at {top_category['stock']:,.0f} units"
    )

st.echarts_chart(
    {
        "dataset": {"source": stock_by_category},
        "tooltip": {"trigger": "axis", "valueFormatter": "%,d"},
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
    alt=stock_alt,
)

st.subheader("Items to reorder")
st.dataframe(
    low.reset_index(drop=True),
    hide_index=True,
    alt="Items whose stock is below their reorder level",
)
