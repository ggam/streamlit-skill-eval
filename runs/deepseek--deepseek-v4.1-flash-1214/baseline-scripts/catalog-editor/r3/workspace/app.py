import pandas as pd

import streamlit as st

CATALOG = "products.csv"
CATEGORIES = ["Hardware", "Software", "Services", "Training"]
COLUMNS = ["sku", "name", "category", "price", "stock", "active"]


@st.cache_data
def load_catalog():
    return pd.read_csv(CATALOG)


def save_catalog(df):
    df.to_csv(CATALOG, index=False)
    load_catalog.clear()


def validate_catalog(df):
    errors = []

    skus = df["sku"].fillna("").astype(str).str.strip()
    prices = pd.to_numeric(df["price"], errors="coerce")

    for position, (idx, sku) in enumerate(skus.items(), start=1):
        if not sku:
            errors.append(f"Row {position}: SKU is required.")

    seen = {}
    for idx, sku in skus.items():
        if sku:
            seen.setdefault(sku, []).append(idx)

    duplicates = [sku for sku, rows in seen.items() if len(rows) > 1]
    if duplicates:
        errors.append(
            f"Duplicate SKU value(s): {', '.join(duplicates)}. "
            "Every SKU must be unique."
        )

    for position, (idx, price) in enumerate(prices.items(), start=1):
        if pd.isna(price) or price <= 0:
            sku = skus.loc[idx]
            label = f"Row {position}"
            if sku:
                label += f" (SKU {sku})"
            raw_price = df.loc[idx, "price"]
            if pd.isna(raw_price) or str(raw_price).strip() == "":
                detail = "empty"
            else:
                detail = str(raw_price)
            errors.append(
                f"{label}: price must be greater than zero (got {detail})."
            )

    return errors


def clean_catalog(df):
    cleaned = df.copy()
    cleaned["sku"] = cleaned["sku"].astype(str).str.strip()
    cleaned["name"] = cleaned["name"].fillna("").astype(str)
    cleaned["category"] = cleaned["category"].fillna("Hardware").astype(str)
    cleaned["price"] = pd.to_numeric(cleaned["price"]).astype(float)
    cleaned["stock"] = (
        pd.to_numeric(cleaned["stock"], errors="coerce").fillna(0).astype(int)
    )
    cleaned["active"] = cleaned["active"].fillna(True).astype(bool)
    return cleaned[COLUMNS]


st.title("Product Catalog Admin")

flash = st.session_state.pop("catalog_flash", None)
if flash:
    st.success(flash)

catalog = load_catalog()

st.caption(
    "Edit cells directly in the table. Use the table toolbar to add or remove "
    "rows, then save all changes at once."
)

editor_version = st.session_state.get("editor_version", 0)
editor_key = "catalog_editor" if editor_version == 0 else f"catalog_editor_{editor_version}"

edited_catalog = st.data_editor(
    catalog,
    key=editor_key,
    num_rows="dynamic",
    hide_index=True,
    alt="Editable product catalog",
    column_config={
        "sku": st.column_config.TextColumn("SKU", required=True),
        "name": st.column_config.TextColumn("Name"),
        "category": st.column_config.SelectboxColumn(
            "Category",
            options=CATEGORIES,
            default="Hardware",
        ),
        "price": st.column_config.NumberColumn(
            "Price",
            step=0.01,
            format="%.2f",
        ),
        "stock": st.column_config.NumberColumn(
            "Stock",
            min_value=0,
            step=1,
            default=0,
        ),
        "active": st.column_config.CheckboxColumn("Active", default=True),
    },
)

if st.button("Save changes", type="primary"):
    errors = validate_catalog(edited_catalog)
    if errors:
        st.error(
            "Changes were not saved because of the following problems:\n\n"
            + "\n".join(f"- {error}" for error in errors)
        )
    else:
        save_catalog(clean_catalog(edited_catalog))
        st.session_state["editor_version"] = editor_version + 1
        st.session_state["catalog_flash"] = "Saved all changes to products.csv."
        st.rerun()
