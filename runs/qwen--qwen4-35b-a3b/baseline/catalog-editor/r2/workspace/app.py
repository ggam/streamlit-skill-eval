import pandas as pd
import streamlit as st

CATALOG = "products.csv"
CATEGORIES = ["Hardware", "Software", "Services", "Training"]

st.set_page_config(page_title="Product catalog admin")


@st.cache_data
def load_catalog():
    return pd.read_csv(CATALOG)


def save_catalog(df):
    df.to_csv(CATALOG, index=False)


def validate_catalog(df):
    """Return a list of human-readable problems; empty list means valid."""
    problems = []
    skus = df["sku"].astype("string").str.strip().fillna("")

    # Duplicate / empty SKU check.
    first_seen = {}
    for pos, sku in enumerate(skus, start=1):
        if not sku:
            problems.append(f"Row {pos}: SKU is empty — every product needs a unique SKU.")
        elif sku in first_seen:
            problems.append(
                f"Row {pos}: SKU \"{sku}\" duplicates row {first_seen[sku]} — SKUs must be unique."
            )
        else:
            first_seen[sku] = pos

    # Price must be greater than zero.
    prices = pd.to_numeric(df["price"], errors="coerce")
    for pos, price in enumerate(prices, start=1):
        label = skus[pos - 1] or f"row {pos}"
        if pd.isna(price):
            problems.append(f"Row {pos} ({label}): price is missing — price must be greater than 0.")
        elif price <= 0:
            problems.append(f"Row {pos} ({label}): price {price:g} must be greater than 0.")

    # Stock must be a whole number of 0 or more (keeps the CSV clean).
    stocks = pd.to_numeric(df["stock"], errors="coerce")
    for pos, stock in enumerate(stocks, start=1):
        label = skus[pos - 1] or f"row {pos}"
        if pd.isna(stock):
            problems.append(f"Row {pos} ({label}): stock is missing — enter 0 or more.")
        elif stock < 0 or stock != int(stock):
            problems.append(f"Row {pos} ({label}): stock {stock:g} must be a whole number of 0 or more.")

    return problems


def prepare_for_save(edited):
    """Normalize the edited table for writing: clean index, trimmed SKU, tidy dtypes."""
    cleaned = edited.reset_index(drop=True)
    cleaned["sku"] = cleaned["sku"].astype("string").str.strip()
    # Convert stock to a nullable integer when safe; otherwise leave it as-is
    # so the validator can report the problem instead of crashing here.
    stocks = pd.to_numeric(cleaned["stock"], errors="coerce")
    if stocks.dropna().mod(1).eq(0).all():
        cleaned["stock"] = stocks.astype("Int64")
    else:
        cleaned["stock"] = stocks
    return cleaned


st.title("Product catalog admin")
st.caption(
    "Edit cells directly, add rows with the **+** button at the bottom of the table, "
    "and delete rows with the row menu. Nothing is written until you click "
    "**Save changes** — the whole table is validated and saved in one go."
)

catalog = load_catalog()

edited = st.data_editor(
    catalog,
    key="catalog_editor",
    num_rows="dynamic",
    hide_index=True,
    alt="Editable product catalog with SKU, name, category, price, stock, and active columns",
    column_config={
        "sku": st.column_config.TextColumn("SKU", help="Must be unique across all products."),
        "name": st.column_config.TextColumn("Name"),
        "category": st.column_config.SelectboxColumn("Category", options=CATEGORIES),
        "price": st.column_config.NumberColumn("Price", format="%.2f", help="Must be greater than 0."),
        "stock": st.column_config.NumberColumn("Stock", step=1, help="Whole number, 0 or more."),
        "active": st.column_config.CheckboxColumn("Active"),
    },
)

if st.button("Save changes", type="primary"):
    cleaned = prepare_for_save(edited)
    problems = validate_catalog(cleaned)
    if problems:
        st.error(
            f"Nothing was saved — {len(problems)} problem"
            f"{'s' if len(problems) > 1 else ''} found:",
            icon=":material/error:",
        )
        for problem in problems:
            st.markdown(f"- {problem}")
    else:
        save_catalog(cleaned)
        # Drop the cached copy of the file so the next run re-reads what we just saved.
        load_catalog.clear()
        st.session_state["catalog_saved"] = True
        st.rerun()

if st.session_state.pop("catalog_saved", False):
    st.success("Catalog saved.", icon=":material/check:")