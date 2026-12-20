"""Sales explorer dashboard.

Reads ``sales.csv`` and provides:
- Headline KPIs with sparklines and period-over-period deltas when available
- Revenue over time, switchable between daily, weekly, and monthly totals
- Revenue breakdowns by region and product category, plus a cross-tab table

Run with ``streamlit run streamlit_app.py``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal, cast

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Sales explorer",
    page_icon=":material/insights:",
    layout="wide",
)

DATA_FILE = Path(__file__).with_name("sales.csv")
PERIODS = ["3M", "6M", "12M", "YTD", "All", "Custom"]
GRANULARITIES = ["Daily", "Weekly", "Monthly"]
VIEWS = ["Revenue", "Share"]

CHART_HEIGHT = 340
BREAKDOWN_HEIGHT = 300
KPI_HEIGHT = 184


# =============================================================================
# Data loading and filtering
# =============================================================================


@st.cache_data(ttl="1h", show_spinner="Loading sales data...")
def load_sales(path: str) -> pd.DataFrame:
    """Load and clean sales records from a CSV file."""
    df = pd.read_csv(path)
    required = ["date", "region", "category", "units", "revenue"]
    missing = [column for column in required if column not in df.columns]
    if missing:
        raise ValueError(f"sales.csv is missing required columns: {', '.join(missing)}")

    df = df[required].copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["region"] = df["region"].astype("string").str.strip()
    df["category"] = df["category"].astype("string").str.strip()
    df["units"] = pd.to_numeric(df["units"], errors="coerce")
    df["revenue"] = pd.to_numeric(df["revenue"], errors="coerce")
    df = df.dropna(subset=required)

    # Multiple records can share a date, region, and category. They are
    # separate sales records and are kept and summed.
    return df


def filter_sales(
    df: pd.DataFrame,
    start: pd.Timestamp,
    end: pd.Timestamp,
    regions: list[str],
    categories: list[str],
) -> pd.DataFrame:
    """Keep records inside the date range and selected dimensions."""
    mask = df["date"].between(start, end)
    if regions:
        mask &= df["region"].isin(regions)
    if categories:
        mask &= df["category"].isin(categories)
    return df.loc[mask]


def resolve_date_range(
    period: str,
    custom: object,
    min_date: pd.Timestamp,
    max_date: pd.Timestamp,
) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Turn a period preset or custom date selection into inclusive dates."""
    if period == "Custom":
        dates: list[pd.Timestamp] = []
        if isinstance(custom, (tuple, list)):
            dates = [to_timestamp(value) for value in custom]
        if len(dates) == 2:
            start, end = dates
        elif len(dates) == 1:
            start = end = dates[0]
        else:
            start, end = min_date, max_date
        start = to_timestamp(min(max(start.normalize(), min_date), max_date))
        end = to_timestamp(min(max(end.normalize(), min_date), max_date))
        if start > end:
            start, end = end, start
        return start, end

    if period == "All":
        return min_date, max_date
    if period == "YTD":
        year_start = pd.Timestamp(year=max_date.year, month=1, day=1)
        return to_timestamp(max(min_date, year_start)), max_date

    months = {"3M": 3, "6M": 6, "12M": 12}.get(period)
    if months is None:
        return min_date, max_date
    month_index = max_date.year * 12 + (max_date.month - 1) - (months - 1)
    start_of_window = pd.Timestamp(
        year=month_index // 12, month=month_index % 12 + 1, day=1
    )
    return to_timestamp(max(min_date, start_of_window)), max_date


# =============================================================================
# Formatting and aggregation helpers
# =============================================================================


def to_timestamp(value: Any) -> pd.Timestamp:
    """Convert a date-like value to a Timestamp with a non-nullable type."""
    return cast(pd.Timestamp, pd.Timestamp(value))


def format_money(value: float, *, compact: bool = True) -> str:
    """Format a dollar amount, compact by default for headline figures."""
    if not compact:
        return f"${value:,.0f}"
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:,.2f}M"
    if abs(value) >= 1_000:
        return f"${value / 1_000:,.1f}K"
    return f"${value:,.0f}"


def format_date(value: pd.Timestamp) -> str:
    """Format a date without a platform-specific leading-zero flag."""
    return f"{value:%b} {value.day}, {value.year}"


def describe_filter(values: list[str], all_options: list[str], all_label: str) -> str:
    """Summarize a multi-select filter for the header caption."""
    if not values or set(values) == set(all_options):
        return all_label
    return ", ".join(option for option in all_options if option in values)


def summarize_kpis(df: pd.DataFrame) -> dict[str, float]:
    """Compute the headline totals for a set of sales records."""
    revenue = float(df["revenue"].sum())
    orders = len(df)
    return {
        "revenue": revenue,
        "units": float(df["units"].sum()),
        "orders": float(orders),
        "aov": revenue / orders if orders else 0.0,
    }


def pct_delta(current: float, previous: float | None) -> str | None:
    """Return a signed percent change, or None when it is undefined."""
    if previous is None or pd.isna(previous) or previous == 0:
        return None
    return f"{current / previous - 1:+.1%}"


def monthly_series(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate records to monthly totals for the KPI sparklines."""
    monthly = (
        df.assign(month=df["date"].dt.to_period("M").dt.to_timestamp())
        .groupby("month", as_index=False)
        .agg(
            revenue=("revenue", "sum"),
            units=("units", "sum"),
            orders=("revenue", "size"),
        )
        .sort_values("month")
    )
    monthly["aov"] = monthly["revenue"] / monthly["orders"].replace(0, float("nan"))
    return monthly


def aggregate_trend(
    df: pd.DataFrame,
    granularity: str,
    start_date: pd.Timestamp,
    end_date: pd.Timestamp,
) -> pd.DataFrame:
    """Aggregate revenue into daily, weekly (Monday start), or monthly buckets.

    Partial weeks and months at the edges of the selected range are omitted when
    at least one complete period exists, so buckets stay comparable.
    """
    if granularity == "Daily":
        bucket = df["date"].dt.normalize()
    elif granularity == "Weekly":
        bucket = df["date"].dt.to_period("W-SUN").dt.start_time
    else:
        bucket = df["date"].dt.to_period("M").dt.to_timestamp()

    grouped = (
        df.assign(period=bucket)
        .groupby("period", as_index=False)["revenue"]
        .sum()
        .sort_values("period")
        .rename(columns={"period": "date"})
    )

    if granularity == "Weekly":
        period_end = grouped["date"] + pd.Timedelta(days=6)
        complete = grouped[(grouped["date"] >= start_date) & (period_end <= end_date)]
        if not complete.empty:
            grouped = complete
    elif granularity == "Monthly":
        period_end = grouped["date"] + pd.to_timedelta(
            grouped["date"].dt.days_in_month - 1, unit="D"
        )
        complete = grouped[(grouped["date"] >= start_date) & (period_end <= end_date)]
        if not complete.empty:
            grouped = complete

    return grouped.reset_index(drop=True)


def aggregate_breakdown(df: pd.DataFrame, dimension: str) -> pd.DataFrame:
    """Aggregate revenue by one dimension, highest first."""
    return (
        df.groupby(dimension, as_index=False)["revenue"]
        .sum()
        .sort_values(["revenue", dimension], ascending=[False, True])
        .reset_index(drop=True)
    )


# =============================================================================
# Chart specs and alt text
# =============================================================================


def trend_chart_spec(data: pd.DataFrame, granularity: str) -> dict[str, Any]:
    """Build the ECharts option for revenue over time."""
    return {
        "dataset": {"source": data},
        "grid": {
            "left": 12,
            "right": 24,
            "top": 24,
            "bottom": 64,
            "containLabel": True,
        },
        "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
        "xAxis": {"type": "time", "axisLabel": {"hideOverlap": True}},
        "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
        "dataZoom": [
            {"type": "inside"},
            {"type": "slider", "height": 16, "bottom": 12},
        ],
        "series": [
            {
                "type": "line",
                "name": "Revenue",
                "encode": {"x": "date", "y": "revenue"},
                "showSymbol": granularity == "Monthly",
                "symbolSize": 6,
                "lineStyle": {"width": 2},
                "areaStyle": {"opacity": 0.12},
            }
        ],
    }


def trend_alt(data: pd.DataFrame, granularity: str) -> str:
    """Summarize the trend chart for its accessible name."""
    if data.empty:
        return "Revenue over time: no data for the selected filters."

    first = data.iloc[0]
    last = data.iloc[-1]
    peak = data.loc[data["revenue"].idxmax()]
    first_date = to_timestamp(first["date"])
    last_date = to_timestamp(last["date"])
    peak_date = to_timestamp(peak["date"])

    if len(data) == 1:
        value = format_money(float(first["revenue"]))
        if granularity == "Daily":
            return f"Daily revenue on {format_date(first_date)}: {value}."
        if granularity == "Weekly":
            return f"Weekly revenue for the week of {format_date(first_date)}: {value}."
        return f"Monthly revenue for {first_date:%b %Y}: {value}."

    change = ""
    if float(first["revenue"]):
        pct = float(last["revenue"]) / float(first["revenue"]) - 1
        if abs(pct) < 0.005:
            change = ", roughly flat from the first to the last period"
        else:
            direction = "up" if pct > 0 else "down"
            change = f", {direction} {abs(pct):.0%} from the first to the last period"

    if granularity == "Daily":
        range_label = (
            f"Daily revenue from {format_date(first_date)} to {format_date(last_date)}"
        )
        peak_phrase = f"highest on {format_date(peak_date)}"
    elif granularity == "Weekly":
        range_label = (
            f"Weekly revenue from the week of {format_date(first_date)} to "
            f"the week of {format_date(last_date)}"
        )
        peak_phrase = f"highest in the week of {format_date(peak_date)}"
    else:
        range_label = f"Monthly revenue from {first_date:%b %Y} to {last_date:%b %Y}"
        peak_phrase = f"highest in {peak_date:%b %Y}"

    return (
        f"{range_label}{change}; {peak_phrase} at "
        f"{format_money(float(peak['revenue']))}."
    )


def breakdown_chart_spec(
    data: pd.DataFrame, dimension: str, *, share: bool
) -> dict[str, Any]:
    """Build a horizontal bar chart for a one-dimension breakdown."""
    total = float(data["revenue"].sum())
    value = data["revenue"] / total if share and total else data["revenue"]
    source = (
        data.assign(value=value)
        .sort_values("value", ascending=True)[[dimension, "value"]]
        .rename(columns={"value": "Revenue" if not share else "Share"})
    )
    value_column = "Share" if share else "Revenue"
    value_format = "percent" if share else "compact"

    return {
        "dataset": {"source": source},
        "grid": {
            "left": 8,
            "right": 64,
            "top": 8,
            "bottom": 8,
            "containLabel": True,
        },
        "tooltip": {
            "trigger": "axis",
            "axisPointer": {"type": "shadow"},
            "valueFormatter": "percent" if share else "dollar",
        },
        "xAxis": {
            "type": "value",
            "axisLabel": {"formatter": value_format},
            "splitLine": {"lineStyle": {"opacity": 0.2}},
        },
        "yAxis": {"type": "category"},
        "series": [
            {
                "type": "bar",
                "name": "Share" if share else "Revenue",
                "encode": {"x": value_column, "y": dimension},
                "barMaxWidth": 28,
                "label": {
                    "show": True,
                    "position": "right",
                    "formatter": value_format,
                },
            }
        ],
    }


def breakdown_alt(data: pd.DataFrame, dimension: str, name: str, *, share: bool) -> str:
    """Summarize a breakdown chart for its accessible name."""
    if data.empty:
        return f"Revenue by {name}: no data for the selected filters."

    if len(data) == 1:
        only = data.iloc[0]
        if share:
            return (
                f"Revenue share by {name}: {only[dimension]} accounts for "
                "100% of revenue."
            )
        return (
            f"Revenue by {name}: {only[dimension]} accounts for all "
            f"{format_money(float(only['revenue']))}."
        )

    top = data.iloc[0]
    bottom = data.iloc[-1]
    total = float(data["revenue"].sum())
    if share and total:
        top_share = float(top["revenue"]) / total
        bottom_share = float(bottom["revenue"]) / total
        return (
            f"Revenue share by {name}: {top[dimension]} leads with "
            f"{top_share:.0%}; {bottom[dimension]} is lowest at {bottom_share:.0%}."
        )
    return (
        f"Revenue by {name}: {top[dimension]} leads with "
        f"{format_money(float(top['revenue']))}; {bottom[dimension]} is lowest at "
        f"{format_money(float(bottom['revenue']))}."
    )


def render_kpi(
    label: str,
    value: str,
    delta: str | None,
    spark: pd.Series,
    chart_type: Literal["line", "bar", "area"],
    icon: str,
    help_text: str,
) -> None:
    """Render one bordered KPI card with a sparkline."""
    st.metric(
        label,
        value,
        delta,
        delta_description="vs. previous period" if delta is not None else None,
        help=help_text,
        icon=icon,
        chart_data=spark.tolist() if len(spark) >= 2 else None,
        chart_type=chart_type,
        border=True,
        height=KPI_HEIGHT,
    )


# =============================================================================
# Load data and set up filter defaults
# =============================================================================

if not DATA_FILE.exists():
    st.error(
        f"Could not find {DATA_FILE.name}. Place it next to {Path(__file__).name}.",
        icon=":material/error:",
    )
    st.stop()

try:
    sales = load_sales(str(DATA_FILE))
except (OSError, ValueError, TypeError) as exc:
    st.error(f"Could not load {DATA_FILE.name}: {exc}", icon=":material/error:")
    st.stop()

if sales.empty:
    st.error(
        "sales.csv has no valid sales records to display.", icon=":material/error:"
    )
    st.stop()

MIN_DATE = to_timestamp(sales["date"].min()).normalize()
MAX_DATE = to_timestamp(sales["date"].max()).normalize()
ALL_REGIONS: list[str] = sorted(str(region) for region in sales["region"].unique())
ALL_CATEGORIES: list[str] = sorted(
    str(category) for category in sales["category"].unique()
)
DEFAULT_CUSTOM_DATES = (MIN_DATE.date(), MAX_DATE.date())


def reset_filters() -> None:
    """Restore the dashboard filters and card controls to their defaults."""
    st.session_state["period"] = "All"
    st.session_state["regions"] = []
    st.session_state["categories"] = []
    st.session_state["custom_dates"] = DEFAULT_CUSTOM_DATES
    st.session_state["granularity"] = "Monthly"
    st.session_state["region_view"] = "Revenue"
    st.session_state["category_view"] = "Revenue"


# =============================================================================
# Page header and filters
# =============================================================================

with st.container(
    horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"
):
    with st.container(gap=None):
        st.title("Sales explorer", icon=":material/insights:", anchor=False)
        summary = st.empty()
    st.button(
        "Reset",
        icon=":material/restart_alt:",
        type="tertiary",
        on_click=reset_filters,
        key="reset",
    )

with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
    period = st.segmented_control(
        "Period",
        PERIODS,
        default="All",
        required=True,
        key="period",
        bind="query-params",
        label_visibility="collapsed",
    )
    with st.popover("Filters", icon=":material/tune:", size="medium"):
        regions = st.pills(
            "Regions",
            ALL_REGIONS,
            selection_mode="multi",
            key="regions",
            help="Leave empty to include all regions.",
            bind="query-params",
        )
        categories = st.pills(
            "Product categories",
            ALL_CATEGORIES,
            selection_mode="multi",
            key="categories",
            help="Leave empty to include all product categories.",
            bind="query-params",
        )

if period == "Custom":
    with st.container(horizontal=True, vertical_alignment="bottom"):
        custom_dates = st.date_input(
            "Date range",
            value=DEFAULT_CUSTOM_DATES,
            min_value=MIN_DATE.date(),
            max_value=MAX_DATE.date(),
            key="custom_dates",
            help="Pick the first and last day to include.",
        )
else:
    custom_dates = None

selected_period = period or "All"
selected_regions = list(regions or [])
selected_categories = list(categories or [])

start_date, end_date = resolve_date_range(
    selected_period, custom_dates, MIN_DATE, MAX_DATE
)
filtered = filter_sales(
    sales, start_date, end_date, selected_regions, selected_categories
)

summary.caption(
    f"{format_date(start_date)} – {format_date(end_date)} · "
    f"{describe_filter(selected_regions, ALL_REGIONS, 'All regions')} · "
    f"{describe_filter(selected_categories, ALL_CATEGORIES, 'All categories')} · "
    f"{len(filtered):,} records"
)

if filtered.empty:
    st.warning("No sales match the selected filters.")
    st.stop()

# Compare with the immediately preceding period of equal length when the data
# covers it. All-time or short-history selections therefore show no delta.
period_days = (end_date - start_date).days + 1
prev_end = to_timestamp(start_date - pd.Timedelta(days=1))
prev_start = to_timestamp(prev_end - pd.Timedelta(days=period_days - 1))
previous = (
    filter_sales(sales, prev_start, prev_end, selected_regions, selected_categories)
    if prev_start >= MIN_DATE
    else None
)

current_kpis = summarize_kpis(filtered)
previous_kpis = (
    summarize_kpis(previous) if previous is not None and not previous.empty else None
)
sparkline = monthly_series(filtered)

# =============================================================================
# KPI row
# =============================================================================

with st.container(horizontal=True):
    render_kpi(
        "Revenue",
        format_money(current_kpis["revenue"]),
        pct_delta(
            current_kpis["revenue"],
            previous_kpis["revenue"] if previous_kpis else None,
        ),
        sparkline["revenue"],
        "area",
        ":material/payments:",
        f"Total revenue for the selected filters "
        f"(${current_kpis['revenue']:,.2f}). Delta compares with the preceding "
        "period of equal length when available.",
    )
    render_kpi(
        "Units sold",
        f"{current_kpis['units']:,.0f}",
        pct_delta(
            current_kpis["units"],
            previous_kpis["units"] if previous_kpis else None,
        ),
        sparkline["units"],
        "bar",
        ":material/inventory_2:",
        f"Total units sold for the selected filters ({current_kpis['units']:,.0f}).",
    )
    render_kpi(
        "Orders",
        f"{current_kpis['orders']:,.0f}",
        pct_delta(
            current_kpis["orders"],
            previous_kpis["orders"] if previous_kpis else None,
        ),
        sparkline["orders"],
        "bar",
        ":material/receipt_long:",
        f"Number of sales records in the selected filters "
        f"({current_kpis['orders']:,.0f}).",
    )
    render_kpi(
        "Avg order value",
        format_money(current_kpis["aov"], compact=False),
        pct_delta(
            current_kpis["aov"],
            previous_kpis["aov"] if previous_kpis else None,
        ),
        sparkline["aov"],
        "line",
        ":material/shopping_cart:",
        f"Revenue divided by orders (${current_kpis['aov']:,.2f}).",
    )

# =============================================================================
# Revenue over time
# =============================================================================

with st.card(
    "Revenue over time",
    icon=":material/trending_up:",
    caption="Total revenue per day, week, or month",
    help=(
        "Weekly and monthly totals include complete periods only when the "
        "selected range has them; shorter ranges fall back to partial periods."
    ),
) as card:
    granularity = (
        card.header_extras.segmented_control(
            "Granularity",
            GRANULARITIES,
            default="Monthly",
            required=True,
            key="granularity",
            label_visibility="collapsed",
        )
        or "Monthly"
    )
    trend = aggregate_trend(filtered, granularity, start_date, end_date)
    st.echarts_chart(
        trend_chart_spec(trend, granularity),
        height=CHART_HEIGHT,
        alt=trend_alt(trend, granularity),
        key="revenue_trend",
    )

# =============================================================================
# Breakdowns by region and product category
# =============================================================================

left, right = st.columns(2, gap="medium")

with left.card(
    "Revenue by region",
    icon=":material/public:",
    caption="Revenue (USD) per region in the selected period",
) as card:
    region_view = card.header_extras.segmented_control(
        "Region view",
        VIEWS,
        default="Revenue",
        required=True,
        key="region_view",
        label_visibility="collapsed",
    )
    region_share = region_view == "Share"
    region_data = aggregate_breakdown(filtered, "region")
    st.echarts_chart(
        breakdown_chart_spec(region_data, "region", share=region_share),
        height=BREAKDOWN_HEIGHT,
        alt=breakdown_alt(region_data, "region", "region", share=region_share),
        key="region_breakdown",
    )

with right.card(
    "Revenue by product category",
    icon=":material/category:",
    caption="Revenue (USD) per product category in the selected period",
) as card:
    category_view = card.header_extras.segmented_control(
        "Category view",
        VIEWS,
        default="Revenue",
        required=True,
        key="category_view",
        label_visibility="collapsed",
    )
    category_share = category_view == "Share"
    category_data = aggregate_breakdown(filtered, "category")
    st.echarts_chart(
        breakdown_chart_spec(category_data, "category", share=category_share),
        height=BREAKDOWN_HEIGHT,
        alt=breakdown_alt(
            category_data, "category", "product category", share=category_share
        ),
        key="category_breakdown",
    )

# =============================================================================
# Region by category detail table
# =============================================================================

category_order = (
    filtered.groupby("category")["revenue"]
    .sum()
    .sort_values(ascending=False)
    .index.tolist()
)
region_order = (
    filtered.groupby("region")["revenue"]
    .sum()
    .sort_values(ascending=False)
    .index.tolist()
)
pivot = filtered.pivot_table(
    index="region",
    columns="category",
    values="revenue",
    aggfunc="sum",
    fill_value=0,
)
pivot = pivot.reindex(index=region_order, columns=category_order, fill_value=0)
pivot["Total"] = pivot.sum(axis=1)
pivot = pivot.reset_index()

money_columns = [*category_order, "Total"]
column_config: dict[str, Any] = {
    "region": st.column_config.TextColumn("Region"),
    **{
        column: st.column_config.NumberColumn(column, format="$%,.0f")
        for column in money_columns
    },
}

with st.card(
    "Revenue by region and category",
    icon=":material/table_chart:",
    caption="Revenue (USD) for the selected filters; click a header to sort",
) as card:
    card.header_extras.download_button(
        "Export",
        data=lambda: filtered.to_csv(index=False).encode("utf-8"),
        file_name="sales_filtered.csv",
        mime="text/csv",
        icon=":material/download:",
        type="tertiary",
        help="Download the filtered sales records as CSV.",
        on_click="ignore",
        key="export_csv",
    )
    st.dataframe(
        pivot,
        column_config=column_config,
        hide_index=True,
        alt="Revenue by region and product category for the selected filters",
    )
