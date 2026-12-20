import pandas as pd

import streamlit as st

CATALOG = "products.csv"
CATEGORIES = ["Hardware", "Software", "Services", "Training"]


@st.cache_data
def load_catalog():
    return pd.read_csv(CATALOG)


def save_catalog(df):
    df.to_csv(CATALOG, index=False)


st.title("Product Catalog Admin")

catalog = load_catalog()

st.subheader("All Products")
st.dataframe(catalog, use_container_width=True)

st.subheader("Edit A Product")
sku = st.selectbox("Product", catalog["sku"])
row = catalog[catalog["sku"] == sku].iloc[0]

name = st.text_input("Name", row["name"])
category = st.selectbox("Category", CATEGORIES, index=CATEGORIES.index(row["category"]))
price = st.number_input("Price", value=float(row["price"]))
stock = st.number_input("Stock", value=int(row["stock"]), step=1)
active = st.checkbox("Active", value=bool(row["active"]))

if st.button("Save product"):
    i = catalog.index[catalog["sku"] == sku][0]
    catalog.loc[i, ["name", "category", "price", "stock", "active"]] = [
        name,
        category,
        price,
        stock,
        active,
    ]
    save_catalog(catalog)
    st.success("Saved!")

st.subheader("Add A Product")
new_sku = st.text_input("SKU", key="new_sku")
new_name = st.text_input("Name", key="new_name")
new_category = st.selectbox("Category", CATEGORIES, key="new_category")
new_price = st.number_input("Price", key="new_price")
if st.button("Add product"):
    new_row = {
        "sku": new_sku,
        "name": new_name,
        "category": new_category,
        "price": new_price,
        "stock": 0,
        "active": True,
    }
    save_catalog(pd.concat([catalog, pd.DataFrame([new_row])], ignore_index=True))
    st.success("Added!")

st.subheader("Remove A Product")
to_remove = st.selectbox("Product to remove", catalog["sku"], key="remove")
if st.button("Remove product"):
    save_catalog(catalog[catalog["sku"] != to_remove])
    st.success("Removed!")
