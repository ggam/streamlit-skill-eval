import streamlit as st

from lib.data import REGIONS, RATES, SYMBOLS, load_orders, money

# The region selection is bound to the URL (?region=North), so a filtered
# view can be bookmarked and shared; unknown values fall back to "All".
region = st.segmented_control(
    "Region",
    ["All", *REGIONS],
    key="region",
    bind="query-params",
    default="All",
)

orders = load_orders()
if region != "All":
    orders = orders[orders["region"] == region]

currency = st.session_state.currency

col1, col2 = st.columns(2)
col1.metric("Revenue", money(orders["revenue"].sum(), currency), border=True)
col2.metric("Units sold", f"{orders['units'].sum():,}", border=True)

st.subheader("Monthly revenue")
monthly = (
    orders.set_index("date").resample("MS")["revenue"].sum() * RATES[currency]
).reset_index()
region_label = "all regions" if region == "All" else region
st.echarts_chart(
    {
        "tooltip": {
            "trigger": "axis",
            "valueFormatter": f"{SYMBOLS[currency]}%,.0f",
        },
        "dataset": {"source": monthly[["date", "revenue"]]},
        "xAxis": {"type": "time"},
        "yAxis": {"type": "value"},
        "series": [{"type": "line", "showSymbol": False}],
    },
    alt=f"Monthly revenue for {region_label}, in {currency}",
)

st.subheader("Latest orders")
st.dataframe(
    orders.sort_values("date", ascending=False).head(200),
    alt="The 200 most recent orders",
)