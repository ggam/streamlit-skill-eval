import pandas as pd

import streamlit as st

CATALOG = "products.csv"
CATEGORIES = ["Hardware", "Software", "Services", "Training"]


@st.cache_data
def load_catalog():
    return pd.read_csv(CATALOG)


def save_catalog(df):
    df.to_csv(CATALOG, index=False)
    # Drop the cached copy so the next rerun reads what we just saved
    # instead of serving stale values.
    load_catalog.clear()


def validate_catalog(df):
    """Return a list of human-readable problems; empty list means valid."""
    errors = []

    skus = df["sku"].astype("string").str.strip()

    missing = skus.isna() | (skus == "")
    if missing.any():
        rows = ", ".join(str(i + 2) for i in df.index[missing])
        errors.append(f"SKU is required in row(s) {rows}.")

    duplicates = skus[skus.notna() & (skus != "")]
    dupe_skus = duplicates[duplicates.duplicated(keep=False)]
    for sku in sorted(dupe_skus.unique()):
        errors.append(f"SKU {sku} appears more than once; SKUs must be unique.")

    bad_price = df["price"].isna() | (df["price"] <= 0)
    if bad_price.any():
        rows = ", ".join(str(i + 2) for i in df.index[bad_price])
        errors.append(
            f"Price must be greater than zero in row(s) {rows} "
            "(row numbers include the header)."
        )

    return errors


st.title("Product Catalog Admin")
st.caption(
    "Edit cells, add rows, or delete rows in the table, then save everything "
    "in one go."
)

catalog = load_catalog()

edited = st.data_editor(
    catalog,
    key="catalog_editor",
    num_rows="dynamic",
    hide_index=True,
    column_config={
        "sku": st.column_config.TextColumn("SKU"),
        "name": st.column_config.TextColumn("Name"),
        "category": st.column_config.SelectboxColumn(
            "Category", options=CATEGORIES
        ),
        "price": st.column_config.NumberColumn("Price", format="$%.2f"),
        "stock": st.column_config.NumberColumn("Stock", step=1),
        "active": st.column_config.CheckboxColumn("Active"),
    },
    alt="Editable table of all products: SKU, name, category, price, stock, and active status",
)

if st.button("Save changes"):
    errors = validate_catalog(edited)
    if errors:
        st.error(
            "**Nothing was saved. Please fix:**\n"
            + "\n".join(f"- {e}" for e in errors)
        )
    else:
        save_catalog(edited)
        st.success("Catalog saved!")