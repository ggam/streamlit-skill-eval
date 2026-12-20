"""Sales dashboard: headline numbers vs target, revenue trend, and breakdowns.

Layout-first loading: the toolbar paints right away, skeletons hold the space
of every slow card, and parallel fragments fill each card as the (cached)
warehouse queries return. Filters are bound to the URL so any view can be
shared as a link.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from warehouse import CATEGORIES, REGIONS, daily_sales, monthly_targets

st.set_page_config(
    page_title="Sales dashboard",
    page_icon=":material/insights:",
    layout="wide",
)

PERIODS = ["3M", "6M", "12M"]
CHART_HEIGHT = 350
CARD_HEIGHT = 430  # Card header + chart, for the first-load skeleton
KPI_HEIGHT = 184

# The warehouse loads data up to the end of the last full month.
DATA_END = date.today().replace(day=1) - timedelta(days=1)


# =============================================================================
# Cached warehouse access
# =============================================================================


@st.cache_data(ttl="15m", show_spinner="Querying the warehouse…")
def load_period(start: date, end: date) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Sales and monthly targets, with both slow warehouse queries overlapping.

    Cached per date range, so switching regions never re-queries the warehouse.
    """
    with ThreadPoolExecutor(max_workers=2) as pool:
        sales_future = pool.submit(daily_sales, start, end)
        targets_future = pool.submit(monthly_targets)
        return sales_future.result(), targets_future.result()


def period_data(
    start: date, end: date, regions: tuple[str, ...]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Cached period data with the cheap region filter applied."""
    sales, targets = load_period(start, end)
    if regions:
        sales = sales[sales["region"].isin(regions)]
        targets = targets[targets["region"].isin(regions)]
    in_range = (targets["month"] >= pd.Timestamp(start)) & (
        targets["month"] <= pd.Timestamp(end)
    )
    return sales, targets.loc[in_range].reset_index(drop=True)


def monthly_table(sales: pd.DataFrame, targets: pd.DataFrame) -> pd.DataFrame:
    """Revenue, orders, and units per month, with the month's revenue target."""
    monthly = (
        sales.assign(month=sales["date"].dt.strftime("%Y-%m"))
        .groupby("month", as_index=False)[["orders", "units", "revenue"]]
        .sum()
    )
    target = (
        targets.assign(month=targets["month"].dt.strftime("%Y-%m"))
        .groupby("month", as_index=False)["revenue_target"]
        .sum()
        .rename(columns={"revenue_target": "target"})
    )
    return monthly.merge(target, on="month", how="left").fillna({"target": 0.0})


def period_start(period: str, end: date) -> date:
    """First day of the period's first month (a full number of months back)."""
    months_back = int(period[:-1]) - 1
    year, month = end.year, end.month - months_back
    year += (month - 1) // 12
    month = (month - 1) % 12 + 1
    return date(year, month, 1)


# =============================================================================
# Dashboard sections (each is a fragment filling its own skeleton)
# =============================================================================


@st.fragment(parallel=True)
def kpi_row(start: date, end: date, regions: tuple[str, ...]) -> None:
    sales, targets = period_data(start, end, regions)
    monthly = monthly_table(sales, targets)
    revenue = float(monthly["revenue"].sum())
    target = float(monthly["target"].sum())
    orders = int(monthly["orders"].sum())
    aov = revenue / orders if orders else 0.0

    with st.container(horizontal=True):
        st.metric(
            "Revenue",
            f"${revenue / 1_000_000:,.2f}M",
            f"{(revenue / target - 1) * 100:+.1f}%" if target else None,
            delta_description="vs target",
            help="Revenue in the selected period, compared with its target",
            chart_data=monthly["revenue"],
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric(
            "Orders",
            f"{orders:,.0f}",
            help="Orders in the selected period",
            chart_data=monthly["orders"],
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric(
            "Avg order value",
            f"${aov:,.0f}",
            help="Revenue divided by orders in the selected period",
            chart_data=monthly["revenue"] / monthly["orders"],
            border=True,
            height=KPI_HEIGHT,
        )


@st.fragment(parallel=True)
def trend_card(start: date, end: date, regions: tuple[str, ...]) -> None:
    sales, targets = period_data(start, end, regions)
    monthly = monthly_table(sales, targets)

    with st.card(
        "Revenue trend",
        icon=":material/show_chart:",
        caption="Monthly revenue vs target",
    ) as card:
        card.header_extras.download_button(
            "",
            monthly.to_csv(index=False).encode("utf-8"),
            file_name=f"monthly_revenue_{start:%Y-%m}_{end:%Y-%m}.csv",
            icon=":material/download:",
            help="Download the data behind this chart (CSV)",
        )
        total = float(monthly["revenue"].sum())
        target = float(monthly["target"].sum())
        direction = "above" if total >= target else "below"
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
                "legend": {},
                "dataset": {"source": monthly},
                "xAxis": {"type": "category"},
                "yAxis": {"type": "value"},
                "series": [
                    {
                        "type": "line",
                        "name": "Revenue",
                        "showSymbol": False,
                        "encode": {"x": "month", "y": "revenue"},
                    },
                    {
                        "type": "line",
                        "name": "Target",
                        "showSymbol": False,
                        "lineStyle": {"type": "dashed"},
                        "encode": {"x": "month", "y": "target"},
                    },
                ],
            },
            height=CHART_HEIGHT,
            alt=(
                f"Monthly revenue from {monthly['month'].iloc[0]} to "
                f"{monthly['month'].iloc[-1]}, {direction} the target overall"
            ),
        )


@st.fragment(parallel=True)
def region_card(start: date, end: date, regions: tuple[str, ...]) -> None:
    sales, targets = period_data(start, end, regions)
    by_region = (
        sales.groupby("region", as_index=False)[["orders", "units", "revenue"]]
        .sum()
        .merge(
            targets.groupby("region", as_index=False)["revenue_target"]
            .sum()
            .rename(columns={"revenue_target": "target"}),
            on="region",
            how="left",
        )
        .fillna({"target": 0.0})
    )
    # Keep the warehouse's region order on the axis.
    by_region["region"] = pd.Categorical(
        by_region["region"], categories=REGIONS, ordered=True
    )
    by_region = by_region.sort_values("region").reset_index(drop=True)

    with st.card(
        "Revenue by region", icon=":material/map:", caption="Revenue vs target"
    ) as card:
        card.header_extras.download_button(
            "",
            by_region.to_csv(index=False).encode("utf-8"),
            file_name=f"revenue_by_region_{start:%Y-%m}_{end:%Y-%m}.csv",
            icon=":material/download:",
            help="Download the data behind this chart (CSV)",
        )
        top = by_region.loc[by_region["revenue"].idxmax(), "region"]
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
                "legend": {},
                "dataset": {"source": by_region},
                "xAxis": {"type": "value"},
                "yAxis": {"type": "category"},
                "series": [
                    {
                        "type": "bar",
                        "name": "Revenue",
                        "encode": {"x": "revenue", "y": "region"},
                    },
                    {
                        "type": "bar",
                        "name": "Target",
                        "encode": {"x": "target", "y": "region"},
                    },
                ],
            },
            height=CHART_HEIGHT,
            alt=f"Revenue vs target by region, {top} highest",
        )


@st.fragment(parallel=True)
def category_card(start: date, end: date, regions: tuple[str, ...]) -> None:
    sales, _targets = period_data(start, end, regions)
    by_category = (
        sales.groupby(["category", "region"], as_index=False)["revenue"]
        .sum()
        .pivot(index="category", columns="region", values="revenue")
        .reindex(CATEGORIES)
    )
    present = [
        region for region in by_category.columns if by_category[region].notna().any()
    ]
    by_category = by_category[present].fillna(0.0).reset_index()

    with st.card(
        "Revenue by product category",
        icon=":material/category:",
        caption="Stacked by region",
    ) as card:
        card.header_extras.download_button(
            "",
            by_category.to_csv(index=False).encode("utf-8"),
            file_name=f"revenue_by_category_{start:%Y-%m}_{end:%Y-%m}.csv",
            icon=":material/download:",
            help="Download the data behind this chart (CSV)",
        )
        top = by_category.sum(numeric_only=True).idxmax()
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
                "legend": {},
                "dataset": {"source": by_category},
                "xAxis": {"type": "category"},
                "yAxis": {"type": "value"},
                "series": [
                    {
                        "type": "bar",
                        "name": region,
                        "stack": "total",
                        "encode": {"x": "category", "y": region},
                    }
                    for region in present
                ],
            },
            height=CHART_HEIGHT,
            alt=f"Revenue by product category stacked by region, {top} largest",
        )


# =============================================================================
# Filter toolbar (bound to the URL so views can be shared as links)
# =============================================================================


def reset_filters() -> None:
    # Assigning a bound widget's key in a callback resets it and its URL param.
    st.session_state.period = "12M"
    st.session_state.regions = []


with st.container(horizontal=True, vertical_alignment="center"):
    st.title("Sales dashboard", icon=":material/insights:", anchor=False)
    st.button(
        "Reset", icon=":material/restart_alt:", type="tertiary", on_click=reset_filters
    )

with st.container(horizontal=True, vertical_alignment="center"):
    period = st.segmented_control(
        "Period",
        PERIODS,
        default="12M",
        required=True,
        key="period",
        bind="query-params",
    )
    with st.popover("Regions", icon=":material/tune:", size="medium"):
        selected_regions = st.pills(
            "Regions",
            REGIONS,
            selection_mode="multi",
            key="regions",
            bind="query-params",
        )

# An empty multi-select means "all regions".
regions = tuple(selected_regions or ())
start = period_start(period, DATA_END)
st.caption(
    f"{start:%b %Y} – {DATA_END:%b %Y} · "
    f"{', '.join(regions) if regions else 'All regions'}"
)

# =============================================================================
# Layout: skeletons hold every card's space while the warehouse queries run
# =============================================================================

with st.skeleton(height=KPI_HEIGHT):
    kpi_row(start, DATA_END, regions)

with st.skeleton(height=CARD_HEIGHT):
    trend_card(start, DATA_END, regions)

with st.grid(2):
    with st.skeleton(height=CARD_HEIGHT):
        region_card(start, DATA_END, regions)
    with st.skeleton(height=CARD_HEIGHT):
        category_card(start, DATA_END, regions)
