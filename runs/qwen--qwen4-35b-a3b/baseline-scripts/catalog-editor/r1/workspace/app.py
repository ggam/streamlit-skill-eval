import pandas as pd
import streamlit as st

CATALOG = "products.csv"
CATEGORIES = ["Hardware", "Software", "Services", "Training"]

st.set_page_config(page_title="Product catalog admin")
st.title("Product catalog admin")

if st.session_state.pop("just_saved", False):
    st.success("Catalog saved. The table below shows the data just written to products.csv.")


def load_catalog():
    # Read fresh on every run (no st.cache_data): the cache would keep
    # serving pre-save values after products.csv changes on disk.
    try:
        df = pd.read_csv(CATALOG)
    except pd.errors.EmptyDataError:
        df = pd.DataFrame(columns=["sku", "name", "category", "price", "stock", "active"])
    if df.empty:
        df = df.astype(
            {
                "sku": "string",
                "name": "string",
                "category": "string",
                "price": "float",
                "stock": "Int64",
                "active": "boolean",
            }
        )
    return df


def save_catalog(df):
    df = df.copy()
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["stock"] = pd.to_numeric(df["stock"], errors="coerce").astype("Int64")
    df["active"] = df["active"].astype("boolean")
    # Keep the file's existing line-ending style so unchanged rows stay byte-identical.
    with open(CATALOG, "rb") as f:
        line_ending = "\r\n" if b"\r\n" in f.read(4096) else "\n"
    df.to_csv(CATALOG, index=False, lineterminator=line_ending)


def validate_catalog(df):
    """Return a list of human-readable problems; empty list means valid."""
    errors = []
    seen = {}  # sku -> first row number
    for pos, row in enumerate(df.itertuples(index=False), start=1):
        sku = str(row.sku).strip() if pd.notna(row.sku) else ""
        label = f"Row {pos}" + (f" ({sku})" if sku else "")

        if not sku:
            errors.append(f"Row {pos}: SKU is required.")
        elif sku in seen:
            errors.append(
                f"Row {pos}: SKU '{sku}' is a duplicate (first used in row {seen[sku]})."
            )
        else:
            seen[sku] = pos

        price = pd.to_numeric(row.price, errors="coerce")
        if pd.isna(price):
            errors.append(f"{label}: price must be a number greater than 0.")
        elif price <= 0:
            errors.append(f"{label}: price must be greater than 0 (got {price}).")

        if row.category not in CATEGORIES:
            errors.append(
                f"{label}: category must be one of {', '.join(CATEGORIES)} (got '{row.category}')."
            )
    return errors


st.caption(
    "Edit any cell in the table, add rows with the **+** button, and delete rows "
    "with the trash icon. Nothing is written until you press **Save all changes**. "
    "Rules: every SKU must be unique and every price must be greater than 0."
)

st.session_state.setdefault("editor_version", 0)
catalog = load_catalog()

edited = st.data_editor(
    catalog,
    key=f"catalog_editor_v{st.session_state.editor_version}",
    num_rows="dynamic",
    hide_index=True,
    alt="Editable product catalog with SKU, name, category, price, stock, and active status",
    column_config={
        "sku": st.column_config.TextColumn("SKU", required=True),
        "name": st.column_config.TextColumn("Name"),
        "category": st.column_config.SelectboxColumn(
            "Category", options=CATEGORIES, required=True
        ),
        "price": st.column_config.NumberColumn("Price", format="$%.2f"),
        "stock": st.column_config.NumberColumn("Stock", step=1, format="%d"),
        "active": st.column_config.CheckboxColumn("Active"),
    },
)

if st.button("Save all changes", icon=":material/save:", type="primary"):
    errors = validate_catalog(edited)
    if errors:
        st.error("Nothing was saved. Fix these problems and save again:")
        st.markdown("\n".join(f"- {e}" for e in errors))
    else:
        save_catalog(edited)
        # New editor key + rerun: the table reloads from the saved file, so
        # pending edits are replaced by the values that were actually written.
        st.session_state.editor_version += 1
        st.session_state.just_saved = True
        st.rerun()