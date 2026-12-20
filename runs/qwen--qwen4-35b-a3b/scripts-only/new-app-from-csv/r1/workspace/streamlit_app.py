import pandas as pd
import streamlit as st

st.set_page_config(page_title="Sales Explorer", page_icon="📈", layout="wide")

DATA_FILE = "sales.csv"


@st.cache_data(ttl=300, max_entries=4)
def load_data() -> pd.DataFrame:
    df = pd.read_csv(DATA_FILE, parse_dates=["date"])
    return df.sort_values("date")


df = load_data()

# ---- Sidebar filters -------------------------------------------------------
st.sidebar.header("Filters")

min_date, max_date = df["date"].min().to_pydatetime(), df["date"].max().to_pydatetime()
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

if len(date_range) == 2:
    start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
else:
    start, end = min_date, max_date

mask = (
    df["date"].between(start, end)
    & df["region"].isin(regions)
    & df["category"].isin(categories)
)
filtered = df.loc[mask]

# ---- Headline KPIs ----------------------------------------------------------
st.title("📈 Sales Explorer")

if filtered.empty:
    st.info("No data for the selected filters.")
    st.stop()

total_revenue = filtered["revenue"].sum()
total_units = int(filtered["units"].sum())
n_orders = len(filtered)
avg_order_value = total_revenue / n_orders if n_orders else 0

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total revenue", f"${total_revenue:,.2f}")
c2.metric("Units sold", f"{total_units:,}")
c3.metric("Orders", f"{n_orders:,}")
c4.metric("Avg order value", f"${avg_order_value:,.2f}")

# ---- Revenue over time -------------------------------------------------------
st.subheader("Revenue over time")
granularity = st.segmented_control(
    "Granularity", ["Daily", "Weekly", "Monthly"], default="Daily"
) or "Daily"
freq = {"Daily": "D", "Weekly": "W", "Monthly": "MS"}[granularity]
trend = (
    filtered.set_index("date")
    .resample(freq)
    .agg({"revenue": "sum", "units": "sum"})
    .reset_index()
)

st.echarts_chart(
    {
        "dataset": {"source": trend.to_dict("records")},
        "tooltip": {"trigger": "axis"},
        "xAxis": {"type": "time"},
        "yAxis": {"type": "value", "name": "Revenue ($)", "axisLabel": {"formatter": "${value}"}},
        "dataZoom": [{"type": "slider"}],
        "series": [
            {
                "type": "line",
                "encode": {"x": "date", "y": "revenue"},
                "showSymbol": False,
                "smooth": True,
                "areaStyle": {"opacity": 0.15},
            }
        ],
    },
    alt="Line chart of revenue over time with a zoom slider",
)

peak = trend.loc[trend["revenue"].idxmax()]
st.caption(
    f"Peak: {granularity.lower()} of {peak['date']:%Y-%m-%d} "
    f"(${peak['revenue']:,.0f})"
)

# ---- Breakdowns --------------------------------------------------------------
st.subheader("Breakdown")
left, right = st.columns(2)

with left:
    st.markdown("**Revenue by region**")
    by_region = (
        filtered.groupby("region")
        .agg(revenue=("revenue", "sum"), units=("units", "sum"))
        .sort_values("revenue", ascending=False)
        .reset_index()
    )
    st.echarts_chart(
        {
            "dataset": {"source": by_region.to_dict("records")},
            "tooltip": {"trigger": "axis"},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value", "name": "Revenue ($)", "axisLabel": {"formatter": "${value}"}},
            "series": [{"type": "bar", "encode": {"x": "region", "y": "revenue"}}],
        },
        alt="Bar chart of revenue by region",
    )
    st.dataframe(by_region, hide_index=True, width="stretch",
                   alt="Table of revenue and units sold by region")

with right:
    st.markdown("**Revenue by product category**")
    by_category = (
        filtered.groupby("category")
        .agg(revenue=("revenue", "sum"), units=("units", "sum"))
        .sort_values("revenue", ascending=False)
        .reset_index()
    )
    st.echarts_chart(
        {
            "dataset": {"source": by_category.to_dict("records")},
            "tooltip": {"trigger": "axis"},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value", "name": "Revenue ($)", "axisLabel": {"formatter": "${value}"}},
            "series": [{"type": "bar", "encode": {"x": "category", "y": "revenue"}}],
        },
        alt="Bar chart of revenue by product category",
    )
    st.dataframe(by_category, hide_index=True, width="stretch",
                   alt="Table of revenue and units sold by product category")

# ---- Raw data ----------------------------------------------------------------
with st.expander("Show filtered data"):
    st.dataframe(filtered, width="stretch", alt="Filtered raw sales data")