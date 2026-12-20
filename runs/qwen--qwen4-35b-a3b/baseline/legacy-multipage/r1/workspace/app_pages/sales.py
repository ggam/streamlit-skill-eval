import streamlit as st

from lib.data import RATES, REGIONS, SYMBOLS, load_orders, money

currency = st.session_state.currency

# The selected region lives in the URL (?region=South) so filtered views can
# be bookmarked and shared; an unknown value falls back to "All".
region = st.segmented_control(
    "Region",
    ["All", *REGIONS],
    default="All",
    key="region",
    bind="query-params",
)
if region is None:
    region = "All"

orders = load_orders()
if region != "All":
    orders = orders[orders["region"] == region]

col1, col2 = st.columns(2)
col1.metric("Revenue", money(orders["revenue"].sum(), currency), border=True)
col2.metric("Units sold", f"{orders['units'].sum():,}", border=True)

monthly = (
    orders.set_index("date")
    .resample("MS")["revenue"]
    .sum()
    .mul(RATES[currency])
    .reset_index()
)
monthly["month"] = monthly["date"].dt.strftime("%b %Y")
peak = monthly.loc[monthly["revenue"].idxmax()]
scope = "all regions" if region == "All" else region

st.subheader("Monthly revenue")
st.echarts_chart(
    {
        "tooltip": {"trigger": "axis", "valueFormatter": f"{SYMBOLS[currency]}%,d"},
        "dataset": {"source": monthly[["month", "revenue"]]},
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value"},
        "series": [
            {
                "type": "line",
                "showSymbol": False,
                "encode": {"x": "month", "y": "revenue"},
            }
        ],
    },
    alt=f"Monthly revenue for {scope}, peaking in {peak['month']}",
)

st.subheader("Latest orders")
st.dataframe(
    orders.sort_values("date", ascending=False).head(200),
    alt="The most recent orders, newest first",
    column_config={
        "revenue": st.column_config.NumberColumn(format="%.2f"),
        "units": st.column_config.NumberColumn(format="%d"),
    },
)
