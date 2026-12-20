"""Sales performance dashboard.

The warehouse queries are cached and run inside independent parallel fragments,
so the page paints its controls and card frames immediately and fills the
results in as they arrive. The period and region filters are bound to the URL,
so any view can be shared as a link.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from functools import partial
from typing import Any, cast

import pandas as pd
import streamlit as st

from warehouse import CATEGORIES, REGIONS, daily_sales, monthly_targets

st.set_page_config(
    page_title="Sales dashboard",
    page_icon=":material/insights:",
    layout="wide",
)

PERIODS: dict[str, int | None] = {"3M": 3, "6M": 6, "12M": 12, "All": None}
DEFAULT_PERIOD = "12M"
DATA_START = cast(pd.Timestamp, pd.Timestamp("2025-01-01"))
_today = date.today()
_last_full_month_end = date(_today.year, _today.month, 1) - timedelta(days=1)
LAST_FULL_MONTH_END = cast(pd.Timestamp, pd.Timestamp(_last_full_month_end))

CHART_HEIGHT = 340
KPI_HEIGHT = 184


@dataclass(frozen=True)
class Filters:
    """The active period and region filters from the toolbar."""

    period: str
    regions: tuple[str, ...]

    @property
    def start(self) -> pd.Timestamp:
        months = PERIODS[self.period]
        if months is None:
            return DATA_START
        year = LAST_FULL_MONTH_END.year
        month = LAST_FULL_MONTH_END.month - (months - 1)
        while month <= 0:
            month += 12
            year -= 1
        return cast(pd.Timestamp, pd.Timestamp(year=year, month=month, day=1))

    @property
    def end(self) -> pd.Timestamp:
        return LAST_FULL_MONTH_END

    def describe(self) -> str:
        regions = (
            "All regions"
            if len(self.regions) == len(REGIONS)
            else ", ".join(self.regions)
        )
        return f"{regions} · {self.start:%b %d, %Y} – {self.end:%b %d, %Y}"


# =============================================================================
# Data loaders and transforms
# =============================================================================


@st.cache_data(
    ttl="15m",
    refresh_mode="background",
    show_spinner="Loading sales from the warehouse…",
)
def load_sales() -> pd.DataFrame:
    """Load the full daily sales history once, then filter it in memory."""
    return daily_sales(DATA_START.date(), date.today())


@st.cache_data(
    ttl="15m",
    refresh_mode="background",
    show_spinner="Loading targets from the warehouse…",
)
def load_targets() -> pd.DataFrame:
    """Load the monthly revenue targets once, then filter them in memory."""
    return monthly_targets()


def filtered_sales(filters: Filters) -> pd.DataFrame:
    sales = load_sales()
    in_range = (sales["date"] >= filters.start) & (sales["date"] <= filters.end)
    return sales.loc[in_range & sales["region"].isin(filters.regions)].copy()


def filtered_targets(filters: Filters) -> pd.DataFrame:
    targets = load_targets()
    start_month = filters.start.to_period("M").to_timestamp()
    end_month = filters.end.to_period("M").to_timestamp()
    in_range = (targets["month"] >= start_month) & (targets["month"] <= end_month)
    return targets.loc[in_range & targets["region"].isin(filters.regions)].copy()


def monthly_trend(filters: Filters) -> pd.DataFrame:
    """Monthly revenue, orders, and units alongside the summed revenue target."""
    sales = filtered_sales(filters)
    targets = filtered_targets(filters)
    columns = [
        "month",
        "revenue",
        "target",
        "variance",
        "attainment",
        "orders",
        "units",
    ]
    if sales.empty:
        return pd.DataFrame(columns=columns)

    monthly = (
        sales.assign(month=sales["date"].dt.to_period("M").dt.to_timestamp())
        .groupby("month", as_index=False)
        .agg(
            revenue=("revenue", "sum"),
            orders=("orders", "sum"),
            units=("units", "sum"),
        )
    )
    monthly_target = (
        targets.assign(month=targets["month"].dt.to_period("M").dt.to_timestamp())
        .groupby("month", as_index=False)["revenue_target"]
        .sum()
        .rename(columns={"revenue_target": "target"})
    )
    trend = monthly.merge(monthly_target, on="month", how="left")
    trend["target"] = trend["target"].fillna(0.0)
    trend["variance"] = trend["revenue"] - trend["target"]
    trend["attainment"] = trend["revenue"].div(
        trend["target"].where(trend["target"] != 0)
    )
    return trend[columns]


def breakdown(filters: Filters, dimension: str) -> pd.DataFrame:
    """Revenue, orders, and units grouped by region or product category."""
    sales = filtered_sales(filters)
    order = REGIONS if dimension == "region" else CATEGORIES
    grouped = sales.groupby(dimension, as_index=False).agg(
        revenue=("revenue", "sum"),
        orders=("orders", "sum"),
        units=("units", "sum"),
    )
    grouped["_order"] = grouped[dimension].map(
        {value: index for index, value in enumerate(order)}
    )
    return (
        grouped.sort_values("revenue", ascending=False)
        .drop(columns="_order")
        .reset_index(drop=True)
    )


def _to_csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def export_trend(filters: Filters) -> bytes:
    trend = monthly_trend(filters)
    out = trend.assign(month=trend["month"].dt.strftime("%Y-%m-%d"))
    return _to_csv(
        out[["month", "revenue", "target", "variance", "attainment", "orders", "units"]]
    )


def export_breakdown(filters: Filters, dimension: str) -> bytes:
    return _to_csv(breakdown(filters, dimension))


# =============================================================================
# Formatting and chart options
# =============================================================================


def money(value: float) -> str:
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1_000_000:
        return f"{sign}${value / 1_000_000:.2f}M"
    if value >= 10_000:
        return f"{sign}${value / 1_000:.0f}K"
    if value >= 1_000:
        return f"{sign}${value / 1_000:.1f}K"
    return f"{sign}${value:,.0f}"


_LEGEND = {"top": 0, "left": 0, "icon": "roundRect", "itemWidth": 10, "itemHeight": 10}
_GRID = {"left": 8, "right": 16, "top": 40, "bottom": 8, "containLabel": True}


def trend_option(trend: pd.DataFrame) -> dict[str, Any]:
    source = (
        trend.assign(month=trend["month"].dt.strftime("%b %y"))[
            ["month", "revenue", "target"]
        ]
        .rename(
            columns={
                "month": "Month",
                "revenue": "Revenue",
                "target": "Target",
            }
        )
        .reset_index(drop=True)
    )
    return {
        "dataset": {"source": source},
        "legend": _LEGEND,
        "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
        "grid": _GRID,
        "xAxis": {
            "type": "category",
            "axisTick": {"show": False},
            "axisLabel": {"hideOverlap": True},
        },
        "yAxis": {
            "type": "value",
            "axisLabel": {"formatter": "compact"},
            "splitLine": {"lineStyle": {"opacity": 0.6}},
        },
        "series": [
            {
                "name": "Revenue",
                "type": "bar",
                "barMaxWidth": 36,
                "encode": {"x": "Month", "y": "Revenue"},
            },
            {
                "name": "Target",
                "type": "line",
                "symbol": "circle",
                "symbolSize": 6,
                "lineStyle": {"type": "dashed", "width": 2},
                "encode": {"x": "Month", "y": "Target"},
            },
        ],
    }


def breakdown_option(
    data: pd.DataFrame, dimension: str, axis_name: str
) -> dict[str, Any]:
    source = (
        data[[dimension, "revenue"]]
        .rename(columns={dimension: axis_name, "revenue": "Revenue"})
        .reset_index(drop=True)
    )
    return {
        "dataset": {"source": source},
        "tooltip": {
            "trigger": "axis",
            "axisPointer": {"type": "shadow"},
            "valueFormatter": "dollar",
        },
        "grid": {**_GRID, "top": 20},
        "xAxis": {
            "type": "category",
            "axisTick": {"show": False},
            "axisLabel": {"interval": 0},
        },
        "yAxis": {
            "type": "value",
            "axisLabel": {"formatter": "compact"},
            "splitLine": {"lineStyle": {"opacity": 0.6}},
        },
        "series": [
            {
                "name": "Revenue",
                "type": "bar",
                "barMaxWidth": 64,
                "encode": {"x": axis_name, "y": "Revenue"},
            }
        ],
    }


def trend_alt(trend: pd.DataFrame) -> str:
    if trend.empty:
        return "Monthly revenue versus target: no data for the selected filters"
    total = float(trend["revenue"].sum())
    target = float(trend["target"].sum())
    span = f"{trend['month'].iloc[0]:%b %Y} to {trend['month'].iloc[-1]:%b %Y}"
    if target:
        return (
            f"Monthly revenue versus target from {span}: {money(total)} total, "
            f"{total / target - 1:+.1%} against target"
        )
    return f"Monthly revenue from {span}: {money(total)} total"


def breakdown_alt(data: pd.DataFrame, dimension: str, title: str) -> str:
    if data.empty:
        return f"{title}: no data for the selected filters"
    top = data.iloc[0]
    total = float(data["revenue"].sum())
    share = top["revenue"] / total if total else 0
    return (
        f"{title}: {top[dimension]} leads with {money(float(top['revenue']))}, "
        f"{share:.0%} of total revenue"
    )


# =============================================================================
# Cards (each a parallel fragment, so independent loads overlap)
# =============================================================================


@st.fragment(parallel=True)
def kpi_row(filters: Filters) -> None:
    """Headline metrics with revenue compared with the summed target."""
    sales = filtered_sales(filters)
    targets = filtered_targets(filters)

    revenue = float(sales["revenue"].sum())
    target = float(targets["revenue_target"].sum())
    orders = int(sales["orders"].sum())
    avg_order = revenue / orders if orders else 0.0

    monthly = (
        sales.assign(month=sales["date"].dt.to_period("M").dt.to_timestamp())
        .groupby("month")
        .agg(revenue=("revenue", "sum"), orders=("orders", "sum"))
        .sort_index()
    )
    monthly_target = (
        targets.assign(month=targets["month"].dt.to_period("M").dt.to_timestamp())
        .groupby("month")["revenue_target"]
        .sum()
        .reindex(monthly.index, fill_value=0.0)
    )
    avg_order_trend = monthly["revenue"] / monthly["orders"].where(
        monthly["orders"] > 0
    )
    avg_order_trend = avg_order_trend.fillna(0.0)

    delta = f"{revenue / target - 1:+.1%}" if target else None
    delta_description = f"vs target {money(target)}" if target else None

    with st.container(horizontal=True):
        st.metric(
            "Revenue",
            money(revenue),
            delta,
            delta_description=delta_description,
            chart_data=monthly["revenue"],
            chart_type="area",
            border=True,
            height=KPI_HEIGHT,
            help="Total revenue for the selected period and regions, compared with the summed monthly targets.",
        )
        st.metric(
            "Revenue target",
            money(target),
            chart_data=monthly_target,
            chart_type="line",
            border=True,
            height=KPI_HEIGHT,
            help="Sum of the monthly revenue targets for the selected period and regions.",
        )
        st.metric(
            "Orders",
            f"{orders:,}",
            chart_data=monthly["orders"],
            chart_type="bar",
            border=True,
            height=KPI_HEIGHT,
            help="Total orders in the selected period and regions.",
        )
        st.metric(
            "Avg order value",
            money(avg_order),
            chart_data=avg_order_trend,
            chart_type="line",
            border=True,
            height=KPI_HEIGHT,
            help="Revenue divided by orders in the selected period and regions.",
        )


@st.fragment(parallel=True)
def trend_chart(filters: Filters) -> None:
    # Start the target query first so it overlaps the sales query on a cold load.
    _ = load_targets()
    trend = monthly_trend(filters)
    if trend.empty:
        st.info("No sales data matches the selected filters.")
        return
    st.echarts_chart(
        trend_option(trend),
        height=CHART_HEIGHT,
        alt=trend_alt(trend),
    )


@st.fragment(parallel=True)
def region_chart(filters: Filters) -> None:
    data = breakdown(filters, "region")
    if data.empty:
        st.info("No sales data matches the selected filters.")
        return
    st.echarts_chart(
        breakdown_option(data, "region", "Region"),
        height=CHART_HEIGHT,
        alt=breakdown_alt(data, "region", "Revenue by region"),
    )


@st.fragment(parallel=True)
def category_chart(filters: Filters) -> None:
    data = breakdown(filters, "category")
    if data.empty:
        st.info("No sales data matches the selected filters.")
        return
    st.echarts_chart(
        breakdown_option(data, "category", "Category"),
        height=CHART_HEIGHT,
        alt=breakdown_alt(data, "category", "Revenue by product category"),
    )


# =============================================================================
# Page layout
# =============================================================================


def reset_filters() -> None:
    # Assigning keys in a callback resets the bound widgets and their URL params.
    st.session_state.period = DEFAULT_PERIOD
    st.session_state.regions = []


with st.container(horizontal=True, vertical_alignment="center"):
    with st.container(gap=None):
        st.title("Sales dashboard", icon=":material/insights:", anchor=False)
        summary = st.empty()
    st.button(
        "Reset",
        icon=":material/restart_alt:",
        type="tertiary",
        on_click=reset_filters,
    )

with st.container(horizontal=True, vertical_alignment="bottom", gap="medium"):
    st.segmented_control(
        "Period",
        list(PERIODS),
        default=DEFAULT_PERIOD,
        required=True,
        key="period",
        bind="query-params",
    )
    st.pills(
        "Regions",
        list(REGIONS),
        selection_mode="multi",
        key="regions",
        bind="query-params",
        help="Leave empty to include all regions.",
    )

picked_regions = st.session_state.get("regions") or list(REGIONS)
regions = tuple(region for region in REGIONS if region in picked_regions)
if not regions:
    regions = tuple(REGIONS)
filters = Filters(period=st.session_state.period, regions=regions)
summary.caption(filters.describe())

# The main script draws every card frame and skeleton first; each parallel
# fragment fills its own slot as soon as its cached data is available.
with st.skeleton(height=KPI_HEIGHT):
    kpi_row(filters)

with st.card(
    "Revenue trend",
    icon=":material/show_chart:",
    caption="Monthly revenue compared with target",
    help="Bars are actual revenue; the dashed line is the summed monthly revenue target.",
) as card:
    card.header_extras.download_button(
        "Download CSV",
        partial(export_trend, filters),
        file_name="revenue_trend.csv",
        mime="text/csv",
        icon=":material/download:",
        type="tertiary",
        size="small",
        key="download_trend",
        on_click="ignore",
        help="Download the data behind this chart",
    )
    with st.skeleton(height=CHART_HEIGHT):
        trend_chart(filters)

left, right = st.columns(2, gap="medium")
with (
    left,
    st.card(
        "Revenue by region",
        icon=":material/public:",
        caption="Selected regions, ranked by revenue",
    ) as card,
):
    card.header_extras.download_button(
        "Download CSV",
        partial(export_breakdown, filters, "region"),
        file_name="revenue_by_region.csv",
        mime="text/csv",
        icon=":material/download:",
        type="tertiary",
        size="small",
        key="download_regions",
        on_click="ignore",
        help="Download the data behind this chart",
    )
    with st.skeleton(height=CHART_HEIGHT):
        region_chart(filters)

with (
    right,
    st.card(
        "Revenue by product category",
        icon=":material/category:",
        caption="Selected regions, ranked by revenue",
    ) as card,
):
    card.header_extras.download_button(
        "Download CSV",
        partial(export_breakdown, filters, "category"),
        file_name="revenue_by_category.csv",
        mime="text/csv",
        icon=":material/download:",
        type="tertiary",
        size="small",
        key="download_categories",
        on_click="ignore",
        help="Download the data behind this chart",
    )
    with st.skeleton(height=CHART_HEIGHT):
        category_chart(filters)
