import streamlit as st

from lib.data import RATES, REGIONS, load_orders, money

currency = st.session_state.currency

st.title("Sales", anchor=False)

# Bound to the URL as ?region=..., the same parameter the old page used.
region = (
    st.segmented_control(
        "Region", ["All", *REGIONS], default="All", key="region", bind="query-params"
    )
    or "All"
)

orders = load_orders()
if region != "All":
    orders = orders[orders["region"] == region]

with st.container(horizontal=True):
    st.metric("Revenue", money(orders["revenue"].sum(), currency), border=True)
    st.metric("Units sold", f"{orders['units'].sum():,}", border=True)

monthly = (
    orders.set_index("date").resample("MS")["revenue"].sum() * RATES[currency]
).reset_index()
monthly["month"] = monthly["date"].dt.strftime("%b")

with st.card("Monthly revenue"):
    st.echarts_chart(
        {
            "dataset": {"source": monthly[["month", "revenue"]]},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value"},
            "tooltip": {"trigger": "axis"},
            "series": [{"type": "line", "encode": {"x": "month", "y": "revenue"}}],
        },
        alt=f"Monthly revenue in {currency} for {region.lower()} regions",
    )

with st.card("Latest orders"):
    st.dataframe(
        orders.sort_values("date", ascending=False).head(200),
        hide_index=True,
        alt="The 200 most recent orders",
    )
