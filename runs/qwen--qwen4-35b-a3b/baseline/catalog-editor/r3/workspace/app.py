import pandas as pd

import streamlit as st

CATALOG = "products.csv"
CATEGORIES = ["Hardware", "Software", "Services", "Training"]


@st.cache_data
def load_catalog():
    return pd.read_csv(CATALOG)


def save_catalog(df):
    df.to_csv(CATALOG, index=False)
    # Drop the cached copy so the next rerun reads the file we just wrote.
    load_catalog.clear()


def validate(df):
    """Return human-readable problems; an empty list means the catalog is valid."""
    problems = []

    for pos, row in enumerate(df.itertuples(index=False), start=1):
        sku = row.sku
        if pd.isna(sku) or not str(sku).strip():
            problems.append(f"Row {pos}: SKU is missing.")
            continue
        price = row.price
        if pd.isna(price):
            problems.append(f"Row {pos} ({sku}): price is missing, but must be a number greater than 0.")
        elif price <= 0:
            problems.append(f"Row {pos} ({sku}): price {price:g} is not greater than 0.")

    skus = df["sku"].dropna().astype(str)
    for sku, count in skus[skus.duplicated(keep=False)].value_counts().items():
        rows = ", ".join(str(pos) for pos in skus.index[skus == sku] + 1)
        problems.append(f"SKU {sku} is used by {count} rows (rows {rows}); every SKU must be unique.")

    return problems


st.title("Product Catalog Admin")

catalog = load_catalog()

st.subheader("Products")
edited = st.data_editor(
    catalog,
    key="catalog_editor",
    num_rows="dynamic",
    hide_index=True,
    alt="Product catalog: edit cells, add rows, or delete rows before saving",
    column_config={
        "sku": st.column_config.TextColumn(required=True),
        "name": st.column_config.TextColumn(),
        "category": st.column_config.SelectboxColumn(options=CATEGORIES, required=True),
        "price": st.column_config.NumberColumn(format="$%.2f"),
        "stock": st.column_config.NumberColumn(format="%d"),
        "active": st.column_config.CheckboxColumn(),
    },
)

if st.button("Save all changes"):
    problems = validate(edited)
    if problems:
        st.error(
            "Nothing was saved. Fix the problems below and save again:\n\n"
            + "\n".join(f"- {p}" for p in problems),
            title="Catalog not saved",
        )
    else:
        to_save = edited.copy()
        # Rows added in the table start empty; give new products sensible defaults.
        to_save["stock"] = to_save["stock"].fillna(0).astype(int)
        to_save["active"] = to_save["active"].fillna(True)
        save_catalog(to_save)
        del st.session_state["catalog_editor"]
        st.session_state["saved"] = True
        st.rerun()

if st.session_state.pop("saved", False):
    st.toast("Catalog saved.", icon="✅")