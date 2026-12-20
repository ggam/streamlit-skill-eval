from pathlib import Path

import pandas as pd
import streamlit as st

DATA_PATH = Path(__file__).parent / "sales.csv"

TEAL = "#0F766E"
PALETTE = ["#0F766E", "#3B82F6", "#F59E0B", "#8B5CF6"]


@st.cache_data(ttl=3600)
def load_sales(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["date"])
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    return df.sort_values("date").reset_index(drop=True)


def compact_currency(value: float) -> str:
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:,.2f}M"
    if abs(value) >= 1_000:
        return f"${value / 1_000:,.1f}K"
    return f"${value:,.0f}"


def aggregate_over_time(df: pd.DataFrame, granularity: str) -> pd.DataFrame:
    if granularity == "Daily":
        period = df["date"].dt.normalize()
    elif granularity == "Weekly":
        period = df["date"].dt.to_period("W").dt.start_time
    else:
        period = df["date"].dt.to_period("M").dt.start_time

    return (
        df.assign(period=period)
        .groupby("period", as_index=False)
        .agg(
            revenue=("revenue", "sum"),
            units=("units", "sum"),
            orders=("revenue", "size"),
        )
        .sort_values("period")
    )


st.set_page_config(
    page_title="Sales Explorer",
    page_icon="📊",
    layout="wide",
)

try:
    sales = load_sales(str(DATA_PATH))
except FileNotFoundError:
    st.error(f"Could not find `{DATA_PATH.name}` next to the app.")
    st.stop()

# Sidebar filters
min_date = sales["date"].min().date()
max_date = sales["date"].max().date()

with st.sidebar:
    st.header("Filters")

    selected_dates = st.date_input(
        "Date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )

    selected_regions = st.multiselect(
        "Region",
        options=sorted(sales["region"].unique()),
        default=sorted(sales["region"].unique()),
        placeholder="All regions",
    )

    selected_categories = st.multiselect(
        "Product category",
        options=sorted(sales["category"].unique()),
        default=sorted(sales["category"].unique()),
        placeholder="All categories",
    )

# Validate filters
if isinstance(selected_dates, tuple):
    if len(selected_dates) != 2:
        st.info("Select both a start and an end date to see results.")
        st.stop()
    start_date, end_date = selected_dates
else:
    start_date = end_date = selected_dates

if not selected_regions or not selected_categories:
    st.warning("Select at least one region and one product category to see results.")
    st.stop()

mask = (
    (sales["date"] >= pd.Timestamp(start_date))
    & (sales["date"] <= pd.Timestamp(end_date))
    & (sales["region"].isin(selected_regions))
    & (sales["category"].isin(selected_categories))
)
filtered = sales.loc[mask].copy()

if filtered.empty:
    st.warning("No sales match the selected filters. Try widening the date range or filters.")
    st.stop()

# Header
st.title("Sales Explorer")
st.caption(
    f"{start_date:%b %d, %Y} – {end_date:%b %d, %Y} · "
    f"{len(filtered):,} orders · {filtered['region'].nunique()} regions · "
    f"{filtered['category'].nunique()} categories"
)

# Headline KPIs
total_revenue = filtered["revenue"].sum()
total_units = int(filtered["units"].sum())
total_orders = len(filtered)
avg_order_value = total_revenue / total_orders if total_orders else 0

kpi1, kpi2, kpi3, kpi4 = st.columns(4)
kpi1.metric(
    "Revenue",
    compact_currency(total_revenue),
    help=f"${total_revenue:,.2f} across the selected period",
    border=True,
)
kpi2.metric(
    "Units sold",
    f"{total_units:,}",
    help="Total units sold across all selected orders",
    border=True,
)
kpi3.metric(
    "Orders",
    f"{total_orders:,}",
    help="Number of order lines in the selected data",
    border=True,
)
kpi4.metric(
    "Avg. order value",
    f"${avg_order_value:,.0f}",
    help="Total revenue divided by number of orders",
    border=True,
)

st.space("small")

# Revenue over time
time_header, time_control = st.columns([4, 1], vertical_alignment="bottom")
with time_header:
    st.subheader("Revenue over time")
with time_control:
    granularity = st.segmented_control(
        "Time granularity",
        options=["Daily", "Weekly", "Monthly"],
        default="Monthly",
        required=True,
        label_visibility="collapsed",
        key="granularity",
    )

time_df = aggregate_over_time(filtered, granularity)
line_data = [
    [period.strftime("%Y-%m-%d"), float(revenue)]
    for period, revenue in zip(time_df["period"], time_df["revenue"])
]

trend_spec = {
    "grid": {"left": 12, "right": 24, "top": 20, "bottom": 12, "containLabel": True},
    "tooltip": {
        "trigger": "axis",
        "valueFormatter": "dollar",
    },
    "xAxis": {
        "type": "time",
        "axisTick": {"show": False},
        "splitLine": {"show": False},
    },
    "yAxis": {
        "type": "value",
        "axisLabel": {"formatter": "dollar"},
        "splitLine": {"lineStyle": {"type": "dashed", "opacity": 0.5}},
    },
    "series": [
        {
            "name": "Revenue",
            "type": "line",
            "smooth": True,
            "symbol": "circle",
            "symbolSize": 6,
            "showSymbol": len(time_df) <= 40,
            "lineStyle": {"width": 2.5, "color": TEAL},
            "itemStyle": {"color": TEAL},
            "areaStyle": {"color": TEAL, "opacity": 0.14},
            "data": line_data,
        }
    ],
    "animationDuration": 400,
}

st.echarts_chart(
    trend_spec,
    height=340,
    alt=(
        f"Line chart of revenue over time at {granularity.lower()} granularity "
        f"from {start_date:%b %d, %Y} to {end_date:%b %d, %Y}."
    ),
)

st.space("small")

# Breakdowns by region and category
region_col, category_col = st.columns(2)

with region_col:
    st.subheader("Revenue by region")
    region_df = (
        filtered.groupby("region", as_index=False)
        .agg(
            revenue=("revenue", "sum"),
            units=("units", "sum"),
            orders=("revenue", "size"),
        )
        .sort_values("revenue", ascending=False)
    )

    region_colors = {
        region: PALETTE[index % len(PALETTE)]
        for index, region in enumerate(sorted(sales["region"].unique()))
    }

    region_spec = {
        "grid": {"left": 8, "right": 56, "top": 8, "bottom": 8, "containLabel": True},
        "tooltip": {
            "trigger": "item",
            "valueFormatter": "dollar",
        },
        "xAxis": {
            "type": "value",
            "axisLabel": {"formatter": "dollar"},
            "splitLine": {"lineStyle": {"type": "dashed", "opacity": 0.5}},
        },
        "yAxis": {
            "type": "category",
            "inverse": True,
            "data": region_df["region"].tolist(),
            "axisTick": {"show": False},
            "axisLine": {"show": False},
            "axisLabel": {"fontSize": 13},
        },
        "series": [
            {
                "name": "Revenue",
                "type": "bar",
                "barWidth": 24,
                "label": {
                    "show": True,
                    "position": "right",
                    "formatter": "compact",
                    "color": "#374151",
                    "fontWeight": "bold",
                },
                "data": [
                    {
                        "value": float(row.revenue),
                        "itemStyle": {
                            "color": region_colors[row.region],
                            "borderRadius": [0, 4, 4, 0],
                        },
                    }
                    for row in region_df.itertuples(index=False)
                ],
            }
        ],
        "animationDuration": 400,
    }

    st.echarts_chart(
        region_spec,
        height=340,
        alt=(
            "Horizontal bar chart of revenue by region, ranked highest to lowest: "
            + ", ".join(
                f"{row.region} ${row.revenue:,.0f}"
                for row in region_df.itertuples(index=False)
            )
            + "."
        ),
    )

with category_col:
    st.subheader("Revenue by product category")
    category_df = (
        filtered.groupby("category", as_index=False)
        .agg(
            revenue=("revenue", "sum"),
            units=("units", "sum"),
            orders=("revenue", "size"),
        )
        .sort_values("revenue", ascending=False)
    )

    category_colors = {
        category: PALETTE[index % len(PALETTE)]
        for index, category in enumerate(sorted(sales["category"].unique()))
    }

    category_spec = {
        "tooltip": {"trigger": "item", "valueFormatter": "dollar"},
        "legend": {
            "bottom": 0,
            "left": "center",
            "icon": "circle",
            "itemWidth": 10,
            "itemHeight": 10,
        },
        "series": [
            {
                "name": "Revenue",
                "type": "pie",
                "radius": ["48%", "74%"],
                "center": ["50%", "43%"],
                "avoidLabelOverlap": True,
                "itemStyle": {"borderColor": "#FFFFFF", "borderWidth": 2},
                "label": {"show": False},
                "emphasis": {"label": {"show": False}},
                "data": [
                    {
                        "name": row.category,
                        "value": float(row.revenue),
                        "itemStyle": {"color": category_colors[row.category]},
                    }
                    for row in category_df.itertuples(index=False)
                ],
            }
        ],
        "animationDuration": 400,
    }

    st.echarts_chart(
        category_spec,
        height=340,
        alt=(
            "Donut chart showing the share of revenue by product category: "
            + ", ".join(
                f"{row.category} ${row.revenue:,.0f}"
                for row in category_df.itertuples(index=False)
            )
            + "."
        ),
    )

# Detail table
with st.expander("View filtered data"):
    table_df = filtered.sort_values("date", ascending=False)[
        ["date", "region", "category", "units", "revenue"]
    ]
    st.dataframe(
        table_df,
        hide_index=True,
        width="stretch",
        alt="Table of filtered sales orders with date, region, category, units, and revenue.",
        column_config={
            "date": st.column_config.DateColumn("Date", format="YYYY-MM-DD"),
            "region": st.column_config.TextColumn("Region"),
            "category": st.column_config.TextColumn("Product category"),
            "units": st.column_config.NumberColumn("Units", format="%d"),
            "revenue": st.column_config.NumberColumn("Revenue", format="$%.2f"),
        },
    )
