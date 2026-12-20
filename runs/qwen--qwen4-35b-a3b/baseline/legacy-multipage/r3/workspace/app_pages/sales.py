import streamlit as st

from lib.data import RATES, REGIONS, load_orders, money

currency = st.session_state.currency

# The region choice is bound to the URL (?region=North) so the view can be
# bookmarked and shared; an unknown or missing value falls back to "All".
region = st.segmented_control(
    "Region",
    ["All", *REGIONS],
    default="All",
    required=True,
    key="region",
    bind="query-params",
)

orders = load_orders()
if region is not None and region != "All":
    orders = orders[orders["region"] == region]

col1, col2 = st.columns(2)
col1.metric("Revenue", money(orders["revenue"].sum(), currency), border=True)
col2.metric("Units sold", f"{orders['units'].sum():,}", border=True)

monthly = (
    orders.set_index("date").resample("MS")["revenue"].sum() * RATES[currency]
).rename("revenue").reset_index()

st.subheader("Monthly revenue")
st.echarts_chart(
    {
        "tooltip": {"trigger": "axis"},
        "dataset": {"source": monthly},
        "xAxis": {"type": "time"},
        "yAxis": {},
        "series": [{"type": "line", "showSymbol": False}],
    },
    alt=f"Monthly revenue, {region} region" if region != "All" else "Monthly revenue, all regions",
)

st.subheader("Latest orders")
st.dataframe(
    orders.sort_values("date", ascending=False).head(200),
    alt="The 200 most recent orders, newest first",
)