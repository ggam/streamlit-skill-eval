import datetime

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Sales Explorer", page_icon="📈", layout="wide")

CSV_PATH = "sales.csv"


@st.cache_data(ttl=3600)
def load_data() -> pd.DataFrame:
    df = pd.read_csv(CSV_PATH, parse_dates=["date"])
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()
    return df


df = load_data()

# ---------------- Sidebar filters ----------------
st.sidebar.header("Filters")

min_date, max_date = df["date"].min().date(), df["date"].max().date()
date_range = st.sidebar.date_input(
    "Date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

regions = st.sidebar.multiselect(
    "Regions", sorted(df["region"].unique().tolist()), default=sorted(df["region"].unique().tolist())
)
categories = st.sidebar.multiselect(
    "Product categories",
    sorted(df["category"].unique().tolist()),
    default=sorted(df["category"].unique().tolist()),
)

if isinstance(date_range, datetime.date):
    start_date = end_date = date_range
else:
    if len(date_range) != 2:
        st.warning("Please select both a start and an end date.")
        st.stop()
    start_date, end_date = date_range
start, end = pd.Timestamp(start_date), pd.Timestamp(end_date)

filtered = df[
    (df["date"] >= start)
    & (df["date"] <= end)
    & df["region"].isin(regions)
    & df["category"].isin(categories)
]

# ---------------- Page ----------------
st.title("📈 Sales Explorer")
st.caption(f"Data: {CSV_PATH} · {len(filtered):,} of {len(df):,} rows shown")

if filtered.empty:
    st.warning("No data matches the current filters.")
    st.stop()

# ---------------- KPIs ----------------
total_revenue = filtered["revenue"].sum()
total_units = filtered["units"].sum()
avg_order_value = filtered["revenue"].mean()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total revenue", f"${total_revenue:,.0f}")
c2.metric("Units sold", f"{total_units:,}")
c3.metric("Avg order value", f"${avg_order_value:,.2f}")
c4.metric("Transactions", f"{len(filtered):,}")

# ---------------- Revenue over time ----------------
st.subheader("Revenue over time")
monthly = filtered.groupby("month", as_index=False)["revenue"].sum()
monthly["month"] = monthly["month"].dt.strftime("%Y-%m")

peak = monthly.loc[monthly["revenue"].idxmax()]
st.echarts_chart(
    {
        "dataset": {"source": monthly.to_dict("split")},
        "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value"},
        "series": [{"type": "line", "smooth": True, "showSymbol": False}],
    },
    alt=f"Monthly revenue trends from {monthly['month'].iloc[0]} to {monthly['month'].iloc[-1]}; peak was {peak['month']} at ${peak['revenue']:,.0f}.",
)

# ---------------- Breakdowns ----------------
left, right = st.columns(2)

with left:
    st.subheader("Revenue by region")
    by_region = (
        filtered.groupby("region", as_index=False)
        .agg(revenue=("revenue", "sum"), units=("units", "sum"))
        .sort_values("revenue", ascending=False)
    )
    st.echarts_chart(
        {
            "dataset": {"source": by_region.to_dict("split")},
            "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value"},
            "series": [{"type": "bar"}],
        },
        alt=f"Revenue by region; {by_region.iloc[0]['region']} leads with ${by_region.iloc[0]['revenue']:,.0f}.",
    )
    st.dataframe(by_region, hide_index=True, width="stretch", alt="Revenue and units by region, sorted by revenue.")

with right:
    st.subheader("Revenue by category")
    by_category = (
        filtered.groupby("category", as_index=False)
        .agg(revenue=("revenue", "sum"), units=("units", "sum"))
        .sort_values("revenue", ascending=False)
    )
    st.echarts_chart(
        {
            "dataset": {"source": by_category.to_dict("split")},
            "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value"},
            "series": [{"type": "bar"}],
        },
        alt=f"Revenue by category; {by_category.iloc[0]['category']} leads with ${by_category.iloc[0]['revenue']:,.0f}.",
    )
    st.dataframe(by_category, hide_index=True, width="stretch", alt="Revenue and units by category, sorted by revenue.")