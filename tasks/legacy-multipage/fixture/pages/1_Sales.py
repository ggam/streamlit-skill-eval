import streamlit as st

from lib.data import RATES, REGIONS, load_orders, money

st.set_page_config(page_title="Sales", page_icon="📈", layout="wide")

if "currency" not in st.session_state:
    st.session_state.currency = "USD"
currency = st.session_state.currency

st.title("📈 Sales")

# Keep the selected region in the URL so the view can be bookmarked.
params = st.experimental_get_query_params()
options = ["All"] + REGIONS
default = params.get("region", ["All"])[0]
region = st.radio(
    "Region",
    options,
    index=options.index(default) if default in options else 0,
    horizontal=True,
)
st.experimental_set_query_params(region=region)

orders = load_orders()
if region != "All":
    orders = orders[orders["region"] == region]

col1, col2 = st.columns(2)
col1.metric("Revenue", money(orders["revenue"].sum(), currency))
col2.metric("Units sold", f"{orders['units'].sum():,}")

monthly = orders.set_index("date").resample("MS")["revenue"].sum() * RATES[currency]
st.subheader("Monthly revenue")
st.line_chart(monthly, use_container_width=True)

st.subheader("Latest orders")
st.dataframe(
    orders.sort_values("date", ascending=False).head(200), use_container_width=True
)
