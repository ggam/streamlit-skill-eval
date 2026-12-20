"""Sales explorer: an interactive Streamlit dashboard for sales.csv.

Shows headline KPIs, revenue over time, and revenue breakdowns by region and
product category. The sidebar filters are synced to the URL so a view can be
shared.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Sales explorer",
    page_icon=":material/insights:",
    layout="wide",
)

DATA_PATH = Path(__file__).resolve().parent / "sales.csv"
GRANULARITIES = ["Daily", "Weekly", "Monthly"]
CHART_VIEWS = ["Chart", "Table"]
MIX_VIEWS = ["Stacked", "Share", "Table"]
CHART_HEIGHT = 350
BREAKDOWN_HEIGHT = 280
KPI_HEIGHT = 180


# =============================================================================
# Data loading and aggregation
# =============================================================================


@st.cache_data(ttl="1h")
def load_sales(path: str) -> pd.DataFrame:
    """Load the sales CSV and parse its date column."""
    sales = pd.read_csv(path)
    required = {"date", "region", "category", "units", "revenue"}
    missing = required.difference(sales.columns)
    if missing:
        raise ValueError(
            f"sales.csv is missing required columns: {', '.join(sorted(missing))}"
        )
    sales["date"] = pd.to_datetime(sales["date"]).dt.normalize()
    return sales.sort_values("date").reset_index(drop=True)


def _as_date(value: object) -> date:
    """Coerce a date-like value from a widget or dataframe to a plain date."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def money(value: float) -> str:
    """Format a dollar amount compactly, for example ``$4.82M`` or ``$812K``."""
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1_000_000:
        return f"{sign}${value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"{sign}${value / 1_000:.0f}K"
    return f"{sign}${value:,.0f}"


def summarize(df: pd.DataFrame) -> dict[str, float]:
    """Headline totals for the filtered sales records."""
    revenue = float(df["revenue"].sum())
    units = int(df["units"].sum())
    return {
        "revenue": revenue,
        "units": units,
        "avg_revenue_per_unit": revenue / units if units else 0.0,
        "transactions": len(df),
    }


def pct_change(current: float, previous: float) -> str | None:
    """Format the change from ``previous`` to ``current``, or None if undefined."""
    if previous <= 0:
        return None
    return f"{current / previous - 1:+.1%}"


def prior_period_label(days: int) -> str:
    """Describe the comparison window used for KPI deltas."""
    return "vs. prior day" if days == 1 else f"vs. prior {days} days"


def _bucket_start(dates: pd.Series, granularity: str) -> pd.Series:
    """Map each date to the start of its day, week, or month."""
    if granularity == "Daily":
        return dates.dt.normalize()
    if granularity == "Weekly":
        return dates.dt.to_period("W-SUN").dt.start_time
    return dates.dt.to_period("M").dt.start_time


def _bucket_range(start: date, end: date, granularity: str) -> pd.DatetimeIndex:
    """Every bucket start between ``start`` and ``end``, including empty ones."""
    start_ts = pd.Timestamp(start)
    end_ts = pd.Timestamp(end)
    if granularity == "Daily":
        return pd.date_range(start_ts, end_ts, freq="D")
    if granularity == "Weekly":
        week_start = start_ts - pd.Timedelta(days=start_ts.weekday())
        return pd.date_range(week_start, end_ts, freq="W-MON")
    return pd.date_range(start_ts.replace(day=1), end_ts, freq="MS")


def build_trend(
    df: pd.DataFrame, start: date, end: date, granularity: str
) -> pd.DataFrame:
    """Aggregate revenue, units, and transactions per period, filling empty buckets."""
    grouped = (
        df.assign(period=_bucket_start(df["date"], granularity))
        .groupby("period", as_index=False)
        .agg(
            revenue=("revenue", "sum"),
            units=("units", "sum"),
            transactions=("revenue", "size"),
        )
    )
    buckets = _bucket_range(start, end, granularity)
    trend = (
        grouped.set_index("period")
        .reindex(buckets, fill_value=0)
        .rename_axis("period")
        .reset_index()
    )
    trend["units"] = trend["units"].astype(int)
    trend["transactions"] = trend["transactions"].astype(int)
    return trend


def sparkline_trend(df: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    """Build a bucketed trend sized for KPI sparklines."""
    span_days = (end - start).days + 1
    if span_days <= 62:
        granularity = "Daily"
    elif span_days <= 400:
        granularity = "Weekly"
    else:
        granularity = "Monthly"
    trend = build_trend(df, start, end, granularity)
    trend["avg_revenue_per_unit"] = trend["revenue"] / trend["units"].where(
        trend["units"] > 0
    )
    return trend


def summarize_by(df: pd.DataFrame, dimension: str) -> pd.DataFrame:
    """Total revenue, units, average price, and share by one dimension."""
    summary = (
        df.groupby(dimension, as_index=False)
        .agg(revenue=("revenue", "sum"), units=("units", "sum"))
        .sort_values("revenue", ascending=False)
        .reset_index(drop=True)
    )
    summary["avg_revenue_per_unit"] = summary["revenue"] / summary["units"].where(
        summary["units"] > 0
    )
    total = summary["revenue"].sum()
    summary["share"] = summary["revenue"] / total if total else 0.0
    summary["revenue_text"] = summary["revenue"].map(money)
    summary["share_text"] = summary["share"].map(lambda share: f"{share:.1%} of total")
    return summary


def granularity_unit(granularity: str) -> str:
    """Singular noun for one bucket of the chosen granularity."""
    return {"Daily": "day", "Weekly": "week", "Monthly": "month"}[granularity]


def period_label(period: pd.Timestamp, granularity: str) -> str:
    """Readable label for one bucket start."""
    if granularity == "Daily":
        return f"{period:%b %d, %Y}"
    if granularity == "Weekly":
        return f"Week of {period:%b %d, %Y}"
    return f"{period:%b %Y}"


# =============================================================================
# Accessible descriptions for the charts
# =============================================================================


def describe_trend(trend: pd.DataFrame, granularity: str) -> str:
    """Summarize the plotted revenue trend for the chart's ``alt`` text."""
    peak = trend.loc[trend["revenue"].idxmax()]
    latest = trend["revenue"].iloc[-1]
    first = period_label(trend["period"].iloc[0], granularity)
    last = period_label(trend["period"].iloc[-1], granularity)
    return (
        f"{granularity} revenue from {first} to {last}: "
        f"peak {money(peak['revenue'])} "
        f"({period_label(peak['period'], granularity)}), latest {money(latest)}."
    )


def describe_breakdown(summary: pd.DataFrame, dimension: str) -> str:
    """Summarize a region or category ranking for its chart's ``alt`` text."""
    top = summary.iloc[0]
    dimension_name = "product category" if dimension == "category" else dimension
    if len(summary) == 1:
        return (
            f"Revenue by {dimension_name}: {top[dimension]} is the only "
            f"{dimension_name} shown, with {money(top['revenue'])}."
        )
    return (
        f"Revenue by {dimension_name}: {top[dimension]} leads with "
        f"{money(top['revenue'])} ({top['share']:.0%} of total)."
    )


def describe_mix(cross: pd.DataFrame, *, share: bool) -> str:
    """Summarize the region-by-category mix for its chart's ``alt`` text."""
    region_totals = cross.sum(axis=1).sort_values(ascending=False)
    category_totals = cross.sum(axis=0).sort_values(ascending=False)
    top_region = str(region_totals.index[0])
    top_category = str(category_totals.index[0])
    overall = float(category_totals.sum())
    region_phrase = (
        f"{top_region} is the only region shown"
        if len(region_totals) == 1
        else f"{top_region} is the largest region"
    )
    if share:
        category_share = category_totals.iloc[0] / overall if overall else 0.0
        return (
            "Each region's revenue mix by product category. "
            f"{top_category} is the largest category overall at "
            f"{category_share:.0%} of revenue; {region_phrase}."
        )
    return (
        "Revenue by region stacked by product category. "
        f"{top_region} leads with {money(region_totals.iloc[0])}; "
        f"{top_category} is the largest category overall."
    )


# =============================================================================
# ECharts option builders
# =============================================================================


def trend_option(trend: pd.DataFrame) -> dict[str, Any]:
    """Line and area chart of revenue over time, with a zoom slider when dense."""
    source = trend[["period", "revenue"]].copy()
    many_points = len(source) > 14
    option: dict[str, Any] = {
        "dataset": {"source": source},
        "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
        "grid": {
            "left": 8,
            "right": 16,
            "top": 16,
            "bottom": 56 if many_points else 8,
            "containLabel": True,
        },
        "xAxis": {"type": "time", "axisTick": {"show": False}},
        "yAxis": {
            "type": "value",
            "axisLabel": {"formatter": "compact"},
            "splitLine": {"lineStyle": {"opacity": 0.6}},
        },
        "series": [
            {
                "type": "line",
                "name": "Revenue",
                "encode": {"x": "period", "y": "revenue"},
                "showSymbol": len(source) <= 20,
                "symbolSize": 6,
                "smooth": 0.25,
                "lineStyle": {"width": 2},
                "areaStyle": {"opacity": 0.12},
            }
        ],
    }
    if many_points:
        option["dataZoom"] = [
            {"type": "inside"},
            {"type": "slider", "bottom": 8, "height": 24},
        ]
    return option


def breakdown_option(summary: pd.DataFrame, dimension: str) -> dict[str, Any]:
    """Horizontal bars sorted from largest to smallest, with value labels."""
    source = summary.sort_values("revenue", ascending=True)
    tooltip = f"{{@{dimension}}}: {{@revenue_text}} ({{@share_text}})"
    return {
        "dataset": {
            "source": source[
                [dimension, "revenue", "revenue_text", "share_text"]
            ].reset_index(drop=True)
        },
        "tooltip": {"trigger": "item", "formatter": tooltip},
        "grid": {"left": 8, "right": 64, "top": 8, "bottom": 8, "containLabel": True},
        "xAxis": {
            "type": "value",
            "axisLabel": {"formatter": "compact"},
            "splitLine": {"lineStyle": {"opacity": 0.6}},
        },
        "yAxis": {"type": "category", "axisTick": {"show": False}},
        "series": [
            {
                "type": "bar",
                "name": "Revenue",
                "encode": {"x": "revenue", "y": dimension},
                "barMaxWidth": 28,
                "label": {
                    "show": True,
                    "position": "right",
                    "formatter": "{@revenue_text}",
                    "fontSize": 11,
                },
            }
        ],
    }


def mix_option(
    cross: pd.DataFrame, categories: list[str], *, share: bool
) -> dict[str, Any]:
    """Stacked bars by region, one series per category, optionally as shares."""
    values = cross[categories].astype(float)
    if share:
        values = values.div(values.sum(axis=1).replace(0, 1), axis=0)
    source = values.reset_index()
    source.columns.name = None

    y_axis: dict[str, Any] = {
        "type": "value",
        "axisLabel": {"formatter": "percent" if share else "compact"},
        "splitLine": {"lineStyle": {"opacity": 0.6}},
    }
    if share:
        y_axis["max"] = 1

    return {
        "dataset": {"source": source},
        "legend": {
            "top": 0,
            "left": 0,
            "icon": "roundRect",
            "itemWidth": 10,
            "itemHeight": 10,
        },
        "tooltip": {
            "trigger": "axis",
            "axisPointer": {"type": "shadow"},
            "valueFormatter": "percent" if share else "dollar",
        },
        "grid": {"left": 8, "right": 16, "top": 40, "bottom": 8, "containLabel": True},
        "xAxis": {"type": "category", "axisTick": {"show": False}},
        "yAxis": y_axis,
        "series": [
            {
                "type": "bar",
                "name": category,
                "stack": "revenue",
                "encode": {"x": "region", "y": category},
                "emphasis": {"focus": "series"},
            }
            for category in categories
        ],
    }


# =============================================================================
# Page: data and filters
# =============================================================================

if not DATA_PATH.exists():
    st.error(
        f"Could not find {DATA_PATH.name}. Place sales.csv next to streamlit_app.py.",
        icon=":material/error:",
    )
    st.stop()

sales = load_sales(str(DATA_PATH))
if sales.empty:
    st.error("sales.csv has no rows to explore.", icon=":material/error:")
    st.stop()

REGIONS = sorted(sales["region"].unique().tolist())
CATEGORIES = sorted(sales["category"].unique().tolist())
DATA_MIN = _as_date(sales["date"].min())
DATA_MAX = _as_date(sales["date"].max())


def reset_filters() -> None:
    """Restore the sidebar filters to the full dataset."""
    # Assigning a bound widget's key in a callback also resets its URL parameter.
    st.session_state["date_range"] = (DATA_MIN, DATA_MAX)
    st.session_state["regions"] = REGIONS
    st.session_state["categories"] = CATEGORIES


with st.sidebar:
    st.header("Filters", anchor=False)
    date_range = st.date_input(
        "Date range",
        value=(DATA_MIN, DATA_MAX),
        min_value=DATA_MIN,
        max_value=DATA_MAX,
        format="YYYY-MM-DD",
        key="date_range",
        bind="query-params",
        help=(
            "Choose a start and end date. KPI deltas compare with the equal-length "
            "period just before this range, when data is available."
        ),
    )
    regions = st.pills(
        "Regions",
        REGIONS,
        selection_mode="multi",
        default=REGIONS,
        key="regions",
        bind="query-params",
        help="Leave empty to include every region.",
    )
    categories = st.pills(
        "Categories",
        CATEGORIES,
        selection_mode="multi",
        default=CATEGORIES,
        key="categories",
        bind="query-params",
        help="Leave empty to include every product category.",
    )
    st.button(
        "Reset filters",
        icon=":material/restart_alt:",
        width="stretch",
        key="reset_filters",
        on_click=reset_filters,
    )
    st.caption(
        f"Source: sales.csv · {len(sales):,} records · "
        f"{DATA_MIN:%b %Y} – {DATA_MAX:%b %Y}"
    )

# Normalize the date range: a date_input range can be empty or briefly hold one date.
if not date_range:
    start_raw, end_raw = DATA_MIN, DATA_MAX
elif isinstance(date_range, (tuple, list)):
    start_raw, end_raw = date_range[0], date_range[-1]
else:
    start_raw = end_raw = date_range
start_date = _as_date(start_raw)
end_date = _as_date(end_raw)
if start_date > end_date:
    start_date, end_date = end_date, start_date

active_regions = list(regions) if regions else REGIONS
active_categories = list(categories) if categories else CATEGORIES

in_regions = sales["region"].isin(active_regions)
in_categories = sales["category"].isin(active_categories)
start_ts = pd.Timestamp(start_date)
end_ts = pd.Timestamp(end_date)
filtered = sales.loc[
    in_regions & in_categories & sales["date"].between(start_ts, end_ts)
]


# =============================================================================
# Page header
# =============================================================================


def selection_text(selected: list[str], all_values: list[str], noun: str) -> str:
    """Summarize an active filter for the caption under the page title."""
    if set(selected) == set(all_values):
        return f"All {noun}"
    return ", ".join(selected)


st.title("Sales explorer", icon=":material/insights:", anchor=False)
st.caption(
    f"{start_date:%b %d, %Y} – {end_date:%b %d, %Y} · "
    f"{selection_text(active_regions, REGIONS, 'regions')} · "
    f"{selection_text(active_categories, CATEGORIES, 'categories')}"
)

if filtered.empty:
    st.warning(
        "No sales match the current filters. Widen the date range or select "
        "more regions and categories.",
        icon=":material/filter_alt_off:",
    )
    st.stop()


# =============================================================================
# Headline KPIs
# =============================================================================

current = summarize(filtered)
span_days = (end_date - start_date).days + 1
prior_end = start_ts - pd.Timedelta(days=1)
prior_start = prior_end - pd.Timedelta(days=span_days - 1)
prior: dict[str, float] | None = None
if sales["date"].min() <= prior_start and sales["date"].max() >= prior_end:
    prior_rows = sales.loc[
        in_regions & in_categories & sales["date"].between(prior_start, prior_end)
    ]
    if not prior_rows.empty:
        prior = summarize(prior_rows)

spark = sparkline_trend(filtered, start_date, end_date)
sparklines: dict[str, list[Any]] = {
    "revenue": spark["revenue"].tolist(),
    "units": spark["units"].tolist(),
    "avg_revenue_per_unit": spark["avg_revenue_per_unit"].dropna().tolist(),
    "transactions": spark["transactions"].tolist(),
}

KPIS = [
    (
        "Total revenue",
        "revenue",
        "dollar",
        "Sum of revenue for the selected filters.",
    ),
    (
        "Units sold",
        "units",
        "%,d",
        "Total units sold across the matching sales records.",
    ),
    (
        "Avg revenue per unit",
        "avg_revenue_per_unit",
        "dollar",
        "Total revenue divided by total units sold.",
    ),
    (
        "Transactions",
        "transactions",
        "%,d",
        "Number of matching sales records in sales.csv.",
    ),
]

with st.container(horizontal=True):
    for label, key, number_format, help_text in KPIS:
        values = sparklines[key]
        st.metric(
            label,
            current[key],
            pct_change(current[key], prior[key]) if prior is not None else None,
            format=number_format,
            delta_description=(
                prior_period_label(span_days) if prior is not None else None
            ),
            chart_data=values if len(values) > 1 else None,
            chart_type="line",
            help=help_text,
            border=True,
            height=KPI_HEIGHT,
        )


# =============================================================================
# Revenue over time
# =============================================================================

with st.card(
    "Revenue over time",
    icon=":material/show_chart:",
    caption="Daily, weekly, or monthly totals",
    help="Revenue for the selected filters, grouped by the chosen period.",
) as card:
    granularity = card.header_extras.segmented_control(
        "Granularity",
        GRANULARITIES,
        default="Monthly",
        required=True,
        key="granularity",
        label_visibility="collapsed",
    )
    trend_view = card.header_extras.segmented_control(
        "View",
        CHART_VIEWS,
        default="Chart",
        required=True,
        key="trend_view",
        label_visibility="collapsed",
    )
    granularity = granularity or "Monthly"
    trend = build_trend(filtered, start_date, end_date, granularity)
    if trend_view == "Table":
        trend_table = pd.DataFrame(
            {
                "Period": trend["period"].map(
                    lambda period: period_label(period, granularity)
                ),
                "Revenue": trend["revenue"],
                "Units": trend["units"],
                "Transactions": trend["transactions"],
            }
        )
        st.dataframe(
            trend_table,
            hide_index=True,
            height=CHART_HEIGHT,
            column_config={
                "Revenue": st.column_config.NumberColumn("Revenue", format="$%,.0f"),
                "Units": st.column_config.NumberColumn("Units", format="%,d"),
                "Transactions": st.column_config.NumberColumn(
                    "Transactions", format="%,d"
                ),
            },
            alt=(
                f"Revenue, units, and transactions per "
                f"{granularity_unit(granularity)} for the selected filters"
            ),
        )
    else:
        st.echarts_chart(
            trend_option(trend),
            height=CHART_HEIGHT,
            alt=describe_trend(trend, granularity),
        )


# =============================================================================
# Breakdowns by region and product category
# =============================================================================

with st.grid(2):
    for dimension, title, icon, key in [
        ("region", "Revenue by region", ":material/public:", "region_view"),
        (
            "category",
            "Revenue by product category",
            ":material/category:",
            "category_view",
        ),
    ]:
        summary = summarize_by(filtered, dimension)
        with st.card(
            title,
            icon=icon,
            caption="Total revenue and share of total",
        ) as card:
            view = card.header_extras.segmented_control(
                "View",
                CHART_VIEWS,
                default="Chart",
                required=True,
                key=key,
                label_visibility="collapsed",
            )
            if view == "Table":
                dimension_label = dimension.capitalize()
                breakdown_table = pd.DataFrame(
                    {
                        dimension_label: summary[dimension],
                        "Revenue": summary["revenue"],
                        "Units": summary["units"],
                        "Avg revenue per unit": summary["avg_revenue_per_unit"],
                        "Share": summary["share"],
                    }
                )
                st.dataframe(
                    breakdown_table,
                    hide_index=True,
                    height=BREAKDOWN_HEIGHT,
                    column_config={
                        "Revenue": st.column_config.NumberColumn(
                            "Revenue", format="$%,.0f"
                        ),
                        "Units": st.column_config.NumberColumn("Units", format="%,d"),
                        "Avg revenue per unit": st.column_config.NumberColumn(
                            "Avg revenue per unit", format="$%,.2f"
                        ),
                        "Share": st.column_config.NumberColumn(
                            "Share", format="percent"
                        ),
                    },
                    alt=(
                        f"Revenue, units, average revenue per unit, and share "
                        f"of revenue by "
                        f"{'product category' if dimension == 'category' else dimension}"
                    ),
                )
            else:
                st.echarts_chart(
                    breakdown_option(summary, dimension),
                    height=BREAKDOWN_HEIGHT,
                    alt=describe_breakdown(summary, dimension),
                )


# =============================================================================
# Category mix within each region
# =============================================================================

present_regions = [
    region for region in REGIONS if region in filtered["region"].unique()
]
present_categories = [
    category for category in CATEGORIES if category in filtered["category"].unique()
]
cross = filtered.pivot_table(
    index="region",
    columns="category",
    values="revenue",
    aggfunc="sum",
    fill_value=0.0,
)
cross = cross.reindex(index=present_regions, columns=present_categories, fill_value=0.0)
cross = cross.loc[cross.sum(axis=1).sort_values(ascending=False).index]
cross.index.name = "region"
cross.columns.name = None

with st.card(
    "Category mix by region",
    icon=":material/stacked_bar_chart:",
    caption="Revenue by product category within each region",
    help=(
        "Compare each region's category composition in absolute revenue, as a "
        "100% share, or as a table."
    ),
) as card:
    mix_view = card.header_extras.segmented_control(
        "View",
        MIX_VIEWS,
        default="Stacked",
        required=True,
        key="mix_view",
        label_visibility="collapsed",
    )
    if mix_view == "Table":
        matrix = cross.copy()
        matrix["Total"] = matrix.sum(axis=1)
        mix_table = matrix.reset_index().rename(columns={"region": "Region"})
        column_config: dict[str, Any] = {
            category: st.column_config.NumberColumn(category, format="$%,.0f")
            for category in present_categories
        }
        column_config["Total"] = st.column_config.NumberColumn("Total", format="$%,.0f")
        st.dataframe(
            mix_table,
            hide_index=True,
            height=CHART_HEIGHT,
            column_config=column_config,
            alt="Revenue by region and product category for the selected filters",
        )
    else:
        is_share = mix_view == "Share"
        st.echarts_chart(
            mix_option(cross, present_categories, share=is_share),
            height=CHART_HEIGHT,
            alt=describe_mix(cross, share=is_share),
        )


# =============================================================================
# Raw filtered records
# =============================================================================

with st.expander(
    f"Filtered transactions ({len(filtered):,})",
    icon=":material/table_rows:",
):
    raw = (
        filtered.sort_values("date", ascending=False)
        .rename(
            columns={
                "date": "Date",
                "region": "Region",
                "category": "Category",
                "units": "Units",
                "revenue": "Revenue",
            }
        )
        .reset_index(drop=True)
    )
    st.dataframe(
        raw,
        hide_index=True,
        height=320,
        column_config={
            "Date": st.column_config.DateColumn("Date", format="YYYY-MM-DD"),
            "Units": st.column_config.NumberColumn("Units", format="%,d"),
            "Revenue": st.column_config.NumberColumn("Revenue", format="$%,.2f"),
        },
        alt="Sales records matching the selected date range, regions, and categories",
    )
    st.download_button(
        "Download filtered CSV",
        data=filtered.to_csv(index=False).encode("utf-8"),
        file_name="sales_filtered.csv",
        mime="text/csv",
        icon=":material/download:",
    )
