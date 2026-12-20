import streamlit as st

from lib.data import RATES, REGIONS, SYMBOLS, load_orders, money

st.set_page_config(layout="wide")

st.title("Sales", icon=":material/analytics:")

currency = st.session_state.currency

# Keep the selected region in the URL so the view can be bookmarked.
region = (
    st.segmented_control(
        "Region",
        ["All"] + REGIONS,
        default="All",
        key="region",
        bind="query-params",
        required=True,
    )
    or "All"
)

orders = load_orders()
if region != "All":
    orders = orders[orders["region"] == region]

region_label = "all regions" if region == "All" else region

col1, col2 = st.columns(2)
col1.metric(
    "Revenue", money(orders["revenue"].sum(), currency), border=True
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
        "series": [
            {
                "type": "line",
                "name": "Revenue",
                "encode": {"x": "date", "y": "revenue"},
                "showSymbol": False,
            }
        ],
    },
    alt=f"Monthly revenue for {region_label} in {currency}",
)

st.subheader("Latest orders")
latest = (
    orders.sort_values("date", ascending=False)
    .head(200)
    .reset_index(drop=True)
)
latest["revenue"] = latest["revenue"] * RATES[currency]
st.dataframe(
    latest,
    column_config={
        "date": st.column_config.DateColumn("Date", format="YYYY-MM-DD"),
        "revenue": st.column_config.NumberColumn(
            "Revenue", format=f"{SYMBOLS[currency]}%,.2f"
        ),
    },
    hide_index=True,
    alt=f"Latest orders for {region_label}, sorted by date descending",
)
