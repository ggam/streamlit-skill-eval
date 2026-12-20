import pandas as pd
import streamlit as st

st.set_page_config(page_title="Sales Explorer", page_icon="📈", layout="wide")


@st.cache_data(ttl=3600, max_entries=1)
def load_data() -> pd.DataFrame:
    df = pd.read_csv("sales.csv", parse_dates=["date"])
    return df


df = load_data()

st.title("📈 Sales Explorer")

# ---- Sidebar filters ----------------------------------------------------
st.sidebar.header("Filters")

min_date, max_date = df["date"].min().date(), df["date"].max().date()
date_range = st.sidebar.date_input(
    "Date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

regions = st.sidebar.multiselect(
    "Regions", options=sorted(df["region"].unique()), default=sorted(df["region"].unique())
)
categories = st.sidebar.multiselect(
    "Categories",
    options=sorted(df["category"].unique()),
    default=sorted(df["category"].unique()),
)

# Normalize date range (date_input can return just the start date mid-selection)
if isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = date_range
else:
    start, end = min_date, max_date

mask = (
    df["date"].dt.date.between(start, end)
    & df["region"].isin(regions)
    & df["category"].isin(categories)
)
filtered = df.loc[mask]

if filtered.empty:
    st.warning("No data for the selected filters.")
    st.stop()

# ---- Headline KPIs ------------------------------------------------------
total_revenue = filtered["revenue"].sum()
total_units = int(filtered["units"].sum())
order_rows = len(filtered)
avg_order_value = total_revenue / order_rows if order_rows else 0.0

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total revenue", f"${total_revenue:,.0f}")
k2.metric("Units sold", f"{total_units:,}")
k3.metric("Avg. revenue / row", f"${avg_order_value:,.0f}")
k4.metric("Days with sales", f"{filtered['date'].dt.date.nunique():,}")

st.divider()

# ---- Revenue over time ---------------------------------------------------
st.subheader("Revenue over time")

granularity = (
    st.segmented_control("Group by", ["Month", "Week", "Day"], default="Month")
    or "Month"
)
freq = {"Month": "MS", "Week": "W-MON", "Day": "D"}[granularity]

trend = filtered.set_index("date").resample(freq)["revenue"].sum()

st.echarts_chart(
    {
        "tooltip": {"trigger": "axis"},
        "dataset": {
            "source": pd.DataFrame(
                {
                    "period": trend.index.strftime("%Y-%m"),
                    "revenue": trend.round(2),
                }
            )
        },
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value", "name": "Revenue ($)"},
        "series": [{"type": "line", "smooth": True}],
    },
    height=300,
    alt=f"Revenue {granularity.lower()}ly totals for the selected period.",
)

# ---- Breakdowns ----------------------------------------------------------
st.subheader("Breakdowns")

col_region, col_category = st.columns(2)

def breakdown_chart(by: pd.DataFrame, alt: str) -> None:
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": by[[by.columns[0], "revenue"]].copy()},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value", "name": "Revenue ($)"},
            "series": [{"type": "bar"}],
        },
        height=300,
        alt=alt,
    )


with col_region:
    st.markdown("**By region**")
    by_region = (
        filtered.groupby("region", as_index=False)
        .agg(revenue=("revenue", "sum"), units=("units", "sum"))
        .sort_values("revenue", ascending=False)
    )
    breakdown_chart(
        by_region,
        f"Revenue by region; top: {by_region.iloc[0, 0]}.",
    )
    st.dataframe(
        by_region.assign(revenue=by_region["revenue"].map("${:,.0f}".format)),
        hide_index=True,
        alt="Revenue and units by region, sorted by revenue.",
    )

with col_category:
    st.markdown("**By product category**")
    by_category = (
        filtered.groupby("category", as_index=False)
        .agg(revenue=("revenue", "sum"), units=("units", "sum"))
        .sort_values("revenue", ascending=False)
    )
    breakdown_chart(
        by_category,
        f"Revenue by category; top: {by_category.iloc[0, 0]}.",
    )
    st.dataframe(
        by_category.assign(revenue=by_category["revenue"].map("${:,.0f}".format)),
        hide_index=True,
        alt="Revenue and units by product category, sorted by revenue.",
    )

with st.expander("Show filtered raw data"):
    st.dataframe(
        filtered, hide_index=True, alt="Raw sales rows for the selected filters."
    )