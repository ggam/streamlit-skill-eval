from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA_PATH = Path(__file__).parent / "sales.csv"
REQUIRED_COLUMNS = ["date", "region", "category", "units", "revenue"]


@st.cache_data
def load_data(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")

    df = df[REQUIRED_COLUMNS].copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["units"] = pd.to_numeric(df["units"], errors="coerce")
    df["revenue"] = pd.to_numeric(df["revenue"], errors="coerce")
    df["region"] = df["region"].astype(str).str.strip()
    df["category"] = df["category"].astype(str).str.strip()
    df = df.dropna(subset=["date", "region", "category", "units", "revenue"])
    return df.sort_values("date").reset_index(drop=True)


def fmt_money(value: float) -> str:
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:,.2f}M"
    if abs(value) >= 1_000:
        return f"${value:,.0f}"
    return f"${value:,.2f}"


def money_axis(title: str) -> alt.Axis:
    return alt.Axis(title=title, format="$,.0f")


def money_tooltip(field: str = "revenue") -> alt.Tooltip:
    return alt.Tooltip(f"{field}:Q", title="Revenue", format="$,.2f")


st.set_page_config(
    page_title="Sales Explorer",
    layout="wide",
    initial_sidebar_state="expanded",
)

try:
    sales = load_data(str(DATA_PATH))
except FileNotFoundError:
    st.error(f"Could not find `{DATA_PATH.name}` next to `streamlit_app.py`.")
    st.stop()
except Exception as exc:
    st.error(f"Could not load the sales data: {exc}")
    st.stop()

if sales.empty:
    st.warning("The sales dataset is empty.")
    st.stop()

# ---------------------------------------------------------------------------
# Sidebar filters
# ---------------------------------------------------------------------------
st.sidebar.header("Filters")

min_date = sales["date"].min().date()
max_date = sales["date"].max().date()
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
        start_date = min_date
        end_date = max_date
else:
    start_date = end_date = date_range

if start_date > end_date:
    st.sidebar.error("The start date must be on or before the end date.")
    st.stop()

regions = sorted(sales["region"].unique())
selected_regions = st.sidebar.multiselect(
    "Region", options=regions, default=regions, placeholder="All regions"
)

categories = sorted(sales["category"].unique())
selected_categories = st.sidebar.multiselect(
    "Product category", options=categories, default=categories, placeholder="All categories"
)

filtered = sales[
    (sales["date"].dt.date >= start_date)
    & (sales["date"].dt.date <= end_date)
    & (sales["region"].isin(selected_regions))
    & (sales["category"].isin(selected_categories))
].copy()

if filtered.empty:
    st.sidebar.warning("No rows match the current filters.")
    st.info("Try widening the date range or selecting more regions/categories.")
    st.stop()

st.sidebar.download_button(
    "Download filtered data (CSV)",
    data=filtered.to_csv(index=False).encode("utf-8"),
    file_name="sales_filtered.csv",
    mime="text/csv",
    width="stretch",
)
st.sidebar.caption(
    f"{len(filtered):,} rows · {start_date:%b %d, %Y} – {end_date:%b %d, %Y}"
)

# ---------------------------------------------------------------------------
# Header + KPIs
# ---------------------------------------------------------------------------
st.title("Sales Explorer")
st.caption("Explore revenue performance across time, regions, and product categories.")

total_revenue = filtered["revenue"].sum()
total_units = filtered["units"].sum()
transactions = len(filtered)
avg_order_value = total_revenue / transactions

kpi1, kpi2, kpi3, kpi4 = st.columns(4)
kpi1.metric("Total revenue", fmt_money(total_revenue), border=True)
kpi2.metric("Units sold", f"{total_units:,.0f}", border=True)
kpi3.metric("Transactions", f"{transactions:,}", border=True)
kpi4.metric("Avg. revenue / transaction", fmt_money(avg_order_value), border=True)

st.divider()

# ---------------------------------------------------------------------------
# Revenue over time
# ---------------------------------------------------------------------------
trend_header, trend_control = st.columns([3, 1])
trend_header.subheader("Revenue over time")
with trend_control:
    granularity = st.radio(
        "Granularity",
        options=["Daily", "Weekly", "Monthly"],
        index=2,
        horizontal=True,
        label_visibility="collapsed",
    )

freq_map = {"Daily": "D", "Weekly": "W", "Monthly": "M"}
trend = (
    filtered.assign(period=filtered["date"].dt.to_period(freq_map[granularity]))
    .groupby("period", as_index=False)["revenue"]
    .sum()
)
trend["period"] = trend["period"].dt.start_time

date_format = {"Daily": "%b %d, %Y", "Weekly": "%b %d, %Y", "Monthly": "%b %Y"}[granularity]

trend_chart = (
    alt.Chart(trend)
    .mark_area(
        line={"color": "#4C78A8", "strokeWidth": 2},
        color=alt.Gradient(
            gradient="linear",
            stops=[
                alt.GradientStop(color="rgba(76, 120, 168, 0.35)", offset=0),
                alt.GradientStop(color="rgba(76, 120, 168, 0.03)", offset=1),
            ],
            x1=1,
            x2=1,
            y1=1,
            y2=0,
        ),
        interpolate="monotone",
    )
    .encode(
        x=alt.X(
            "period:T",
            title=None,
            axis=alt.Axis(format=date_format, labelAngle=0, tickCount=8),
        ),
        y=alt.Y("revenue:Q", title="Revenue", axis=money_axis("Revenue")),
        tooltip=[
            alt.Tooltip("period:T", title="Period", format=date_format),
            money_tooltip(),
        ],
    )
    .properties(height=350)
)

st.altair_chart(trend_chart, width="stretch")

st.divider()

# ---------------------------------------------------------------------------
# Breakdown by region and category
# ---------------------------------------------------------------------------
st.subheader("Breakdown by region and category")

region_agg = (
    filtered.groupby("region", as_index=False)
    .agg(revenue=("revenue", "sum"), units=("units", "sum"), transactions=("revenue", "size"))
    .sort_values("revenue", ascending=False)
)
category_agg = (
    filtered.groupby("category", as_index=False)
    .agg(revenue=("revenue", "sum"), units=("units", "sum"), transactions=("revenue", "size"))
    .sort_values("revenue", ascending=False)
)

def breakdown_chart(data: pd.DataFrame, dimension: str) -> alt.Chart:
    return (
        alt.Chart(data)
        .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
        .encode(
            x=alt.X("revenue:Q", title="Revenue", axis=money_axis("Revenue")),
            y=alt.Y(f"{dimension}:N", title=None, sort="-x"),
            color=alt.Color(f"{dimension}:N", legend=None, scale=alt.Scale(scheme="tableau10")),
            tooltip=[
                alt.Tooltip(f"{dimension}:N", title=dimension.title()),
                money_tooltip(),
                alt.Tooltip("units:Q", title="Units", format=",.0f"),
                alt.Tooltip("transactions:Q", title="Transactions", format=","),
            ],
        )
        .properties(height=300)
    )


region_col, category_col = st.columns(2)
with region_col:
    st.markdown("**Revenue by region**")
    st.altair_chart(breakdown_chart(region_agg, "region"), width="stretch")
with category_col:
    st.markdown("**Revenue by product category**")
    st.altair_chart(breakdown_chart(category_agg, "category"), width="stretch")

# Share of revenue tables side by side
share_region, share_category = st.columns(2)
with share_region:
    region_display = pd.DataFrame(
        {
            "region": region_agg["region"],
            "revenue": region_agg["revenue"].map(lambda v: f"${v:,.2f}"),
            "units": region_agg["units"].map(lambda v: f"{v:,.0f}"),
            "transactions": region_agg["transactions"].map(lambda v: f"{v:,}"),
            "share": region_agg["revenue"] / total_revenue,
        }
    )
    st.dataframe(
        region_display[["region", "revenue", "units", "transactions", "share"]],
        hide_index=True,
        width="stretch",
        column_config={
            "region": "Region",
            "revenue": "Revenue",
            "units": "Units",
            "transactions": "Transactions",
            "share": st.column_config.ProgressColumn(
                "Share of revenue", format="percent", min_value=0, max_value=1
            ),
        },
    )
with share_category:
    category_display = pd.DataFrame(
        {
            "category": category_agg["category"],
            "revenue": category_agg["revenue"].map(lambda v: f"${v:,.2f}"),
            "units": category_agg["units"].map(lambda v: f"{v:,.0f}"),
            "transactions": category_agg["transactions"].map(lambda v: f"{v:,}"),
            "share": category_agg["revenue"] / total_revenue,
        }
    )
    st.dataframe(
        category_display[["category", "revenue", "units", "transactions", "share"]],
        hide_index=True,
        width="stretch",
        column_config={
            "category": "Product category",
            "revenue": "Revenue",
            "units": "Units",
            "transactions": "Transactions",
            "share": st.column_config.ProgressColumn(
                "Share of revenue", format="percent", min_value=0, max_value=1
            ),
        },
    )

with st.expander("Region × category detail"):
    cross = (
        filtered.pivot_table(
            index="region",
            columns="category",
            values="revenue",
            aggfunc="sum",
            fill_value=0,
        )
        .round(2)
    )
    cross["Total"] = cross.sum(axis=1)
    cross = cross.sort_values("Total", ascending=False)
    st.dataframe(
        cross,
        width="stretch",
        column_config={
            col: st.column_config.NumberColumn(col, format="$%.2f") for col in cross.columns
        },
    )
