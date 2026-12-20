import streamlit as st

from lib.data import RATES, REGIONS, SYMBOLS, load_orders

st.title("Sales", icon=":material/analytics:")

currency = st.session_state.currency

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

orders = load_orders()
if region != "All":
    orders = orders[orders["region"] == region]

col1, col2 = st.columns(2)
col1.metric(
    "Revenue",
    orders["revenue"].sum() * RATES[currency],
    format=f"{SYMBOLS[currency]}%,.0f",
    border=True,
)
col2.metric("Units sold", orders["units"].sum(), format="%,d", border=True)

monthly = (
    orders.set_index("date")
    .resample("MS")["revenue"]
    .sum()
    .mul(RATES[currency])
    .reset_index()
)
scope = "all regions" if region == "All" else f"the {region} region"
st.subheader("Monthly revenue")
st.echarts_chart(
    {
        "tooltip": {
            "trigger": "axis",
            "valueFormatter": f"{SYMBOLS[currency]}%,.0f",
        },
        "dataset": {"source": monthly},
        "xAxis": {"type": "time"},
        "yAxis": {"type": "value"},
        "series": [
            {
                "type": "line",
                "name": "Revenue",
                "showSymbol": False,
            }
        ],
    },
    alt=f"Monthly revenue in {currency} for {scope}",
)

st.subheader("Latest orders")
st.dataframe(
    orders.sort_values("date", ascending=False).head(200),
    hide_index=True,
    alt=f"Latest 200 orders for {scope}, sorted by date",
)
