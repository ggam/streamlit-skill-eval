from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA_FILE = Path(__file__).parent / "sales.csv"

st.set_page_config(
    page_title="Sales Explorer",
    page_icon=":bar_chart:",
    layout="wide",
)


@st.cache_data
def load_data(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    for col in ("region", "category"):
        df[col] = df[col].astype("string").str.strip().str.title()
    for col in ("units", "revenue"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["date", "region", "category", "units", "revenue"])
    return df.sort_values("date").reset_index(drop=True)


def fmt_money(value: float, compact: bool = False) -> str:
    if compact:
        if abs(value) >= 1_000_000:
            return f"${value / 1_000_000:,.2f}M"
        if abs(value) >= 1_000:
            return f"${value / 1_000:,.1f}K"
    return f"${value:,.0f}"


def fmt_delta(current: float, previous: float | None) -> str | None:
    if previous is None or pd.isna(previous) or previous == 0:
        return None
    return f"{(current - previous) / previous * 100:+.1f}% vs prior period"


if not DATA_FILE.exists():
    st.error(f"Could not find `{DATA_FILE.name}` next to the app.")
    st.stop()

raw = load_data(str(DATA_FILE))
if raw.empty:
    st.error("`sales.csv` contains no usable rows.")
    st.stop()

# ---------------------------------------------------------------------------
# Sidebar filters
# ---------------------------------------------------------------------------
st.sidebar.header("Filters")

min_date = raw["date"].min().date()
max_date = raw["date"].max().date()

date_range = st.sidebar.date_input(
    "Date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

if isinstance(date_range, (tuple, list)):
    if len(date_range) == 2:
        start_date, end_date = date_range
    elif len(date_range) == 1:
        start_date = end_date = date_range[0]
    else:
        start_date, end_date = min_date, max_date
else:
    start_date = end_date = date_range

regions = st.sidebar.multiselect(
    "Region",
    options=sorted(raw["region"].unique()),
    default=sorted(raw["region"].unique()),
)
categories = st.sidebar.multiselect(
    "Product category",
    options=sorted(raw["category"].unique()),
    default=sorted(raw["category"].unique()),
)

st.sidebar.caption(f"{len(raw):,} rows loaded from `{DATA_FILE.name}`")

if not regions or not categories:
    st.warning("Select at least one region and one product category.")
    st.stop()

start_ts = pd.Timestamp(start_date)
end_ts = pd.Timestamp(end_date) + pd.Timedelta(days=1)

base_mask = raw["region"].isin(regions) & raw["category"].isin(categories)
filtered = raw[base_mask & (raw["date"] >= start_ts) & (raw["date"] < end_ts)]

if filtered.empty:
    st.warning("No sales match the selected filters.")
    st.stop()

# ---------------------------------------------------------------------------
# Headline KPIs
# ---------------------------------------------------------------------------
st.title("Sales Explorer")
st.caption(
    f"Showing {start_ts:%b %d, %Y} – {end_ts - pd.Timedelta(days=1):%b %d, %Y} "
    f"· {len(regions)} region(s) · {len(categories)} category(ies)"
)

span = end_ts - start_ts
prev_start = start_ts - span
prev_end = start_ts
previous = raw[base_mask & (raw["date"] >= prev_start) & (raw["date"] < prev_end)]

revenue = float(filtered["revenue"].sum())
units = float(filtered["units"].sum())
transactions = len(filtered)
avg_value = revenue / transactions if transactions else 0.0

prev_revenue = float(previous["revenue"].sum()) if not previous.empty else None
prev_units = float(previous["units"].sum()) if not previous.empty else None
prev_transactions = len(previous) if not previous.empty else None
prev_avg = (
    float(previous["revenue"].sum()) / len(previous) if not previous.empty else None
)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total revenue", fmt_money(revenue, compact=True), fmt_delta(revenue, prev_revenue))
k2.metric("Units sold", f"{units:,.0f}", fmt_delta(units, prev_units))
k3.metric("Transactions", f"{transactions:,}", fmt_delta(transactions, prev_transactions))
k4.metric("Avg. revenue / transaction", fmt_money(avg_value), fmt_delta(avg_value, prev_avg))

st.divider()

# ---------------------------------------------------------------------------
# Revenue over time
# ---------------------------------------------------------------------------
st.subheader("Revenue over time")
granularity = st.radio(
    "Aggregate by",
    options=["Daily", "Weekly", "Monthly"],
    index=2,
    horizontal=True,
)

freq = {"Daily": "D", "Weekly": "W", "Monthly": "MS"}[granularity]
ts = (
    filtered.set_index("date")
    .resample(freq)["revenue"]
    .sum()
    .reset_index()
)

time_base = alt.Chart(ts).encode(
    x=alt.X("date:T", title="Date"),
    y=alt.Y("revenue:Q", title="Revenue", axis=alt.Axis(format="~s")),
    tooltip=[
        alt.Tooltip("date:T", title="Date", format="%b %d, %Y"),
        alt.Tooltip("revenue:Q", title="Revenue", format="$,.0f"),
    ],
)
time_layers = [
    time_base.mark_area(opacity=0.15, color="#4C78A8"),
    time_base.mark_line(color="#4C78A8", strokeWidth=2),
]
if len(ts) <= 60:
    time_layers.append(time_base.mark_point(filled=True, size=45, color="#4C78A8"))

time_chart = alt.layer(*time_layers).properties(height=360)
st.altair_chart(time_chart, width="stretch")

st.divider()

# ---------------------------------------------------------------------------
# Breakdown by region and product category
# ---------------------------------------------------------------------------
st.subheader("Breakdown by region and product category")

agg = (
    filtered.groupby(["region", "category"], as_index=False)
    .agg(revenue=("revenue", "sum"), units=("units", "sum"), transactions=("revenue", "size"))
)
region_order = (
    agg.groupby("region")["revenue"].sum().sort_values(ascending=False).index.tolist()
)
category_order = (
    agg.groupby("category")["revenue"].sum().sort_values(ascending=False).index.tolist()
)

tooltips = [
    alt.Tooltip("region:N", title="Region"),
    alt.Tooltip("category:N", title="Category"),
    alt.Tooltip("revenue:Q", title="Revenue", format="$,.0f"),
    alt.Tooltip("units:Q", title="Units", format=",.0f"),
    alt.Tooltip("transactions:Q", title="Transactions", format=",.0f"),
]

by_region = (
    alt.Chart(agg)
    .mark_bar()
    .encode(
        x=alt.X("region:N", title="Region", sort=region_order),
        y=alt.Y("revenue:Q", title="Revenue", axis=alt.Axis(format="~s")),
        color=alt.Color("category:N", title="Category"),
        tooltip=tooltips,
    )
    .properties(height=340, title="Revenue by region (split by category)")
)

by_category = (
    alt.Chart(agg)
    .mark_bar()
    .encode(
        x=alt.X("category:N", title="Product category", sort=category_order),
        y=alt.Y("revenue:Q", title="Revenue", axis=alt.Axis(format="~s")),
        color=alt.Color("region:N", title="Region"),
        tooltip=tooltips,
    )
    .properties(height=340, title="Revenue by category (split by region)")
)

col1, col2 = st.columns(2)
with col1:
    st.altair_chart(by_region, width="stretch")
with col2:
    st.altair_chart(by_category, width="stretch")

pivot = (
    agg.pivot(index="region", columns="category", values="revenue")
    .fillna(0)
    .round(2)
)
pivot["Total"] = pivot.sum(axis=1)
pivot = pivot.sort_values("Total", ascending=False)
pivot.loc["Total"] = pivot.sum()
pivot = pivot.reset_index().rename(columns={"region": "Region"})

st.markdown("**Revenue by region and category**")
st.dataframe(
    pivot,
    hide_index=True,
    width="stretch",
    column_config={
        col: st.column_config.NumberColumn(
            col, format="$%.0f" if col != "Total" else "$%.0f"
        )
        for col in pivot.columns
        if col != "Region"
    },
)

with st.expander("View and download filtered data"):
    st.dataframe(
        filtered[["date", "region", "category", "units", "revenue"]],
        hide_index=True,
        width="stretch",
        column_config={
            "date": st.column_config.DateColumn("Date", format="YYYY-MM-DD"),
            "units": st.column_config.NumberColumn("Units", format="%d"),
            "revenue": st.column_config.NumberColumn("Revenue", format="$%.2f"),
        },
    )
    st.download_button(
        "Download filtered data (CSV)",
        data=filtered.to_csv(index=False).encode("utf-8"),
        file_name="filtered_sales.csv",
        mime="text/csv",
    )
