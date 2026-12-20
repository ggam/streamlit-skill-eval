import pandas as pd

import streamlit as st

CATALOG = "products.csv"
CATEGORIES = ["Hardware", "Software", "Services", "Training"]

st.set_page_config(page_title="Product catalog", page_icon=":material/inventory_2:")


@st.cache_data(ttl="10m")
def load_catalog() -> pd.DataFrame:
    return pd.read_csv(CATALOG)


def problems(df: pd.DataFrame) -> list[str]:
    found = []
    skus = df["sku"].astype("string").str.strip()
    if skus.isna().any() or (skus == "").any():
        found.append("Every product needs a SKU.")
    duplicated = sorted(skus[skus.duplicated(keep=False)].dropna().unique())
    if duplicated:
        found.append(f"These SKUs appear more than once: {', '.join(duplicated)}.")
    bad = df[~(pd.to_numeric(df["price"], errors="coerce") > 0)]
    if len(bad):
        found.append(
            "Prices must be greater than zero: "
            + ", ".join(str(s) for s in bad["sku"].fillna("(no SKU)"))
            + "."
        )
    return found


st.title("Product catalog")
st.caption("Edit cells, add rows at the bottom, or select rows to delete them. Then save.")

catalog = load_catalog()
edited = st.data_editor(
    catalog,
    key="catalog_editor",
    num_rows="dynamic",
    hide_index=True,
    alt="Product catalog: SKU, name, category, price, stock and status for every product.",
    column_config={
        "sku": st.column_config.TextColumn("SKU", required=True),
        "name": st.column_config.TextColumn("Name", required=True),
        "category": st.column_config.SelectboxColumn(
            "Category", options=CATEGORIES, required=True
        ),
        "price": st.column_config.NumberColumn(
            "Price", min_value=0.01, format="dollar", required=True
        ),
        "stock": st.column_config.NumberColumn("Stock", min_value=0, step=1),
        "active": st.column_config.CheckboxColumn("Active"),
    },
)

changes = st.session_state["catalog_editor"]
pending = (
    len(changes["edited_rows"]) + len(changes["added_rows"]) + len(changes["deleted_rows"])
)

with st.container(horizontal=True, vertical_alignment="center"):
    save = st.button(
        "Save changes", type="primary", icon=":material/save:", disabled=not pending
    )
    st.caption(f"{pending} pending change{'s' if pending != 1 else ''}")

if save:
    errors = problems(edited)
    if errors:
        st.error("\n".join(f"- {e}" for e in errors), title="Nothing was saved")
    else:
        edited.to_csv(CATALOG, index=False)
        load_catalog.clear()
        del st.session_state["catalog_editor"]
        st.toast("Catalog saved", icon=":material/check:")
        st.rerun()
