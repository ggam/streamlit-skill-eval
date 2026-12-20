import streamlit as st

from lib.data import RATES, REGIONS, load_orders, money

# The region filter is bound to the URL (?region=North), so a filtered view
# can be bookmarked and shared, and browser back/forward restores it.
region = st.segmented_control(
    "Region",
    ["All", *REGIONS],
    default="All",
    required=True,
    key="region",
    bind="query-params",
)

orders = load_orders()
if region in REGIONS:
    orders = orders[orders["region"] == region]

currency = st.session_state.currency

col1, col2 = st.columns(2)
col1.metric("Revenue", money(orders["revenue"].sum(), currency), border=True)
col2.metric("Units sold", f"{orders['units'].sum():,}", border=True)

monthly = (
    orders.set_index("date").resample("MS")["revenue"].sum() * RATES[currency]
).reset_index()
monthly["month"] = monthly["date"].dt.strftime("%b %Y")

st.subheader("Monthly revenue")
if len(monthly):
    peak = monthly.loc[monthly["revenue"].idxmax(), "month"]
    trend = f", peaking in {peak}"
else:
    trend = ""
st.echarts_chart(
    {
        "tooltip": {"trigger": "axis", "valueFormatter": "compact"},
        "dataset": {"source": monthly[["month", "revenue"]]},
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value"},
        "series": [
            {
                "type": "line",
                "name": f"Revenue ({currency})",
                "showSymbol": False,
                "encode": {
                    "x": "month",
                    "y": "revenue",
                    "tooltip": ["month", "revenue"],
                },
            }
        ],
    },
    alt=f"Monthly revenue in {currency}{trend}.",
)

st.subheader("Latest orders")
st.dataframe(
    orders.sort_values("date", ascending=False).head(200),
    alt="Most recent orders, newest first",
)