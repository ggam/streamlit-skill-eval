import math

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
    # The catalog is cached, so clear it after writing to make the next read fresh.
    load_catalog.clear()


def clean_catalog(df):
    cleaned = df.copy()

    for column in ["sku", "name", "category"]:
        cleaned[column] = cleaned[column].map(
            lambda value: "" if pd.isna(value) else str(value).strip()
        )

    cleaned["category"] = cleaned["category"].replace("", CATEGORIES[0])
    cleaned["price"] = pd.to_numeric(cleaned["price"], errors="coerce")
    cleaned["stock"] = pd.to_numeric(cleaned["stock"], errors="coerce").fillna(0).astype(int)
    cleaned["active"] = cleaned["active"].fillna(True).astype(bool)

    return cleaned[COLUMNS]


def validate_catalog(df):
    errors = []
    seen_skus = {}

    for position, (_, row) in enumerate(df.iterrows(), start=1):
        sku = row["sku"]
        if not sku:
            errors.append(f"Row {position}: SKU is required.")
        else:
            key = sku.casefold()
            if key in seen_skus:
                errors.append(
                    f"Duplicate SKU '{sku}' in rows {seen_skus[key]} and {position}. "
                    "Every SKU must be unique."
                )
            else:
                seen_skus[key] = position

        price = row["price"]
        if pd.isna(price) or not math.isfinite(float(price)) or float(price) <= 0:
            sku_label = f" (SKU '{sku}')" if sku else ""
            errors.append(
                f"Row {position}{sku_label}: Price must be a number greater than zero."
            )

    return errors


st.title("Product Catalog Admin")

st.session_state.setdefault("catalog_editor_version", 0)

if "catalog_saved_message" in st.session_state:
    st.success(st.session_state.pop("catalog_saved_message"))

catalog = load_catalog()

st.subheader("All Products")
st.caption(
    "Edit cells directly in the table. Use the table controls to add or delete rows, "
    "then save all changes at once."
)

edited_catalog = st.data_editor(
    catalog,
    key=f"catalog_editor_{st.session_state.catalog_editor_version}",
    num_rows="dynamic",
    hide_index=True,
    alt="Editable product catalog",
    column_config={
        "sku": st.column_config.TextColumn("SKU", required=True),
        "name": st.column_config.TextColumn("Name"),
        "category": st.column_config.SelectboxColumn(
            "Category",
            options=CATEGORIES,
            required=True,
            default=CATEGORIES[0],
        ),
        "price": st.column_config.NumberColumn(
            "Price",
            format="%.2f",
            step=0.01,
            required=True,
            default=0.0,
        ),
        "stock": st.column_config.NumberColumn(
            "Stock",
            format="%d",
            step=1,
            min_value=0,
            required=True,
            default=0,
        ),
        "active": st.column_config.CheckboxColumn("Active", default=True),
    },
)

if st.button("Save all changes", type="primary"):
    cleaned_catalog = clean_catalog(edited_catalog)
    errors = validate_catalog(cleaned_catalog)

    if errors:
        st.error(
            "Catalog was not saved because some entries are invalid:\n\n"
            + "\n".join(f"- {error}" for error in errors)
        )
    else:
        save_catalog(cleaned_catalog)
        st.session_state.catalog_editor_version += 1
        st.session_state.catalog_saved_message = (
            f"Saved {len(cleaned_catalog)} products."
        )
        st.rerun()
