"""Sales dashboard with target comparison, trends, and breakdowns.

The warehouse is slow, so:
- The two warehouse queries are cached and shared by every card.
- The page layout, filters, card frames, and skeletons paint before data loads.
- Each card loads in a parallel fragment; the two independent warehouse queries
  overlap on first load, and later filter changes hit the cache.
- Filters are bound to URL query params so the current view is shareable.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
import streamlit as st

from warehouse import CATEGORIES, REGIONS, daily_sales, monthly_targets

st.set_page_config(
    page_title="Sales dashboard",
    page_icon=":material/insights:",
    layout="wide",
)

PERIODS = ["3M", "6M", "12M", "YTD", "All"]
PERIOD_LABELS = {
    "3M": "Last 3 months",
    "6M": "Last 6 months",
    "12M": "Last 12 months",
    "YTD": "Year to date",
    "All": "All available data",
}
DEFAULT_PERIOD = "12M"
CHART_HEIGHT = 320
KPI_SKELETON_HEIGHT = 132
CARD_SKELETON_HEIGHT = CHART_HEIGHT + 48  # Chart plus its download button


# =============================================================================
# Cached warehouse loaders
# =============================================================================


@st.cache_data(
    ttl="15m",
    refresh_mode="background",
    show_spinner="Querying sales data…",
)
def load_sales() -> pd.DataFrame:
    """Load the full sales history once and cache it across cards and users."""
    return daily_sales(date(2025, 1, 1), date.today())


@st.cache_data(
    ttl="15m",
    refresh_mode="background",
    show_spinner="Querying monthly targets…",
)
def load_targets() -> pd.DataFrame:
    """Load all monthly targets once and cache them across cards and users."""
    return monthly_targets()


# =============================================================================
# Data shaping (cheap in-memory work, done outside the cached loaders)
# =============================================================================


def period_start(period: str, max_date: pd.Timestamp) -> pd.Timestamp | None:
    """First day of the selected period, anchored to the latest month in the data."""
    month = max_date.to_period("M").to_timestamp()
    if period == "3M":
        return month - pd.DateOffset(months=2)
    if period == "6M":
        return month - pd.DateOffset(months=5)
    if period == "12M":
        return month - pd.DateOffset(months=11)
    if period == "YTD":
        return max_date.replace(month=1, day=1)
    return None


def filter_sales(sales: pd.DataFrame, period: str, regions: list[str]) -> pd.DataFrame:
    """Filter the cached sales data by period and selected regions."""
    if sales.empty:
        return sales
    max_date = sales["date"].max()
    start = period_start(period, max_date)
    filtered = sales[sales["date"] <= max_date]
    if start is not None:
        filtered = filtered[filtered["date"] >= start]
    if regions:
        filtered = filtered[filtered["region"].isin(regions)]
    return filtered.reset_index(drop=True)


def filter_targets(
    targets: pd.DataFrame, sales: pd.DataFrame, regions: list[str]
) -> pd.DataFrame:
    """Keep monthly targets covered by the filtered sales date range and regions."""
    if sales.empty or targets.empty:
        return targets.iloc[0:0]
    min_month = sales["date"].min().to_period("M").to_timestamp()
    max_month = sales["date"].max().to_period("M").to_timestamp()
    filtered = targets[targets["month"].between(min_month, max_month)]
    if regions:
        filtered = filtered[filtered["region"].isin(regions)]
    return filtered.reset_index(drop=True)


def monthly_trend(sales: pd.DataFrame, targets: pd.DataFrame) -> pd.DataFrame:
    """Aggregate actual revenue and targets to month rows."""
    if sales.empty:
        return pd.DataFrame(
            columns=["month", "revenue", "target", "variance", "attainment"]
        )
    monthly_sales = (
        sales.assign(month=sales["date"].dt.to_period("M").dt.to_timestamp())
        .groupby("month", as_index=False)["revenue"]
        .sum()
    )
    monthly_targets_df = (
        targets.groupby("month", as_index=False)["revenue_target"]
        .sum()
        .rename(columns={"revenue_target": "target"})
    )
    trend = monthly_sales.merge(monthly_targets_df, on="month", how="left")
    trend["target"] = trend["target"].fillna(0.0)
    trend["variance"] = trend["revenue"] - trend["target"]
    trend["attainment"] = trend["revenue"].div(
        trend["target"].where(trend["target"] > 0)
    )
    return trend.sort_values("month").reset_index(drop=True)


def region_breakdown(
    sales: pd.DataFrame, targets: pd.DataFrame, regions: list[str]
) -> pd.DataFrame:
    """Revenue and target per selected region, in the canonical region order."""
    by_region = sales.groupby("region", as_index=False).agg(
        revenue=("revenue", "sum"), orders=("orders", "sum"), units=("units", "sum")
    )
    target_by_region = (
        targets.groupby("region", as_index=False)["revenue_target"]
        .sum()
        .rename(columns={"revenue_target": "target"})
    )
    base = pd.DataFrame({"region": regions})
    result = base.merge(by_region, on="region", how="left").merge(
        target_by_region, on="region", how="left"
    )
    for col in ["revenue", "orders", "units", "target"]:
        result[col] = result[col].fillna(0.0)
    result["variance"] = result["revenue"] - result["target"]
    result["attainment"] = result["revenue"].div(
        result["target"].where(result["target"] > 0)
    )
    return result


def category_breakdown(sales: pd.DataFrame) -> pd.DataFrame:
    """Revenue, orders, units, and share per product category, largest first."""
    by_category = sales.groupby("category", as_index=False).agg(
        revenue=("revenue", "sum"), orders=("orders", "sum"), units=("units", "sum")
    )
    base = pd.DataFrame({"category": CATEGORIES})
    result = base.merge(by_category, on="category", how="left")
    for col in ["revenue", "orders", "units"]:
        result[col] = result[col].fillna(0.0)
    total = result["revenue"].sum()
    result["share"] = result["revenue"] / total if total else 0.0
    return result.sort_values("revenue", ascending=False).reset_index(drop=True)


def format_money(value: float) -> str:
    """Compact currency for headline metrics and accessible descriptions."""
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:,.1f}M"
    if abs(value) >= 1_000:
        return f"${value / 1_000:,.1f}K"
    return f"${value:,.0f}"


def download_csv(df: pd.DataFrame, label: str, file_name: str, key: str) -> None:
    """Render a download button for the data behind a chart."""
    st.download_button(
        label,
        data=df.to_csv(index=False).encode("utf-8"),
        file_name=file_name,
        mime="text/csv",
        icon=":material/download:",
        type="tertiary",
        key=key,
        on_click="ignore",
    )


# =============================================================================
# ECharts options
# =============================================================================


def trend_option(trend: pd.DataFrame) -> dict[str, Any]:
    """Monthly revenue bars with a dashed target line."""
    return {
        "dataset": {"source": trend[["month", "revenue", "target"]]},
        "legend": {},
        "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
        "xAxis": {"type": "time"},
        "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
        "dataZoom": [{"type": "inside"}, {"type": "slider"}],
        "series": [
            {
                "type": "bar",
                "name": "Revenue",
                "encode": {"x": "month", "y": "revenue"},
                "barMaxWidth": 48,
            },
            {
                "type": "line",
                "name": "Target",
                "encode": {"x": "month", "y": "target"},
                "showSymbol": False,
                "lineStyle": {"type": "dashed"},
            },
        ],
    }


def region_option(region_df: pd.DataFrame) -> dict[str, Any]:
    """Grouped bars comparing actual revenue with target by region."""
    return {
        "dataset": {"source": region_df[["region", "revenue", "target"]]},
        "legend": {},
        "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
        "series": [
            {
                "type": "bar",
                "name": "Revenue",
                "encode": {"x": "region", "y": "revenue"},
            },
            {
                "type": "bar",
                "name": "Target",
                "encode": {"x": "region", "y": "target"},
            },
        ],
    }


def category_option(category_df: pd.DataFrame) -> dict[str, Any]:
    """Bars ranked by revenue by product category."""
    return {
        "dataset": {"source": category_df[["category", "revenue"]]},
        "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
        "series": [
            {
                "type": "bar",
                "name": "Revenue",
                "encode": {"x": "category", "y": "revenue"},
            }
        ],
    }


# =============================================================================
# Cards (parallel fragments so they load concurrently and independently)
# =============================================================================


@st.fragment(parallel=True)
def kpi_card(period: str, regions: list[str]) -> None:
    """Headline revenue, target, attainment, and orders."""
    # Load targets first here while the chart fragments load sales first, so the
    # two independent warehouse queries overlap on the initial cold load.
    all_targets = load_targets()
    all_sales = load_sales()

    sales = filter_sales(all_sales, period, regions)
    targets = filter_targets(all_targets, sales, regions)

    actual = float(sales["revenue"].sum())
    target = float(targets["revenue_target"].sum())
    orders = int(sales["orders"].sum())
    attainment = actual / target if target > 0 else None

    with st.grid(4, gap="small"):
        st.metric(
            "Revenue",
            format_money(actual),
            delta=f"{attainment - 1:+.1%}" if attainment is not None else None,
            delta_description="vs target",
            help=(
                f"Actual revenue {format_money(actual)} (${actual:,.0f}) versus "
                f"target {format_money(target)} (${target:,.0f}) for the selected period and regions."
            ),
            border=True,
            height="stretch",
        )
        st.metric(
            "Target",
            format_money(target),
            help="Sum of monthly revenue targets for the selected period and regions.",
            border=True,
            height="stretch",
        )
        st.metric(
            "Target attainment",
            f"{attainment:.0%}" if attainment is not None else "—",
            help="Actual revenue divided by target revenue for the selected period and regions.",
            border=True,
            height="stretch",
        )
        st.metric(
            "Orders",
            f"{orders:,}",
            help="Total orders for the selected period and regions.",
            border=True,
            height="stretch",
        )


@st.fragment(parallel=True)
def trend_card(period: str, regions: list[str]) -> None:
    """Monthly revenue trend compared with target."""
    all_sales = load_sales()
    all_targets = load_targets()
    sales = filter_sales(all_sales, period, regions)
    targets = filter_targets(all_targets, sales, regions)
    trend = monthly_trend(sales, targets)

    if trend.empty:
        st.info("No sales data is available for the selected filters.")
        return

    st.echarts_chart(
        trend_option(trend),
        height=CHART_HEIGHT,
        alt=(
            f"Monthly revenue versus target from {trend['month'].iloc[0]:%b %Y} to "
            f"{trend['month'].iloc[-1]:%b %Y}: total revenue "
            f"{format_money(trend['revenue'].sum())} against target "
            f"{format_money(trend['target'].sum())}."
        ),
    )
    download = pd.DataFrame(
        {
            "Month": trend["month"].dt.strftime("%Y-%m"),
            "Revenue": trend["revenue"].round(2),
            "Target": trend["target"].round(2),
            "Variance": trend["variance"].round(2),
            "Attainment (%)": (trend["attainment"] * 100).round(1),
        }
    )
    download_csv(
        download,
        "Download revenue trend CSV",
        "revenue_trend.csv",
        "download_revenue_trend",
    )


@st.fragment(parallel=True)
def region_card(period: str, regions: list[str]) -> None:
    """Revenue by region compared with target."""
    all_sales = load_sales()
    all_targets = load_targets()
    sales = filter_sales(all_sales, period, regions)
    targets = filter_targets(all_targets, sales, regions)
    region_df = region_breakdown(sales, targets, regions)

    if region_df.empty:
        st.info("No sales data is available for the selected filters.")
        return

    top = region_df.loc[region_df["revenue"].idxmax()]
    st.echarts_chart(
        region_option(region_df),
        height=CHART_HEIGHT,
        alt=(
            f"Revenue by region versus target: {top['region']} leads with "
            f"{format_money(top['revenue'])}; total revenue "
            f"{format_money(region_df['revenue'].sum())} against target "
            f"{format_money(region_df['target'].sum())}."
        ),
    )
    download = pd.DataFrame(
        {
            "Region": region_df["region"],
            "Revenue": region_df["revenue"].round(2),
            "Target": region_df["target"].round(2),
            "Variance": region_df["variance"].round(2),
            "Attainment (%)": (region_df["attainment"] * 100).round(1),
            "Orders": region_df["orders"].astype(int),
            "Units": region_df["units"].astype(int),
        }
    )
    download_csv(
        download,
        "Download regional revenue CSV",
        "revenue_by_region.csv",
        "download_revenue_by_region",
    )


@st.fragment(parallel=True)
def category_card(period: str, regions: list[str]) -> None:
    """Revenue by product category."""
    all_sales = load_sales()
    sales = filter_sales(all_sales, period, regions)
    category_df = category_breakdown(sales)

    if category_df.empty or category_df["revenue"].sum() == 0:
        st.info("No sales data is available for the selected filters.")
        return

    top = category_df.iloc[0]
    st.echarts_chart(
        category_option(category_df),
        height=CHART_HEIGHT,
        alt=(
            f"Revenue by product category: {top['category']} leads with "
            f"{format_money(top['revenue'])}, {top['share']:.0%} of total revenue."
        ),
    )
    download = pd.DataFrame(
        {
            "Category": category_df["category"],
            "Revenue": category_df["revenue"].round(2),
            "Share (%)": (category_df["share"] * 100).round(1),
            "Orders": category_df["orders"].astype(int),
            "Units": category_df["units"].astype(int),
        }
    )
    download_csv(
        download,
        "Download category revenue CSV",
        "revenue_by_category.csv",
        "download_revenue_by_category",
    )


# =============================================================================
# Page chrome and filters
# =============================================================================


def reset_filters() -> None:
    """Restore the default period and all regions (and their URL params)."""
    st.session_state.period = DEFAULT_PERIOD
    st.session_state.regions = list(REGIONS)


with st.container(
    horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"
):
    st.title("Sales dashboard", icon=":material/insights:", anchor=False)
    st.button(
        "Reset filters",
        icon=":material/restart_alt:",
        type="tertiary",
        size="medium",
        on_click=reset_filters,
    )

with st.container(horizontal=True, vertical_alignment="bottom", gap="medium"):
    period = st.segmented_control(
        "Period",
        PERIODS,
        default=DEFAULT_PERIOD,
        required=True,
        key="period",
        bind="query-params",
        help="Periods are anchored to the latest full month in the warehouse.",
    )
    regions = st.pills(
        "Regions",
        REGIONS,
        selection_mode="multi",
        default=list(REGIONS),
        key="regions",
        bind="query-params",
        help="Pick one or more regions. Leave none selected to include all regions.",
    )

selected_regions = [r for r in REGIONS if r in (regions or [])] or list(REGIONS)
period_label = PERIOD_LABELS.get(period, period)
region_summary = (
    "All regions"
    if len(selected_regions) == len(REGIONS)
    else ", ".join(selected_regions)
)
st.caption(f"{period_label} · {region_summary} · Values in USD")

# =============================================================================
# Layout-first dashboard: frames and skeletons first, data fills in per card
# =============================================================================

with st.skeleton(height=KPI_SKELETON_HEIGHT):
    kpi_card(period, selected_regions)

with (
    st.card(
        "Revenue trend",
        icon=":material/show_chart:",
        caption="Monthly revenue compared with target",
    ),
    st.skeleton(height=CARD_SKELETON_HEIGHT),
):
    trend_card(period, selected_regions)

with st.grid(2):
    with (
        st.card(
            "Revenue by region",
            icon=":material/map:",
            caption="Actual revenue compared with target",
        ),
        st.skeleton(height=CARD_SKELETON_HEIGHT),
    ):
        region_card(period, selected_regions)

    with (
        st.card(
            "Revenue by product category",
            icon=":material/category:",
            caption="Share of revenue in the selected period",
        ),
        st.skeleton(height=CARD_SKELETON_HEIGHT),
    ):
        category_card(period, selected_regions)
