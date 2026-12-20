import streamlit as st

from lib.data import RATES, REGIONS, load_orders, money

st.title("Sales", icon=":material/analytics:")

options = ["All", *REGIONS]
region = st.segmented_control(
    "Region",
    options,
    default="All",
    required=True,
    key="region",
    bind="query-params",
)
region_label = "all regions" if region in (None, "All") else region
currency = st.session_state.currency

orders = load_orders()
if region not in (None, "All"):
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
        "tooltip": {"trigger": "axis"},
        "dataset": {"source": monthly},
        "xAxis": {"type": "time"},
        "yAxis": {"type": "value"},
        "series": [
            {
                "type": "line",
                "showSymbol": False,
                "encode": {"x": "date", "y": "revenue"},
            }
        ],
    },
    alt=f"Monthly revenue in {currency} for {region_label}",
)

st.subheader("Latest orders")
st.dataframe(
    orders.sort_values("date", ascending=False).head(200),
    hide_index=True,
    alt=f"Latest 200 orders for {region_label}",
)
