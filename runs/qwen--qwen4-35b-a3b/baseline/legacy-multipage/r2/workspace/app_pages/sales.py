import streamlit as st

from lib.data import RATES, REGIONS, SYMBOLS, load_orders, money

# The selection syncs with the ?region=... query param, so bookmarked and
# shared links reopen the same filtered view. Unknown values fall back to
# the default instead of raising.
region = st.segmented_control(
    "Region",
    ["All", *REGIONS],
    default="All",
    required=True,
    key="region",
    bind="query-params",
)

orders = load_orders()
scope = "all regions"
if region != "All":
    orders = orders[orders["region"] == region]
    scope = f"the {region} region"

currency = st.session_state.currency

c1, c2 = st.columns(2)
c1.metric("Revenue", money(orders["revenue"].sum(), currency), border=True)
c2.metric("Units sold", f"{orders['units'].sum():,}", border=True)

monthly = (
    orders.set_index("date").resample("MS")["revenue"].sum() * RATES[currency]
).to_frame("revenue").reset_index(names="month")

st.subheader("Monthly revenue")
if monthly.empty:
    chart_alt = f"No orders to plot for {scope}."
else:
    peak = monthly.loc[monthly["revenue"].idxmax()]
    chart_alt = (
        f"Monthly revenue in {currency} for {scope}, highest in {peak['month']:%B %Y}."
    )
st.echarts_chart(
    {
        "dataset": {"source": monthly},
        "tooltip": {"trigger": "axis", "valueFormatter": f"{SYMBOLS[currency]}%,.0f"},
        "xAxis": {"type": "time"},
        "yAxis": {"type": "value"},
        "series": [{"type": "line", "showSymbol": False}],
    },
    alt=chart_alt,
)

st.subheader("Latest orders")
latest = orders.sort_values("date", ascending=False).head(200)
st.dataframe(
    latest,
    hide_index=True,
    column_config={
        "date": st.column_config.DatetimeColumn("Date", format="MMM DD, YYYY"),
        "revenue": st.column_config.NumberColumn("Revenue (USD)", format="$%.2f"),
    },
    alt=f"The 200 most recent orders in {scope}, newest first.",
)
