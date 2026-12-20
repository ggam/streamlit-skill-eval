import streamlit as st

from lib.data import RATES, REGIONS, SYMBOLS, load_orders, money

st.title("Sales", icon=":material/analytics:")
currency = st.session_state.currency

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
col1.metric(
    "Revenue",
    money(orders["revenue"].sum(), currency),
    border=True,
)
col2.metric(
    "Units sold",
    int(orders["units"].sum()),
    format="%,d",
    border=True,
)

monthly = (
    orders.set_index("date")
    .resample("MS")["revenue"]
    .sum()
    .mul(RATES[currency])
    .rename("revenue")
    .reset_index()
)

st.subheader("Monthly revenue")
region_label = "all regions" if region == "All" else f"the {region} region"
st.echarts_chart(
    {
        "dataset": {"source": monthly},
        "tooltip": {"trigger": "axis"},
        "xAxis": {"type": "time"},
        "yAxis": {
            "type": "value",
            "axisLabel": {"formatter": f"{SYMBOLS[currency]}%,.0f"},
        },
        "series": [
            {
                "type": "line",
                "name": "Revenue",
                "showSymbol": False,
                "encode": {"x": "date", "y": "revenue"},
            }
        ],
    },
    alt=f"Monthly revenue for {region_label} in {currency}",
)

st.subheader("Latest orders")
st.dataframe(
    orders.sort_values("date", ascending=False).head(200),
    hide_index=True,
    alt="Latest 200 orders, sorted by date with the most recent first",
)
