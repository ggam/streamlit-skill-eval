import pandas as pd

import streamlit as st

CATALOG = "products.csv"
CATEGORIES = ["Hardware", "Software", "Services", "Training"]


@st.cache_data
def load_catalog():
    return pd.read_csv(CATALOG)


def save_catalog(df):
    df.to_csv(CATALOG, index=False)


def validate_catalog(df):
    """Return a list of human-readable problems; empty means the data is valid."""
    errors = []

    skus = df["sku"].astype(str).str.strip()
    missing_sku = skus.eq("") | skus.eq("nan")
    for pos in df.index[missing_sku]:
        errors.append(f"Row {pos + 1}: SKU is required.")

    duplicate_skus = skus[skus.duplicated(keep=False) & ~missing_sku]
    for sku in sorted(duplicate_skus.unique()):
        count = (duplicate_skus == sku).sum()
        errors.append(f"SKU '{sku}' appears {count} times; SKUs must be unique.")

    bad_price = df["price"].isna() | (df["price"] <= 0)
    for pos in df.index[bad_price]:
        sku = skus.iloc[pos]
        label = f"'{sku}'" if sku not in ("", "nan") else "row without SKU"
        errors.append(f"Product {label} (row {pos + 1}): price must be greater than zero.")

    return errors


st.title("Product Catalog Admin")
st.caption(
    "Edit cells directly, add rows at the bottom, and delete rows with the "
    "row menu. Changes are saved to products.csv only when you press "
    "'Save changes'."
)

catalog = load_catalog()

edited = st.data_editor(
    catalog,
    key="catalog_editor",
    num_rows="dynamic",
    hide_index=True,
    alt="Editable list of all products in the catalog",
    column_config={
        "sku": st.column_config.TextColumn("SKU"),
        "name": st.column_config.TextColumn("Name"),
        "category": st.column_config.SelectboxColumn(
            "Category", options=CATEGORIES
        ),
        "price": st.column_config.NumberColumn("Price", format="$%.2f"),
        "stock": st.column_config.NumberColumn("Stock", format="%d", step=1),
        "active": st.column_config.CheckboxColumn("Active"),
    },
)

if st.button("Save changes", type="primary"):
    errors = validate_catalog(edited)
    if errors:
        st.error(
            "Nothing was saved. Fix these problems and try again:",
            icon=":material/error:",
        )
        for error in errors:
            st.markdown(f"- {error}")
    else:
        cleaned = edited.copy()
        cleaned["sku"] = cleaned["sku"].astype(str).str.strip()
        cleaned["price"] = cleaned["price"].astype(float)
        cleaned["stock"] = cleaned["stock"].fillna(0).astype(int)
        cleaned["active"] = cleaned["active"].fillna(False).astype(bool)
        save_catalog(cleaned)
        # Drop the cached copy so the next read picks up the new file
        # instead of showing the stale values from before the save.
        load_catalog.clear()
        st.success("Saved all changes.", icon=":material/check:")