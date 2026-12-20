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
    """Return a cleaned copy of the catalog and a list of validation errors."""
    cleaned = df.reset_index(drop=True).copy()
    original = df.reset_index(drop=True)

    for column in ("sku", "name", "category"):
        cleaned[column] = cleaned[column].fillna("").astype(str).str.strip()

    cleaned["price"] = pd.to_numeric(cleaned["price"], errors="coerce")
    errors = []

    # SKUs must be present and unique (case-insensitive).
    for i, sku in cleaned["sku"].items():
        if not sku:
            errors.append(f"Row {i + 1}: SKU is required.")

    sku_keys = cleaned["sku"].str.casefold()
    non_blank = cleaned["sku"] != ""
    duplicate_keys = sku_keys[non_blank & sku_keys.duplicated(keep=False)].unique()
    for key in duplicate_keys:
        matching_rows = cleaned[non_blank & (sku_keys == key)]
        row_numbers = ", ".join(str(i + 1) for i in matching_rows.index)
        skus = ", ".join(sorted(set(matching_rows["sku"])))
        errors.append(
            f"Duplicate SKU(s) {skus} found in rows {row_numbers}. "
            "Every SKU must be unique."
        )

    # Prices must be greater than zero.
    for i, price in cleaned["price"].items():
        if pd.isna(price) or price <= 0:
            sku = cleaned.at[i, "sku"]
            detail = f" (SKU {sku})" if sku else ""
            errors.append(
                f"Row {i + 1}{detail}: price must be greater than zero "
                f"(got {original.at[i, 'price']})."
            )

    return cleaned, errors


st.set_page_config(page_title="Product catalog admin")
st.session_state.setdefault("editor_revision", 0)

st.title("Product catalog admin")

flash = st.session_state.pop("catalog_flash", None)
if flash:
    st.success(flash)

catalog = load_catalog()

st.caption(
    "Edit cells directly, add rows at the bottom, or select rows and delete them. "
    "Save everything in one go."
)

edited_catalog = st.data_editor(
    catalog,
    key=f"catalog_editor_{st.session_state.editor_revision}",
    num_rows="dynamic",
    hide_index=True,
    column_config={
        "sku": st.column_config.TextColumn("SKU", required=True),
        "name": st.column_config.TextColumn("Name", required=True),
        "category": st.column_config.SelectboxColumn(
            "Category", options=CATEGORIES, required=True
        ),
        "price": st.column_config.NumberColumn(
            "Price",
            help="Price must be greater than zero.",
            format="$%.2f",
            step=0.01,
            required=True,
        ),
        "stock": st.column_config.NumberColumn(
            "Stock", min_value=0, step=1, default=0
        ),
        "active": st.column_config.CheckboxColumn("Active", default=True),
    },
    alt="Editable product catalog table",
)

if st.button("Save changes", icon=":material/save:", type="primary"):
    cleaned, errors = validate_catalog(edited_catalog)

    if errors:
        st.error(
            "Cannot save changes:\n\n" + "\n".join(f"- {error}" for error in errors),
            title="Invalid catalog",
        )
    else:
        cleaned["stock"] = (
            pd.to_numeric(cleaned["stock"], errors="coerce").fillna(0).astype(int)
        )
        cleaned["active"] = cleaned["active"].fillna(False).astype(bool)
        save_catalog(cleaned[COLUMNS])

        st.session_state.editor_revision += 1
        st.session_state.catalog_flash = (
            f"Saved {len(cleaned)} products to {CATALOG}."
        )
        st.rerun()
