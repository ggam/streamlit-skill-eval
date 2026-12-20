"""Sales exploration app.

Run with:
    streamlit run streamlit_app.py
"""

import pandas as pd
import streamlit as st
import altair as alt

st.set_page_config(page_title="Sales Explorer", page_icon="📈", layout="wide")

DATA_PATH = "sales.csv"


@st.cache_data
def load_data(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["date"])
    df = df.sort_values("date")
    return df


df_raw = load_data(DATA_PATH)

# ---------------------------------------------------------------- sidebar --
st.sidebar.title("Filters")

min_date, max_date = df_raw["date"].min().date(), df_raw["date"].max().date()
date_range = st.sidebar.date_input(
    "Date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)
if isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
else:  # user picked only one date
    start = end = pd.Timestamp(date_range)

regions = st.sidebar.multiselect(
    "Regions", sorted(df_raw["region"].unique()), default=sorted(df_raw["region"].unique())
)
categories = st.sidebar.multiselect(
    "Categories", sorted(df_raw["category"].unique()), default=sorted(df_raw["category"].unique())
)

df = df_raw[
    (df_raw["date"] >= start)
    & (df_raw["date"] <= end)
    & df_raw["region"].isin(regions)
    & df_raw["category"].isin(categories)
]

# ------------------------------------------------------------------- head --
st.title("📈 Sales Explorer")
st.caption(f"Data: {DATA_PATH} · {len(df):,} of {len(df_raw):,} rows match the current filters")

if df.empty:
    st.warning("No data for the current filters — widen the date range or re-select regions/categories.")
    st.stop()

# ------------------------------------------------------------------- KPIs --
total_revenue = df["revenue"].sum()
total_units = df["units"].sum()
num_days = max((df["date"].max() - df["date"].min()).days + 1, 1)
avg_order = total_revenue / len(df)
daily_avg = total_revenue / num_days

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Revenue", f"${total_revenue:,.0f}")
c2.metric("Units sold", f"{total_units:,.0f}")
c3.metric("Orders", f"{len(df):,.0f}")
c4.metric("Avg order value", f"${avg_order:,.0f}")
c5.metric("Revenue / day", f"${daily_avg:,.0f}")

st.divider()

# -------------------------------------------------- revenue over time -----
st.subheader("Revenue over time")

granularity = st.radio("Aggregate by", ["Day", "Week", "Month"], horizontal=True, key="gran")
freq = {"Day": "D", "Week": "W", "Month": "MS"}[granularity]

revenue_by_time = df.set_index("date").resample(freq)["revenue"].sum().reset_index()
color_field = None
by_category_over_time = st.checkbox("Split by category", value=False)
if by_category_over_time:
    color_field = "category"

time_chart = (
    alt.Chart(revenue_by_time)
    .mark_line(point=granularity == "Day", strokeWidth=2)
    .encode(
        x=alt.X("date:T", title=None),
        y=alt.Y("revenue:Q", title="Revenue ($)", axis=alt.Axis(format="$~s")),
        color=alt.Color("category:N", scale=alt.Scale(scheme="tableau10"), visible=False)
        if color_field
        else alt.value("#1f77b4"),
        tooltip=["date:T", alt.Tooltip("revenue:Q", format="$,.0f", title="Revenue")],
    )
    .properties(height=320)
)
if color_field:
    time_chart = time_chart.encode(
        color=alt.Color("category:N", scale=alt.Scale(scheme="tableau10"))
    )
else:
    time_chart = (
        alt.Chart(revenue_by_time)
        .mark_line(point=granularity == "Day", strokeWidth=2)
        .encode(
            x="date:T",
            y=alt.Y("revenue:Q", title="Revenue ($)", axis=alt.Axis(format="$~s")),
            tooltip=["date:T", alt.Tooltip("revenue:Q", format="$,.0f", title="Revenue")],
        )
        .properties(height=320)
    )

st.altair_chart(time_chart, width="stretch")

# ----------------------------------------------------- breakdowns ---------
st.subheader("Breakdown by region and category")

left, right = st.columns(2)


def breakdown_chart(data: pd.DataFrame, key: str, title: str) -> alt.Chart:
    agg = data.groupby(key, as_index=False).agg(revenue=("revenue", "sum"), units=("units", "sum"))
    return (
        alt.Chart(agg)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X(f"{key}:N", sort="-y", title=None),
            y=alt.Y("revenue:Q", title=title, axis=alt.Axis(format="$~s")),
            color=alt.Color(f"{key}:N", legend=None, scale=alt.Scale(scheme="tableau10")),
            tooltip=[
                alt.Tooltip(f"{key}:N", title=key.title()),
                alt.Tooltip("revenue:Q", format="$,.0f", title="Revenue"),
                alt.Tooltip("units:Q", format=",.0f", title="Units"),
            ],
        )
        .properties(height=320)
    )


with left:
    st.markdown("**Revenue by region**")
    st.altair_chart(breakdown_chart(df, "region", "Revenue ($)"), width="stretch")

with right:
    st.markdown("**Revenue by category**")
    st.altair_chart(breakdown_chart(df, "category", "Revenue ($)"), width="stretch")

# region x category heat + shares
pivot = (
    df.pivot_table(index="region", columns="category", values="revenue", aggfunc="sum", fill_value=0)
    .round(2)
)

col1, col2 = st.columns(2)
with col1:
    st.markdown("**Revenue: region × category**")
    heat = (
        alt.Chart(pivot.reset_index().melt(id_vars="region", var_name="category", value_name="revenue"))
        .mark_rect()
        .encode(
            x=alt.X("category:N", title=None),
            y=alt.Y("region:N", title=None, sort=sorted(pivot.index)),
            color=alt.Color("revenue:Q", scale=alt.Scale(scheme="blues"), title="Revenue"),
            tooltip=[
                "region:N",
                "category:N",
                alt.Tooltip("revenue:Q", format="$,.0f", title="Revenue"),
            ],
        )
        .properties(height=320)
    )
    st.altair_chart(heat, width="stretch")

with col2:
    st.markdown("**Revenue share**")
    share_df = pd.DataFrame(
        {
            "region": df["region"],
            "revenue": df["revenue"],
        }
    ).groupby("region", as_index=False)["revenue"].sum()
    share = (
        alt.Chart(share_df)
        .mark_arc(innerRadius=60)
        .encode(
            theta="revenue:Q",
            color=alt.Color("region:N", scale=alt.Scale(scheme="tableau10"), legend=None),
            tooltip=[
                "region:N",
                alt.Tooltip("revenue:Q", format="$,.0f", title="Revenue"),
                alt.Tooltip("revenue:Q", format=".1%", title="Share"),
            ],
        )
        .properties(height=320)
    )
    st.altair_chart(share, width="stretch")

# --------------------------------------------------------- raw data -------
st.divider()
st.subheader("Raw data")
st.dataframe(df.sort_values("date", ascending=False), width="stretch", hide_index=True)