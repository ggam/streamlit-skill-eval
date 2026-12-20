import streamlit as st

from lib.data import RATES, REGIONS, SYMBOLS, load_orders, money

st.set_page_config(page_title="Sales", page_icon=":material/analytics:")

st.title("Sales", icon=":material/analytics:")

# Keep the selected region in the URL so the view can be bookmarked.
options = ["All"] + REGIONS
region = st.segmented_control(
    "Region",
    options,
    default="All",
    required=True,
    key="region",
    bind="query-params",
)
region = region or "All"
currency = st.session_state.currency

orders = load_orders()
if region != "All":
    orders = orders[orders["region"] == region]

col1, col2 = st.columns(2)
col1.metric(
    "Revenue",
    money(orders["revenue"].sum(), currency),
    border=True,
)
col2.metric("Units sold", f"{orders['units'].sum():,}", border=True)

monthly = (
    orders.set_index("date")
    .resample("MS")["revenue"]
    .sum()
    .mul(RATES[currency])
    .rename("revenue")
    .reset_index()
)
st.subheader("Monthly revenue")
st.echarts_chart(
    {
        "dataset": {"source": monthly},
        "tooltip": {
            "trigger": "axis",
            "valueFormatter": f"{SYMBOLS[currency]}%,.0f",
        },
        "xAxis": {"type": "time"},
        "yAxis": {"type": "value"},
        "series": [{"type": "line", "name": "Revenue", "showSymbol": False}],
    },
    alt=f"Monthly revenue in {currency} for {region if region != 'All' else 'all regions'}",
)

st.subheader("Latest orders")
st.dataframe(
    orders.sort_values("date", ascending=False).head(200),
    hide_index=True,
    alt="Latest orders sorted by most recent date",
)
