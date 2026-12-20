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
    load_catalog.clear()


def _is_blank(value):
    return pd.isna(value) or str(value).strip() == ""


def validate_catalog(df):
    """Return a cleaned catalog and a list of validation errors."""
    work = df.copy().reset_index(drop=True).reindex(columns=COLUMNS)
    errors = []

    for column in ("sku", "name", "category"):
        work[column] = (
            work[column].fillna("").astype(str).str.strip()
        )

    prices = pd.to_numeric(work["price"], errors="coerce")
    stocks = pd.to_numeric(work["stock"], errors="coerce")

    active_values = []
    for value in work["active"]:
        if _is_blank(value):
            active_values.append(False)
        elif isinstance(value, str):
            active_values.append(value.strip().lower() in {"true", "1", "yes"})
        else:
            active_values.append(bool(value))

    cleaned_stocks = []
    seen_skus = {}

    for i in range(len(work)):
        row_number = i + 1
        sku = work.at[i, "sku"]
        name = work.at[i, "name"]
        category = work.at[i, "category"]
        label = f"Row {row_number}" + (f" (SKU {sku})" if sku else "")

        if not sku:
            errors.append(f"Row {row_number}: SKU is required.")
        elif sku in seen_skus:
            errors.append(
                f"{label}: SKU is duplicated (also used in row {seen_skus[sku]})."
            )
        else:
            seen_skus[sku] = row_number

        if not name:
            errors.append(f"{label}: Name is required.")

        if not category:
            errors.append(f"{label}: Category is required.")
        elif category not in CATEGORIES:
            errors.append(
                f"{label}: Category must be one of {', '.join(CATEGORIES)}."
            )

        price = prices.at[i]
        if pd.isna(price) or not math.isfinite(float(price)):
            errors.append(f"{label}: Price is required and must be a number.")
        elif float(price) <= 0:
            errors.append(f"{label}: Price must be greater than zero.")

        stock = stocks.at[i]
        if pd.isna(stock):
            cleaned_stocks.append(0)
        elif (
            not math.isfinite(float(stock))
            or float(stock) < 0
            or float(stock) != int(stock)
        ):
            errors.append(f"{label}: Stock must be a whole number of zero or more.")
            cleaned_stocks.append(0)
        else:
            cleaned_stocks.append(int(stock))

    if not errors:
        work["price"] = prices.astype(float)
        work["stock"] = cleaned_stocks
        work["active"] = active_values

    return work, errors


st.set_page_config(page_title="Product catalog admin")

st.title("Product Catalog Admin")

if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))

catalog = load_catalog()

st.subheader("All Products")
st.caption(
    "Edit cells directly, add new rows at the bottom, and select rows to delete. "
    "Save to apply all changes at once."
)

st.session_state.setdefault("editor_revision", 0)
editor_key = f"catalog_editor_{st.session_state['editor_revision']}"

edited_catalog = st.data_editor(
    catalog,
    key=editor_key,
    num_rows="dynamic",
    hide_index=True,
    column_config={
        "sku": st.column_config.TextColumn("SKU", required=True),
        "name": st.column_config.TextColumn("Name", required=True),
        "category": st.column_config.SelectboxColumn(
            "Category", options=CATEGORIES, required=True
        ),
        "price": st.column_config.NumberColumn("Price", format="%.2f"),
        "stock": st.column_config.NumberColumn("Stock", step=1),
        "active": st.column_config.CheckboxColumn("Active"),
    },
    alt="Editable table of product catalog entries",
)

if st.button("Save changes", type="primary"):
    cleaned_catalog, errors = validate_catalog(edited_catalog)
    if errors:
        st.error(
            "The catalog was not saved because of the following issues:\n\n"
            + "\n".join(f"- {error}" for error in errors)
        )
    else:
        save_catalog(cleaned_catalog)
        st.session_state["editor_revision"] += 1
        st.session_state["flash"] = (
            f"Saved {len(cleaned_catalog)} product(s) to the catalog."
        )
        st.rerun()
