import streamlit as st

from lib.data import RATES, REGIONS, load_orders, money

# The region filter is bound to the URL under the "region" parameter, so a
# filtered view like ?region=South can be bookmarked and shared. An unknown
# value in the URL falls back to the default instead of raising.
region = st.segmented_control(
    "Region",
    ["All", *REGIONS],
    default="All",
    key="region",
    bind="query-params",
)

orders = load_orders()
if region != "All":
    orders = orders[orders["region"] == region]

currency = st.session_state.currency

col1, col2 = st.columns(2)
col1.metric("Revenue", money(orders["revenue"].sum(), currency), border=True)
col2.metric("Units sold", f"{orders['units'].sum():,}", border=True)

st.subheader("Monthly revenue")
monthly = orders.set_index("date").resample("MS")["revenue"].sum() * RATES[currency]
st.echarts_chart(
    {
        "dataset": {"source": monthly.reset_index().rename(columns={"revenue": "Revenue"})},
        "tooltip": {"trigger": "axis"},
        "xAxis": {"type": "time"},
        "yAxis": {},
        "series": [
            {
                "type": "line",
                "showSymbol": False,
                "encode": {"x": "date", "y": "Revenue"},
            }
        ],
    },
    alt="Monthly revenue for the selected region",
)

st.subheader("Latest orders")
st.dataframe(
    orders.sort_values("date", ascending=False).head(200),
    column_config={
        "date": st.column_config.DatetimeColumn("Date", format="MMM DD, YYYY")
    },
    hide_index=True,
    alt="The 200 most recent orders",
)