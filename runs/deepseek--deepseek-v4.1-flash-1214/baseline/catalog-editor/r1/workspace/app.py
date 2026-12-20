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
    # The cached copy must be invalidated so the next rerun reads what was saved.
    load_catalog.clear()


def _is_missing(value):
    return pd.isna(value) or (isinstance(value, str) and not value.strip())


def validate_catalog(df):
    """Return a list of human-readable validation errors for the catalog."""
    errors = []

    missing_columns = [column for column in COLUMNS if column not in df.columns]
    if missing_columns:
        return [f"Missing required column(s): {', '.join(missing_columns)}."]

    sku_rows = {}
    for row_number, (_, row) in enumerate(df.iterrows(), start=1):
        sku = "" if _is_missing(row["sku"]) else str(row["sku"]).strip()
        row_label = f"Row {row_number}" + (f" (SKU {sku})" if sku else "")

        if not sku:
            errors.append(f"{row_label}: SKU is required.")
        else:
            sku_rows.setdefault(sku, []).append(row_number)

        if _is_missing(row["name"]):
            errors.append(f"{row_label}: product name is required.")

        category = "" if _is_missing(row["category"]) else str(row["category"]).strip()
        if category not in CATEGORIES:
            errors.append(
                f"{row_label}: category must be one of {', '.join(CATEGORIES)}."
            )

        price = pd.to_numeric(row["price"], errors="coerce")
        if _is_missing(row["price"]) or pd.isna(price) or not math.isfinite(price) or price <= 0:
            errors.append(f"{row_label}: price must be greater than zero.")

        stock = pd.to_numeric(row["stock"], errors="coerce")
        if (
            _is_missing(row["stock"])
            or pd.isna(stock)
            or not math.isfinite(stock)
            or stock < 0
            or stock != int(stock)
        ):
            errors.append(f"{row_label}: stock must be a whole number of 0 or more.")

    for sku, rows in sku_rows.items():
        if len(rows) > 1:
            row_list = ", ".join(str(row) for row in rows)
            errors.append(
                f"Duplicate SKU '{sku}' appears in rows {row_list}. "
                "Every SKU must be unique."
            )

    return errors


def normalize_catalog(df):
    """Clean and type the edited table before writing it to disk."""
    clean = df.copy()

    for column in COLUMNS:
        if column not in clean.columns:
            clean[column] = None

    clean = clean[COLUMNS]
    clean["sku"] = clean["sku"].astype(str).str.strip()
    clean["name"] = clean["name"].astype(str).str.strip()
    clean["category"] = clean["category"].astype(str).str.strip()
    clean["price"] = pd.to_numeric(clean["price"], errors="raise").astype(float)
    clean["stock"] = pd.to_numeric(clean["stock"], errors="raise").round().astype(int)
    clean["active"] = clean["active"].map(
        lambda value: True
        if _is_missing(value)
        else (
            value
            if isinstance(value, bool)
            else str(value).strip().lower() in {"true", "1", "yes"}
        )
    )
    return clean.reset_index(drop=True)


st.set_page_config(page_title="Product Catalog Admin")
st.title("Product Catalog Admin")

catalog = load_catalog()

if "catalog_success" in st.session_state:
    st.success(st.session_state.pop("catalog_success"))

st.subheader("All Products")
st.caption(
    "Edit cells directly. Use the table controls to add or delete rows, "
    "then save all changes together."
)

edited_catalog = st.data_editor(
    catalog,
    key="catalog_editor",
    num_rows="dynamic",
    hide_index=True,
    width="stretch",
    alt="Editable product catalog table",
    column_config={
        "sku": st.column_config.TextColumn("SKU"),
        "name": st.column_config.TextColumn("Name"),
        "category": st.column_config.SelectboxColumn(
            "Category",
            options=CATEGORIES,
            default=CATEGORIES[0],
        ),
        "price": st.column_config.NumberColumn(
            "Price",
            help="Price must be greater than zero.",
            step=0.01,
        ),
        "stock": st.column_config.NumberColumn(
            "Stock",
            help="Stock must be a whole number of 0 or more.",
            min_value=0,
            step=1,
            format="%d",
        ),
        "active": st.column_config.CheckboxColumn("Active", default=True),
    },
)

if st.button("Save changes", key="save_catalog", type="primary"):
    errors = validate_catalog(edited_catalog)
    if errors:
        st.error(
            "\n".join(f"- {error}" for error in errors),
            title="Changes were not saved. Please fix the following:",
        )
    else:
        normalized = normalize_catalog(edited_catalog)
        save_catalog(normalized)
        st.session_state["catalog_success"] = (
            f"Saved {len(normalized)} product(s)."
        )
        # Drop the editor's pending edits so it reloads the freshly saved data.
        if "catalog_editor" in st.session_state:
            del st.session_state["catalog_editor"]
        st.rerun()
