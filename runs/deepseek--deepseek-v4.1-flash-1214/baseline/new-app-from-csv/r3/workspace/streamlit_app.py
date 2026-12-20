"""Sales explorer dashboard.

Explore ``sales.csv`` with headline KPIs, a revenue-over-time chart, and
breakdowns by region and product category. Filters are synced to the URL so a
view can be shared.
"""

from __future__ import annotations

import calendar
from pathlib import Path
from typing import Any, cast

import pandas as pd
import streamlit as st

DATA_PATH = Path(__file__).resolve().parent / "sales.csv"

PERIOD_OPTIONS = ["3M", "6M", "YTD", "All"]
PERIOD_LABELS = {
    "3M": "Last 3 months",
    "6M": "Last 6 months",
    "YTD": "Year to date",
    "All": "All time",
}
PRIOR_LABELS = {
    "3M": "vs. prior 3 months",
    "6M": "vs. prior 6 months",
    "YTD": "vs. prior year to date",
}
GRANULARITIES = ["Day", "Week", "Month"]
VIEWS = {
    "chart": ":material/show_chart: Chart",
    "table": ":material/table: Table",
}
KPI_HEIGHT = 184
TREND_HEIGHT = 350
BREAKDOWN_HEIGHT = 260

st.set_page_config(
    page_title="Sales explorer",
    page_icon=":material/insights:",
    layout="wide",
)


@st.cache_data(ttl="1h", show_spinner="Loading sales data...")
def load_sales(path: str) -> pd.DataFrame:
    """Load and validate the sales CSV."""
    df = pd.read_csv(path, parse_dates=["date"])
    required = {"date", "region", "category", "units", "revenue"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"sales.csv is missing columns: {', '.join(sorted(missing))}")
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    return df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)


def format_currency(value: float) -> str:
    """Compact currency for KPI values."""
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    if abs(value) >= 1_000:
        return f"${value / 1_000:.1f}K"
    return f"${value:,.0f}"


def month_start(ts: pd.Timestamp, months_back: int) -> pd.Timestamp:
    """Return the first day of the month ``months_back`` months before ``ts``."""
    month_index = ts.year * 12 + (ts.month - 1) - months_back
    return cast(
        pd.Timestamp,
        pd.Timestamp(year=month_index // 12, month=month_index % 12 + 1, day=1),
    )


def same_day_prior_year(ts: pd.Timestamp) -> pd.Timestamp:
    """Return the same month and day one year earlier, clamping Feb 29."""
    year = ts.year - 1
    day = min(ts.day, calendar.monthrange(year, ts.month)[1])
    return cast(pd.Timestamp, pd.Timestamp(year=year, month=ts.month, day=day))


def period_window(
    period: str, max_date: pd.Timestamp, min_date: pd.Timestamp
) -> tuple[pd.Timestamp, pd.Timestamp, pd.Timestamp | None, pd.Timestamp | None]:
    """Return the selected date window and the matching prior window, if any.

    Month-based periods align to calendar months so each month is complete.
    """
    if period == "All":
        return min_date, max_date, None, None

    if period == "YTD":
        start = cast(pd.Timestamp, pd.Timestamp(year=max_date.year, month=1, day=1))
        prior_start = cast(
            pd.Timestamp, pd.Timestamp(year=max_date.year - 1, month=1, day=1)
        )
        prior_end = same_day_prior_year(max_date)
        return start, max_date, prior_start, prior_end

    months = 3 if period == "3M" else 6
    start = month_start(max_date, months - 1)
    prior_end = cast(pd.Timestamp, start - pd.Timedelta(days=1))
    prior_start = month_start(prior_end, months - 1)
    return start, max_date, prior_start, prior_end


def change_delta(current: float, previous: float | None) -> str | None:
    """Percent change from ``previous`` to ``current``, or None if unavailable."""
    if previous is None or pd.isna(previous) or previous == 0:
        return None
    return f"{current / previous - 1:+.1%}"


def weekly_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Weekly totals and averages used for KPI sparklines."""
    weekly = (
        df.set_index("date")
        .resample("W")
        .agg(
            revenue=("revenue", "sum"),
            units=("units", "sum"),
            records=("revenue", "size"),
        )
    )
    weekly["avg_unit"] = weekly["revenue"] / weekly["units"].replace(0, pd.NA)
    weekly["avg_record"] = weekly["revenue"] / weekly["records"].replace(0, pd.NA)
    return weekly.fillna(0)


def revenue_trend(df: pd.DataFrame, granularity: str) -> pd.DataFrame:
    """Aggregate revenue by day, week (starting Monday), or calendar month."""
    freq = {"Day": "D", "Week": "W-SUN", "Month": "MS"}[granularity]
    series = df.set_index("date")["revenue"].resample(freq).sum()
    trend = series.rename("revenue").reset_index()
    if granularity == "Week":
        trend["date"] = trend["date"] - pd.Timedelta(days=6)
    return trend


def trend_option(trend: pd.DataFrame) -> dict[str, Any]:
    """ECharts option for the revenue-over-time line chart."""
    return {
        "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
        "dataset": {"source": trend},
        "xAxis": {"type": "time"},
        "yAxis": {"type": "value"},
        "dataZoom": [{"type": "inside"}, {"type": "slider"}],
        "series": [
            {
                "type": "line",
                "name": "Revenue",
                "encode": {"x": "date", "y": "revenue"},
                "showSymbol": False,
                "areaStyle": {"opacity": 0.12},
            }
        ],
    }


def describe_trend(trend: pd.DataFrame, granularity: str) -> str:
    """Accessible summary of the revenue trend."""
    if trend.empty:
        return "Revenue over time: no data"
    first, last = trend["date"].iloc[0], trend["date"].iloc[-1]
    total = trend["revenue"].sum()
    if granularity == "Month":
        span = (
            f"Revenue by month for {first:%b %Y} through {last:%b %Y}, "
            f"totaling ${total:,.0f}"
        )
    elif granularity == "Week":
        span = (
            f"Revenue by week for weeks starting {first:%b %d, %Y} through "
            f"{last:%b %d, %Y}, totaling ${total:,.0f}"
        )
    else:
        span = (
            f"Revenue by day from {first:%b %d, %Y} through "
            f"{last:%b %d, %Y}, totaling ${total:,.0f}"
        )
    start_value = trend["revenue"].iloc[0]
    if len(trend) > 1 and start_value > 0:
        change = trend["revenue"].iloc[-1] / start_value - 1
        direction = "up" if change > 0.005 else "down" if change < -0.005 else "flat"
        if direction == "flat":
            return f"{span}, roughly flat from the first to last {granularity.lower()}"
        return (
            f"{span}, {direction} {abs(change):.1%} from the first to last "
            f"{granularity.lower()}"
        )
    return span


def breakdown_table(df: pd.DataFrame, dimension: str) -> pd.DataFrame:
    """Aggregate revenue, units, share, and average price for one dimension."""
    grouped = (
        df.groupby(dimension, as_index=False)
        .agg(revenue=("revenue", "sum"), units=("units", "sum"))
        .sort_values("revenue", ascending=False)
        .reset_index(drop=True)
    )
    total = grouped["revenue"].sum()
    grouped["share"] = grouped["revenue"] / total if total else 0.0
    grouped["avg_price"] = grouped["revenue"] / grouped["units"].replace(0, pd.NA)
    return grouped


def breakdown_option(table: pd.DataFrame, dimension: str) -> dict[str, Any]:
    """Horizontal bar chart option, largest bar at the top."""
    chart_df = table.sort_values("revenue", ascending=True)[[dimension, "revenue"]]
    return {
        "tooltip": {
            "trigger": "axis",
            "axisPointer": {"type": "shadow"},
            "valueFormatter": "dollar",
        },
        "dataset": {"source": chart_df},
        "xAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
        "yAxis": {"type": "category"},
        "series": [
            {
                "type": "bar",
                "name": "Revenue",
                "encode": {"x": "revenue", "y": dimension},
            }
        ],
    }


def describe_breakdown(table: pd.DataFrame, dimension: str) -> str:
    """Accessible summary of a regional or category breakdown."""
    if table.empty:
        return f"Revenue by {dimension}: no data"
    leader = table.iloc[0]
    total = table["revenue"].sum()
    return (
        f"Revenue by {dimension}: {leader[dimension]} leads with "
        f"${leader['revenue']:,.0f}, {leader['share']:.0%} of ${total:,.0f} total"
    )


def reset_filters() -> None:
    """Restore every filter and control to its default."""
    st.session_state.period = "6M"
    st.session_state.regions = []
    st.session_state.categories = []
    st.session_state.granularity = "Month"
    st.session_state.region_view = "chart"
    st.session_state.category_view = "chart"


try:
    sales = load_sales(str(DATA_PATH))
except FileNotFoundError:
    st.error(
        "Could not find `sales.csv` next to `streamlit_app.py`. "
        "Add the file and reload the app.",
        icon=":material/error:",
    )
    st.stop()
except Exception as exc:  # noqa: BLE001 - surface load/parse problems on page
    st.error(f"Could not load sales data: {exc}", icon=":material/error:")
    st.stop()

if sales.empty:
    st.error("`sales.csv` has no rows to explore.", icon=":material/error:")
    st.stop()

REGION_OPTIONS = sorted(sales["region"].dropna().unique().tolist())
CATEGORY_OPTIONS = sorted(sales["category"].dropna().unique().tolist())
DATA_MIN = sales["date"].min().normalize()
DATA_MAX = sales["date"].max().normalize()

# =============================================================================
# Header and filters
# =============================================================================

with st.container(
    horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"
):
    st.title("Sales explorer", icon=":material/insights:", anchor=False)
    st.button(
        "Reset",
        icon=":material/restart_alt:",
        type="tertiary",
        size="medium",
        on_click=reset_filters,
    )

with st.container(horizontal=True, vertical_alignment="bottom"):
    period = st.segmented_control(
        "Period",
        options=PERIOD_OPTIONS,
        default="6M",
        required=True,
        key="period",
        bind="query-params",
        label_visibility="collapsed",
    )
    with st.popover("Filters", icon=":material/tune:", size="medium"):
        regions = st.pills(
            "Regions",
            options=REGION_OPTIONS,
            selection_mode="multi",
            key="regions",
            bind="query-params",
        )
        categories = st.pills(
            "Product categories",
            options=CATEGORY_OPTIONS,
            selection_mode="multi",
            key="categories",
            bind="query-params",
        )

regions = regions or []
categories = categories or []

window_start, window_end, prior_start, prior_end = period_window(
    period, DATA_MAX, DATA_MIN
)

base = sales
if regions:
    base = base[base["region"].isin(regions)]
if categories:
    base = base[base["category"].isin(categories)]

selected = base[(base["date"] >= window_start) & (base["date"] <= window_end)].copy()
prior = (
    base[(base["date"] >= prior_start) & (base["date"] <= prior_end)].copy()
    if prior_start is not None and prior_end is not None
    else base.iloc[0:0].copy()
)

region_summary = ", ".join(regions) if regions else "All regions"
category_summary = ", ".join(categories) if categories else "All categories"
st.caption(
    f"{PERIOD_LABELS[period]} · {region_summary} · {category_summary} · "
    f"{window_start:%b %d, %Y} – {window_end:%b %d, %Y} · "
    f"{len(selected):,} sales records"
)

if selected.empty:
    st.info(
        "No sales records match the current filters. Try a longer period or "
        "clear a filter.",
        icon=":material/search_off:",
    )
    st.stop()

# =============================================================================
# Headline KPIs
# =============================================================================

weekly = weekly_summary(selected)

cur_revenue = float(selected["revenue"].sum())
cur_units = float(selected["units"].sum())
cur_records = len(selected)
cur_avg_unit = cur_revenue / cur_units if cur_units else 0.0
cur_avg_record = cur_revenue / cur_records if cur_records else 0.0

if prior.empty:
    prior_revenue = prior_units = prior_avg_unit = prior_avg_record = None
else:
    prior_revenue = float(prior["revenue"].sum())
    prior_units = float(prior["units"].sum())
    prior_records = len(prior)
    prior_avg_unit = prior_revenue / prior_units if prior_units else 0.0
    prior_avg_record = prior_revenue / prior_records if prior_records else 0.0

prior_label = PRIOR_LABELS.get(period)

with st.container(horizontal=True):
    st.metric(
        "Total revenue",
        format_currency(cur_revenue),
        change_delta(cur_revenue, prior_revenue),
        delta_description=prior_label,
        help=f"${cur_revenue:,.0f} across the selected period",
        chart_data=weekly["revenue"],
        border=True,
        height=KPI_HEIGHT,
    )
    st.metric(
        "Units sold",
        f"{cur_units:,.0f}",
        change_delta(cur_units, prior_units),
        delta_description=prior_label,
        help="Total units sold in the selected period",
        chart_data=weekly["units"],
        border=True,
        height=KPI_HEIGHT,
    )
    st.metric(
        "Avg revenue per unit",
        f"${cur_avg_unit:,.2f}",
        change_delta(cur_avg_unit, prior_avg_unit),
        delta_description=prior_label,
        help="Total revenue divided by units sold",
        chart_data=weekly["avg_unit"],
        border=True,
        height=KPI_HEIGHT,
    )
    st.metric(
        "Avg sales record value",
        f"${cur_avg_record:,.2f}",
        change_delta(cur_avg_record, prior_avg_record),
        delta_description=prior_label,
        help="Total revenue divided by the number of sales records",
        chart_data=weekly["avg_record"],
        border=True,
        height=KPI_HEIGHT,
    )

# =============================================================================
# Revenue over time
# =============================================================================

with st.card(
    "Revenue over time",
    icon=":material/show_chart:",
    caption=f"{PERIOD_LABELS[period]} · revenue in USD",
) as card:
    granularity = card.header_extras.segmented_control(
        "Granularity",
        options=GRANULARITIES,
        default="Month",
        required=True,
        key="granularity",
        label_visibility="collapsed",
    )
    trend = revenue_trend(selected, granularity)
    st.echarts_chart(
        trend_option(trend),
        height=TREND_HEIGHT,
        alt=describe_trend(trend, granularity),
    )

# =============================================================================
# Breakdowns by region and product category
# =============================================================================


def breakdown_card(title: str, dimension: str, icon: str, view_key: str) -> None:
    """Render a breakdown card with a chart/table toggle in its header."""
    label = "Region" if dimension == "region" else "Category"
    with st.card(
        title,
        icon=icon,
        caption=f"Revenue in USD by {dimension} for the selected period",
    ) as card:
        view = card.header_extras.segmented_control(
            "View",
            options=VIEWS.keys(),
            format_func=lambda option: VIEWS[option],
            default="chart",
            required=True,
            key=view_key,
            label_visibility="collapsed",
        )
        table = breakdown_table(selected, dimension)
        if view == "table":
            display = table.rename(columns={dimension: label})
            st.dataframe(
                display,
                hide_index=True,
                height=BREAKDOWN_HEIGHT,
                alt=(
                    f"Revenue, units, share, and average revenue per unit by {dimension}"
                ),
                column_config={
                    label: st.column_config.TextColumn(label),
                    "revenue": st.column_config.NumberColumn(
                        "Revenue", format="dollar"
                    ),
                    "units": st.column_config.NumberColumn("Units", format="%,d"),
                    "share": st.column_config.NumberColumn("Share", format="percent"),
                    "avg_price": st.column_config.NumberColumn(
                        "Avg revenue / unit", format="$%.2f"
                    ),
                },
            )
        else:
            st.echarts_chart(
                breakdown_option(table, dimension),
                height=BREAKDOWN_HEIGHT,
                alt=describe_breakdown(table, dimension),
            )


with st.grid(2):
    breakdown_card(
        "Revenue by region",
        "region",
        ":material/location_on:",
        "region_view",
    )
    breakdown_card(
        "Revenue by category",
        "category",
        ":material/category:",
        "category_view",
    )

# =============================================================================
# Filtered records
# =============================================================================

records_expander = st.expander(
    "Filtered sales records",
    icon=":material/table_rows:",
    key="records_expander",
    on_change="rerun",
)
if records_expander.open:
    records = selected.sort_values("date", ascending=False).reset_index(drop=True)
    with records_expander:
        st.dataframe(
            records,
            hide_index=True,
            height=400,
            alt="Filtered sales records, newest first, with date, region, category, units, and revenue",
            column_config={
                "date": st.column_config.DateColumn("Date", format="MMM DD, YYYY"),
                "region": st.column_config.TextColumn("Region"),
                "category": st.column_config.TextColumn("Category"),
                "units": st.column_config.NumberColumn("Units", format="%,d"),
                "revenue": st.column_config.NumberColumn("Revenue", format="dollar"),
            },
        )
