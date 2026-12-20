"""Streamlit app for exploring sales.csv.

Run with:  streamlit run streamlit_app.py
"""

from __future__ import annotations

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA_PATH = Path(__file__).parent / "sales.csv"

st.set_page_config(
    page_title="Sales Explorer",
    page_icon="📊",
    layout="wide",
)


@st.cache_data(show_spinner="Loading sales data…")
def load_data() -> pd.DataFrame:
    df = pd.read_csv(DATA_PATH, parse_dates=["date"])
    return df


def fmt_money(value: float) -> str:
    return f"${value:,.0f}"


raw = load_data()

st.title("📊 Sales Explorer")
st.caption(
    f"{len(raw):,} transactions · "
    f"{raw['date'].min():%d %b %Y} – {raw['date'].max():%d %b %Y}"
)

# ---------------------------------------------------------------- filters ---
with st.sidebar:
    st.header("Filters")

    min_date, max_date = raw["date"].min().date(), raw["date"].max().date()
    date_range = st.date_input(
        "Date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )
    if isinstance(date_range, tuple) and len(date_range) == 2:
        start, end = date_range
    else:  # single date while the range picker is being adjusted
        start = end = date_range

    regions = st.multiselect(
        "Regions", options=sorted(raw["region"].unique()), default=sorted(raw["region"].unique())
    )
    categories = st.multiselect(
        "Categories",
        options=sorted(raw["category"].unique()),
        default=sorted(raw["category"].unique()),
    )
    grain = st.radio("Revenue over time — aggregate by", ["Daily", "Weekly", "Monthly"], index=2)

df = raw[
    raw["date"].dt.date.between(start, end)
    & raw["region"].isin(regions)
    & raw["category"].isin(categories)
]

if df.empty:
    st.warning("No transactions match the current filters.")
    st.stop()

# ------------------------------------------------------------- headline KPIs -
total_revenue = df["revenue"].sum()
total_units = int(df["units"].sum())
transactions = len(df)
avg_order_value = total_revenue / transactions
best_day = df.groupby("date")["revenue"].sum().idxmax()
best_day_revenue = df.groupby("date")["revenue"].sum().max()

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Revenue", fmt_money(total_revenue))
k2.metric("Transactions", f"{transactions:,}")
k3.metric("Units sold", f"{total_units:,}")
k4.metric("Avg. order value", fmt_money(avg_order_value))
k5.metric(
    "Best day",
    fmt_money(best_day_revenue),
    help=f"Highest revenue on {best_day:%d %b %Y}",
)

st.divider()

# ---------------------------------------------------- revenue over time ------
st.subheader("Revenue over time")

grain_map = {"Daily": "D", "Weekly": "W-MON", "Monthly": "ME"}
timeseries = (
    df.set_index("date")
    .resample(grain_map[grain])
    .agg(revenue=("revenue", "sum"), units=("units", "sum"))
    .reset_index()
)

line = (
    alt.Chart(timeseries)
    .mark_line(point=True, interpolate="monotone")
    .encode(
        x=alt.X("date:T", title=None),
        y=alt.Y("revenue:Q", title="Revenue", axis=alt.Axis(format="$~s")),
        tooltip=["date:T", alt.Tooltip("revenue:Q", format="$,.0f"), "units:Q"],
    )
    .properties(height=340)
    .interactive()
)

area = (
    alt.Chart(
        df.assign(date=df["date"].dt.tz_localize(None))
        .groupby(["date", "region"], as_index=False)["revenue"]
        .sum()
    )
    .mark_area(opacity=0.35)
    .encode(
        x=alt.X("date:T", title=None),
        y=alt.Y("revenue:Q", title="Revenue by region"),
        color=alt.Color("region:N", title="Region"),
        tooltip=["date:T", "region:N", alt.Tooltip("revenue:Q", format="$,.0f")],
    )
    .properties(height=340)
)

col_a, col_b = st.columns(2)
with col_a:
    st.altair_chart(line, width="stretch")
with col_b:
    st.altair_chart(area, width="stretch")
    st.caption("Stacked revenue by region — shows which regions drive the trend.")

st.divider()

# --------------------------------------------------- region / category ------
st.subheader("Breakdown by region and category")

region_agg = (
    df.groupby("region", as_index=False)
    .agg(revenue=("revenue", "sum"), units=("units", "sum"), orders=("revenue", "size"))
    .sort_values("revenue", ascending=False)
)
category_agg = (
    df.groupby("category", as_index=False)
    .agg(revenue=("revenue", "sum"), units=("units", "sum"), orders=("revenue", "size"))
    .sort_values("revenue", ascending=False)
)

region_bar = (
    alt.Chart(region_agg)
    .mark_bar(cornerRadiusEnd=4)
    .encode(
        x=alt.X("revenue:Q", title="Revenue", axis=alt.Axis(format="$~s")),
        y=alt.Y("region:N", sort="x", title=None),
        color=alt.Color("region:N", legend=None),
        tooltip=["region:N", alt.Tooltip("revenue:Q", format="$,.0f"), "units:Q", "orders:Q"],
    )
    .properties(height=320)
)

category_bar = (
    alt.Chart(category_agg)
    .mark_bar(cornerRadiusEnd=4)
    .encode(
        x=alt.X("revenue:Q", title="Revenue", axis=alt.Axis(format="$~s")),
        y=alt.Y("category:N", sort="x", title=None),
        color=alt.Color("category:N", legend=None),
        tooltip=["category:N", alt.Tooltip("revenue:Q", format="$,.0f"), "units:Q", "orders:Q"],
    )
    .properties(height=320)
)

col_c, col_d = st.columns(2)
with col_c:
    st.markdown("**By region**")
    st.altair_chart(region_bar, width="stretch")
with col_d:
    st.markdown("**By category**")
    st.altair_chart(category_bar, width="stretch")

# region x category heatmap-ish grouped bars
st.markdown("**Region × category**")
heatmap = (
    alt.Chart(
        df.groupby(["region", "category"], as_index=False)["revenue"].sum()
    )
    .mark_rect()
    .encode(
        x=alt.X("category:N", title=None),
        y=alt.Y("region:N", title=None),
        color=alt.Color("revenue:Q", title="Revenue"),
        tooltip=["region:N", "category:N", alt.Tooltip("revenue:Q", format="$,.0f")],
    )
    .properties(height=260)
)
st.altair_chart(heatmap, width="stretch")

with st.expander("Summary tables"):
    t1, t2 = st.columns(2)
    t1.dataframe(
        region_agg.style.format(
            {"revenue": "${:,.0f}", "units": "{:,.0f}", "orders": "{:,.0f}"}
        ),
        hide_index=True,
        width="stretch",
    )
    t2.dataframe(
        category_agg.style.format(
            {"revenue": "${:,.0f}", "units": "{:,.0f}", "orders": "{:,.0f}"}
        ),
        hide_index=True,
        width="stretch",
    )

st.divider()

# ------------------------------------------------------------- raw rows -----
st.subheader("Transactions")
st.dataframe(
    df.sort_values("date", ascending=False),
    width="stretch",
    hide_index=True,
)

st.download_button(
    "Download filtered data (CSV)",
    df.to_csv(index=False).encode(),
    file_name="sales_filtered.csv",
    mime="text/csv",
)