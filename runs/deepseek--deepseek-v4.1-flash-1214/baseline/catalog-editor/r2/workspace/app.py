import math

import pandas as pd
import streamlit as st

CATALOG = "products.csv"
CATEGORIES = ["Hardware", "Software", "Services", "Training"]
EDITOR_KEY = "catalog_editor"


@st.cache_data
def load_catalog():
    return pd.read_csv(CATALOG)


def save_catalog(df):
    df.to_csv(CATALOG, index=False)


def validate_catalog(df):
    """Return a list of human-readable validation errors for the edited table."""
    errors = []
    skus = df["sku"].astype("string").str.strip()
    prices = pd.to_numeric(df["price"], errors="coerce")

    for pos in range(len(df)):
        row_label = f"Row {pos + 1}"
        sku = skus.iloc[pos]
        if pd.isna(sku) or sku == "":
            errors.append(f"{row_label}: SKU is required.")

        price = prices.iloc[pos]
        if pd.isna(price) or not math.isfinite(float(price)):
            errors.append(
                f"{row_label}: Price must be a number greater than 0."
            )
        elif price <= 0:
            errors.append(
                f"{row_label}: Price must be greater than 0 (got {price})."
            )

    non_blank_skus = skus.dropna()
    non_blank_skus = non_blank_skus[non_blank_skus != ""]
    duplicates = sorted(set(non_blank_skus[non_blank_skus.duplicated(keep=False)]))
    for sku in duplicates:
        errors.append(
            f"Duplicate SKU '{sku}': every SKU must be unique."
        )

    return errors


def prepare_catalog(df):
    """Normalize edited values to the types stored in the CSV file."""
    clean = df.copy()
    clean["sku"] = clean["sku"].astype("string").str.strip()
    clean["name"] = clean["name"].fillna("").astype(str)
    clean["category"] = clean["category"].fillna("").astype(str)
    clean["price"] = pd.to_numeric(clean["price"], errors="raise").astype(float)
    clean["stock"] = (
        pd.to_numeric(clean["stock"], errors="coerce").fillna(0).astype(int)
    )
    clean["active"] = clean["active"].fillna(False).astype(bool)
    return clean.reset_index(drop=True)


st.title("Product Catalog Admin")

if "save_message" in st.session_state:
    st.success(st.session_state.pop("save_message"))

catalog = load_catalog()

st.subheader("All Products")
st.caption("Edit cells directly, add rows with +, and select rows to delete them.")

edited_catalog = st.data_editor(
    catalog,
    key=EDITOR_KEY,
    num_rows="dynamic",
    hide_index=True,
    alt="Editable product catalog",
    column_config={
        "sku": st.column_config.TextColumn("SKU"),
        "name": st.column_config.TextColumn("Name"),
        "category": st.column_config.SelectboxColumn(
            "Category", options=CATEGORIES
        ),
        "price": st.column_config.NumberColumn(
            "Price", min_value=0.01, format="$%.2f"
        ),
        "stock": st.column_config.NumberColumn("Stock", min_value=0, step=1),
        "active": st.column_config.CheckboxColumn("Active"),
    },
)

if st.button("Save changes", type="primary"):
    errors = validate_catalog(edited_catalog)
    if errors:
        st.error(
            "Nothing was saved because the catalog contains errors:\n\n"
            + "\n".join(f"- {error}" for error in errors),
            title="Invalid catalog",
        )
    else:
        save_catalog(prepare_catalog(edited_catalog))
        load_catalog.clear()
        st.session_state.pop(EDITOR_KEY, None)
        st.session_state["save_message"] = "Saved all changes."
        st.rerun()
