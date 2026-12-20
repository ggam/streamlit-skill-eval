import streamlit as st
import streamlit.components.v1 as components

from lib.data import load_inventory

st.set_page_config(page_title="Inventory", page_icon="📦", layout="wide")

st.title("📦 Inventory")

inventory = load_inventory()
all_categories = sorted(inventory["category"].unique())
categories = st.multiselect("Category", all_categories, default=all_categories)
inventory = inventory[inventory["category"].isin(categories)]

low = inventory[inventory["stock"] < inventory["reorder_level"]]
components.html(
    f"""
    <div style="padding: 12px; border-radius: 8px; background: #fff3cd;
                color: #856404; font-family: sans-serif;">
      ⚠️ <b>{len(low)}</b> items are below their reorder level
    </div>
    """,
    height=60,
)

st.subheader("Stock by category")
st.bar_chart(inventory.groupby("category")["stock"].sum(), use_container_width=True)

st.subheader("Items to reorder")
st.dataframe(low, use_container_width=True)
