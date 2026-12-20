import pandas as pd

import streamlit as st

CATALOG = "products.csv"
CATEGORIES = ["Hardware", "Software", "Services", "Training"]
EDITOR_KEY = "catalog_editor"


def load_catalog() -> pd.DataFrame:
    # Read fresh on every run. The file is tiny, and caching it caused
    # stale values after saving.
    return pd.read_csv(CATALOG)


def save_catalog(df: pd.DataFrame) -> None:
    df.to_csv(CATALOG, index=False)


def validate(df: pd.DataFrame) -> list[str]:
    """Return human-readable errors; an empty list means the data is valid."""
    errors: list[str] = []

    skus = df["sku"].astype("string").str.strip().fillna("")
    for pos, sku in enumerate(skus, start=1):
        if not sku:
            errors.append(f"Row {pos}: SKU must not be empty.")

    duplicate_skus = sorted(skus[skus.duplicated(keep=False)].unique())
    if duplicate_skus:
        errors.append(
            "Each SKU must be unique, but these are used more than once: "
            + ", ".join(duplicate_skus)
            + "."
        )

    prices = pd.to_numeric(df["price"], errors="coerce")
    for pos, price in enumerate(prices, start=1):
        if pd.isna(price) or price <= 0:
            errors.append(f"Row {pos}: price must be greater than zero.")

    return errors


st.set_page_config(page_title="Product Catalog Admin")
st.title("Product Catalog Admin")

if message := st.session_state.pop("flash", None):
    st.success(message)

st.caption(
    "Edit cells, add rows with the + button, and remove rows with the row "
    "menu. Nothing is saved until you press “Save changes”."
)

edited = st.data_editor(
    load_catalog(),
    key=EDITOR_KEY,
    num_rows="dynamic",
    hide_index=True,
    alt="Editable product catalog table",
    column_config={
        "sku": st.column_config.TextColumn("SKU", required=True),
        "name": st.column_config.TextColumn("Name"),
        "category": st.column_config.SelectboxColumn(
            "Category", options=CATEGORIES
        ),
        "price": st.column_config.NumberColumn(
            "Price", format="$%.2f", min_value=0, step=0.01
        ),
        "stock": st.column_config.NumberColumn(
            "Stock", format="%d", min_value=0, step=1
        ),
        "active": st.column_config.CheckboxColumn("Active"),
    },
)

if st.button("Save changes"):
    edited = edited.reset_index(drop=True)
    errors = validate(edited)

    if errors:
        st.error("Nothing was saved. Please fix these problems:")
        for error in errors:
            st.markdown(f"- {error}")
    else:
        # Normalize types before writing so the CSV keeps clean values
        # (e.g. integer stock, float prices).
        edited["price"] = pd.to_numeric(edited["price"]).astype(float)
        edited["stock"] = (
            pd.to_numeric(edited["stock"], errors="coerce").fillna(0).astype(int)
        )
        save_catalog(edited)

        # Drop the editor's pending edits so the table re-renders from the
        # freshly saved file and can never show stale values.
        st.session_state.pop(EDITOR_KEY, None)
        st.session_state["flash"] = f"Saved {len(edited)} products."
        st.rerun()