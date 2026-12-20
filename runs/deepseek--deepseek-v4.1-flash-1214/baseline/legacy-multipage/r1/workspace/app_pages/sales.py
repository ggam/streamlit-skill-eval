import streamlit as st

from lib.data import RATES, REGIONS, load_orders, money

currency = st.session_state.currency

st.title("Sales", icon=":material/analytics:")

options = ["All"] + REGIONS
region = st.segmented_control(
    "Region",
    options,
    default="All",
    required=True,
    key="region",
    bind="query-params",
)

orders = load_orders()
if region != "All":
    orders = orders[orders["region"] == region]

col1, col2 = st.columns(2)
col1.metric("Revenue", money(orders["revenue"].sum(), currency), border=True)
col2.metric("Units sold", f"{orders['units'].sum():,}", border=True)

monthly = (
    (orders.set_index("date").resample("MS")["revenue"].sum() * RATES[currency])
    .rename("revenue")
    .reset_index()
)
region_label = "all regions" if region == "All" else f"the {region} region"
st.subheader("Monthly revenue")
st.echarts_chart(
    {
        "tooltip": {"trigger": "axis"},
        "dataset": {"source": monthly},
        "xAxis": {"type": "time"},
        "yAxis": {"type": "value"},
        "series": [{"type": "line", "name": "Revenue", "showSymbol": False}],
    },
    alt=f"Monthly revenue for {region_label} in {currency}",
)

st.subheader("Latest orders")
st.dataframe(
    orders.sort_values("date", ascending=False).head(200),
    hide_index=True,
    alt="Latest orders, most recent first",
)
