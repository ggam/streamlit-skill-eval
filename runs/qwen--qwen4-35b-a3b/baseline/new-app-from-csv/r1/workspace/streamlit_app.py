"""Explore sales.csv: headline KPIs, revenue over time, and region/category breakdowns."""

from __future__ import annotations

import pandas as pd
import streamlit as st

CHART_HEIGHT = 350
TIME_RANGES = ["All", "2026", "Last 6M", "Last 90 days"]
GRANULARITIES = ["Daily", "Weekly", "Monthly"]


# =============================================================================
# Data loading
# =============================================================================


@st.cache_data(ttl="1h")
def load_sales() -> pd.DataFrame:
    """Load and tidy the sales CSV. Cheap enough to cache; filters run outside."""
    df = pd.read_csv("sales.csv", parse_dates=["date"])
    return df.sort_values("date")


# =============================================================================
# Formatting and helpers
# =============================================================================


def money(value: float) -> str:
    """Format dollars compactly, e.g. $1.2M, $845k, $930."""
    abs_value = abs(value)
    if abs_value >= 1_000_000:
        return f"${value / 1_000_000:,.1f}M"
    if abs_value >= 1_000:
        return f"${value / 1_000:,.0f}k"
    return f"${value:,.0f}"


def pct_change(current: float, previous: float) -> str | None:
    """Return the signed percent change between two periods, or None."""
    if previous <= 0:
        return None
    return f"{current / previous - 1:+.1%}"


def period_kpis(df: pd.DataFrame) -> dict:
    """Compare the most recent slice of the range against the equally long one before it."""
    span = (df["date"].max() - df["date"].min()).days
    window = max(1, min(90, span // 2))
    cutoff = df["date"].max() - pd.Timedelta(days=window)
    latest, earlier = df[df["date"] > cutoff], df[df["date"] <= cutoff]
    result = {}
    for name, column in [
        ("revenue", "revenue"),
        ("units", "units"),
        ("orders", None),
    ]:
        current = len(latest) if column is None else latest[column].sum()
        previous = len(earlier) if column is None else earlier[column].sum()
        result[name] = pct_change(float(current), float(previous))
    current_aov = latest["revenue"].sum() / len(latest) if len(latest) else 0
    previous_aov = earlier["revenue"].sum() / len(earlier) if len(earlier) else 0
    result["aov"] = pct_change(current_aov, previous_aov)
    return result


def apply_filters(df: pd.DataFrame, regions: list, categories: list, time_range: str) -> pd.DataFrame:
    """Apply the toolbar filters; an empty multi-selection means 'all'."""
    filtered = df
    if regions:
        filtered = filtered[filtered["region"].isin(regions)]
    if categories:
        filtered = filtered[filtered["category"].isin(categories)]
    end = filtered["date"].max()
    if time_range == "2026":
        filtered = filtered[filtered["date"] >= pd.Timestamp("2026-01-01")]
    elif time_range == "Last 6M":
        filtered = filtered[filtered["date"] > end - pd.DateOffset(months=6)]
    elif time_range == "Last 90 days":
        filtered = filtered[filtered["date"] > end - pd.Timedelta(days=90)]
    return filtered


def resample_time_series(df: pd.DataFrame, granularity: str) -> pd.DataFrame:
    """Aggregate daily revenue into the selected granularity."""
    if granularity == "Daily":
        grouped = df.groupby("date")["revenue"]
    elif granularity == "Weekly":
        week_start = df["date"] - pd.to_timedelta(df["date"].dt.weekday, unit="d")
        grouped = df.groupby(week_start)["revenue"]
    else:
        grouped = df.groupby(df["date"].dt.to_period("M").dt.start_time)["revenue"]
    return grouped.sum().reset_index(name="revenue")


# =============================================================================
# Page setup and filter toolbar
# =============================================================================

st.set_page_config(
    page_title="Sales explorer",
    page_icon=":material/insights:",
    layout="wide",
)

sales = load_sales()


def reset_filters() -> None:
    """Restore every toolbar widget to its default (callbacks can assign keys)."""
    st.session_state.regions = []
    st.session_state.categories = []
    st.session_state.time_range = "All"
    st.session_state.granularity = "Daily"


with st.container(
    horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"
):
    st.title("Sales explorer", icon=":material/insights:", anchor=False)
    st.button(
        "Reset", icon=":material/restart_alt:", type="tertiary", on_click=reset_filters
    )

regions = sales["region"].unique().tolist()
categories = sales["category"].unique().tolist()

with st.container(horizontal=True, vertical_alignment="center"):
    selected_regions = st.pills(
        "Regions",
        regions,
        selection_mode="multi",
        key="regions",
        bind="query-params",
        help="Leave unselected to include every region",
    )
    selected_categories = st.pills(
        "Categories",
        categories,
        selection_mode="multi",
        key="categories",
        bind="query-params",
        help="Leave unselected to include every category",
    )
    time_range = st.segmented_control(
        "Time range",
        TIME_RANGES,
        default="All",
        required=True,
        key="time_range",
        bind="query-params",
    )

filtered = apply_filters(sales, selected_regions, selected_categories, time_range)

if filtered.empty:
    st.error("No sales match the current filters.", icon=":material/error:")
    st.stop()

first_day, last_day = filtered["date"].min(), filtered["date"].max()
scope = "all regions" if not selected_regions else ", ".join(selected_regions)
scope += "; " + ("all categories" if not selected_categories else ", ".join(selected_categories))
st.caption(f"{len(filtered):,} records · {first_day:%b %Y} – {last_day:%b %Y} · {scope}")

# =============================================================================
# Headline KPIs
# =============================================================================

total_revenue = filtered["revenue"].sum()
total_units = int(filtered["units"].sum())
order_count = len(filtered)
avg_order = total_revenue / order_count

# Monthly sparklines give each KPI trend context.
monthly = filtered.groupby(filtered["date"].dt.to_period("M").dt.start_time)
spark = {
    "revenue": monthly["revenue"].sum(),
    "units": monthly["units"].sum(),
    "orders": monthly.size(),
    "aov": monthly["revenue"].sum() / monthly.size(),
}
deltas = period_kpis(filtered)


TREND_DESC = "last stretch vs. the one before"

with st.container(horizontal=True):
    st.metric(
        "Revenue",
        money(total_revenue),
        delta=deltas["revenue"],
        delta_description=TREND_DESC,
        border=True,
        chart_data=spark["revenue"],
    )
    st.metric(
        "Units sold",
        f"{total_units:,}",
        delta=deltas["units"],
        delta_description=TREND_DESC,
        border=True,
        chart_data=spark["units"],
    )
    st.metric(
        "Orders",
        f"{order_count:,}",
        delta=deltas["orders"],
        delta_description=TREND_DESC,
        border=True,
        chart_data=spark["orders"],
        chart_type="bar",
    )
    st.metric(
        "Avg revenue per order",
        money(avg_order),
        delta=deltas["aov"],
        delta_description=TREND_DESC,
        border=True,
        chart_data=spark["aov"],
    )

# =============================================================================
# Revenue over time
# =============================================================================

granularity = st.segmented_control(
    "Granularity",
    GRANULARITIES,
    default="Daily",
    required=True,
    key="granularity",
    bind="query-params",
)
trend = resample_time_series(filtered, granularity.lower())
peak_row = trend.loc[trend["revenue"].idxmax()]

with st.card(
    "Revenue over time",
    icon=":material/show_chart:",
    caption=f"{granularity} totals · zoom with the slider below the chart",
):
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
            "dataset": {"source": trend},
            "xAxis": {"type": "time"},
            "yAxis": {"axisLabel": {"formatter": "compact"}},
            "dataZoom": [{"type": "inside"}, {"type": "slider"}],
            "series": [
                {
                    "type": "line",
                    "showSymbol": False,
                    "encode": {"x": "date", "y": "revenue"},
                }
            ],
        },
        height=CHART_HEIGHT,
        alt=(
            f"{granularity} revenue from {first_day:%b %Y} to {last_day:%b %Y}, "
            f"peaking at {money(peak_row['revenue'])} in {peak_row['date']:%b %Y}"
        ),
    )

# =============================================================================
# Breakdowns by region and category
# =============================================================================

top_region = filtered.groupby("region")["revenue"].sum().idxmax()
top_category = filtered.groupby("category")["revenue"].sum().idxmax()


def breakdown_chart(dimension: str, frame: pd.DataFrame) -> dict:
    """Build a horizontal bar option with the largest bar on top."""
    ranked = (
        frame.groupby(dimension)["revenue"]
        .sum()
        .sort_values()  # ascending: category axes draw bottom-up
        .reset_index()
    )
    return {
        "tooltip": {"valueFormatter": "dollar"},
        "dataset": {"source": ranked},
        "grid": {"left": 100, "right": 30, "containLabel": True},
        "xAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
        "yAxis": {"type": "category"},
        "series": [
            {"type": "bar", "encode": {"x": "revenue", "y": dimension}}
        ],
    }


with st.grid(2):
    with st.card("Revenue by region", icon=":material/public:"):
        st.echarts_chart(
            breakdown_chart("region", filtered),
            height=300,
            alt=f"Revenue by region, highest for {top_region}",
        )
    with st.card("Revenue by category", icon=":material/category:"):
        st.echarts_chart(
            breakdown_chart("category", filtered),
            height=300,
            alt=f"Revenue by product category, highest for {top_category}",
        )