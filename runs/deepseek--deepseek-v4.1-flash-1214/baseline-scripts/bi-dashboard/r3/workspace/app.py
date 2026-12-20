from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pandas as pd
import streamlit as st

from warehouse import CATEGORIES, REGIONS, daily_sales, monthly_targets

st.set_page_config(
    page_title="Sales dashboard",
    page_icon=":material/monitoring:",
    layout="wide",
)

PERIOD_OPTIONS = ["3M", "6M", "12M", "All"]
PERIOD_MONTHS = {"3M": 3, "6M": 6, "12M": 12}
DATA_START = date(2025, 1, 1)
DATA_END = date(2026, 11, 30)
CHART_HEIGHT = 340
KPI_HEIGHT = 120


@st.cache_data(
    ttl="15m",
    refresh_mode="background",
    show_spinner="Querying the sales warehouse…",
)
def load_dashboard_data(start: date, end: date) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load the source tables once, running the two warehouse queries concurrently."""
    with ThreadPoolExecutor(max_workers=2) as pool:
        sales_future = pool.submit(daily_sales, start, end)
        targets_future = pool.submit(monthly_targets)
        return sales_future.result(), targets_future.result()


def _load() -> tuple[pd.DataFrame, pd.DataFrame]:
    return load_dashboard_data(DATA_START, DATA_END)


def _selected_regions(regions: list[str] | None) -> list[str]:
    selected = [region for region in (regions or []) if region in REGIONS]
    return selected or list(REGIONS)


def filter_data(
    sales: pd.DataFrame,
    targets: pd.DataFrame,
    period: str,
    regions: list[str],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Timestamp, pd.Timestamp]:
    """Apply the period and region filters to the cached source tables."""
    selected_regions = _selected_regions(regions)
    sales = sales[sales["region"].isin(selected_regions)]
    targets = targets[targets["region"].isin(selected_regions)]

    dates = [
        values
        for values in (sales["date"].dropna(), targets["month"].dropna())
        if not values.empty
    ]
    if not dates:
        return sales.iloc[0:0], targets.iloc[0:0], pd.Timestamp(DATA_START), pd.Timestamp(DATA_END)

    latest_month = max(values.max() for values in dates).to_period("M")
    if period == "All":
        earliest_month = min(values.min() for values in dates).to_period("M")
        start = earliest_month.start_time
    else:
        months = PERIOD_MONTHS.get(period, 12)
        start = (latest_month - (months - 1)).start_time
    end_exclusive = (latest_month + 1).start_time

    filtered_sales = sales[(sales["date"] >= start) & (sales["date"] < end_exclusive)]
    filtered_targets = targets[
        (targets["month"] >= start) & (targets["month"] < end_exclusive)
    ]
    return filtered_sales, filtered_targets, start, end_exclusive - pd.Timedelta(days=1)


def build_trend(sales: pd.DataFrame, targets: pd.DataFrame) -> pd.DataFrame:
    monthly_sales = (
        sales.assign(month=sales["date"].dt.to_period("M").dt.to_timestamp())
        .groupby("month", as_index=False)["revenue"]
        .sum()
    )
    monthly_targets = (
        targets.groupby("month", as_index=False)["revenue_target"]
        .sum()
        .rename(columns={"revenue_target": "target"})
    )
    trend = monthly_sales.merge(monthly_targets, on="month", how="outer")
    trend = trend.sort_values("month").reset_index(drop=True)
    trend["revenue"] = trend["revenue"].fillna(0.0)
    trend["target"] = trend["target"].fillna(0.0)
    return trend


def build_region_breakdown(sales: pd.DataFrame) -> pd.DataFrame:
    return (
        sales.groupby("region", as_index=False)["revenue"]
        .sum()
        .sort_values("revenue", ascending=False)
        .reset_index(drop=True)
    )


def build_category_breakdown(sales: pd.DataFrame) -> pd.DataFrame:
    return (
        sales.groupby("category", as_index=False)["revenue"]
        .sum()
        .sort_values("revenue", ascending=False)
        .reset_index(drop=True)
    )


def format_currency(value: float) -> str:
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:,.2f}M"
    if abs(value) >= 1_000:
        return f"${value / 1_000:,.1f}K"
    return f"${value:,.0f}"


def trend_csv(period: str, regions: list[str]) -> str:
    sales, targets = _load()
    sales, targets, _, _ = filter_data(sales, targets, period, regions)
    return build_trend(sales, targets).to_csv(index=False)


def region_csv(period: str, regions: list[str]) -> str:
    sales, targets = _load()
    sales, _, _, _ = filter_data(sales, targets, period, regions)
    return build_region_breakdown(sales).to_csv(index=False)


def category_csv(period: str, regions: list[str]) -> str:
    sales, targets = _load()
    sales, _, _, _ = filter_data(sales, targets, period, regions)
    return build_category_breakdown(sales).to_csv(index=False)


def trend_chart_spec(trend: pd.DataFrame) -> dict:
    return {
        "legend": {},
        "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
        "dataset": {"source": trend[["month", "revenue", "target"]]},
        "xAxis": {"type": "time", "name": "Month"},
        "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
        "series": [
            {
                "type": "bar",
                "name": "Revenue",
                "encode": {"x": "month", "y": "revenue"},
                "barMaxWidth": 42,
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


def breakdown_chart_spec(df: pd.DataFrame, dimension: str) -> dict:
    return {
        "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
        "dataset": {"source": df},
        "xAxis": {"type": "category", "name": dimension.title()},
        "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
        "series": [
            {
                "type": "bar",
                "name": "Revenue",
                "encode": {"x": dimension, "y": "revenue"},
            }
        ],
    }


@st.fragment(parallel=True)
def kpi_row(period: str, regions: list[str]) -> None:
    sales, targets = _load()
    sales, targets, _, _ = filter_data(sales, targets, period, regions)

    total_revenue = float(sales["revenue"].sum())
    total_target = float(targets["revenue_target"].sum())
    total_orders = int(sales["orders"].sum())
    attainment = total_revenue / total_target if total_target else None
    variance_pct = (
        (total_revenue / total_target - 1) * 100 if total_target else None
    )

    with st.container(horizontal=True):
        st.metric(
            "Revenue",
            format_currency(total_revenue),
            f"{variance_pct:+.1f}%" if variance_pct is not None else None,
            delta_description="vs target",
            help="Actual revenue for the selected period and regions.",
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric(
            "Target",
            format_currency(total_target),
            help="Total revenue target for the selected period and regions.",
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric(
            "Target attainment",
            f"{attainment:.1%}" if attainment is not None else "—",
            help="Actual revenue as a share of the revenue target.",
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric(
            "Orders",
            total_orders,
            format="localized",
            help="Total orders for the selected period and regions.",
            border=True,
            height=KPI_HEIGHT,
        )


@st.fragment(parallel=True)
def revenue_trend_chart(period: str, regions: list[str]) -> None:
    sales, targets = _load()
    sales, targets, start, end = filter_data(sales, targets, period, regions)
    trend = build_trend(sales, targets)
    total_revenue = float(trend["revenue"].sum())
    total_target = float(trend["target"].sum())
    st.echarts_chart(
        trend_chart_spec(trend),
        height=CHART_HEIGHT,
        alt=(
            f"Monthly revenue versus target from {start:%b %Y} to {end:%b %Y}: "
            f"{format_currency(total_revenue)} actual against "
            f"{format_currency(total_target)} target"
        ),
    )


@st.fragment(parallel=True)
def revenue_by_region_chart(period: str, regions: list[str]) -> None:
    sales, targets = _load()
    sales, _, _, _ = filter_data(sales, targets, period, regions)
    breakdown = build_region_breakdown(sales)
    if breakdown.empty:
        st.info("No sales match the selected filters.")
        return
    top = breakdown.iloc[0]
    st.echarts_chart(
        breakdown_chart_spec(breakdown, "region"),
        height=CHART_HEIGHT,
        alt=(
            f"Revenue by region for the selected filters, highest in "
            f"{top['region']} at {format_currency(top['revenue'])}"
        ),
    )


@st.fragment(parallel=True)
def revenue_by_category_chart(period: str, regions: list[str]) -> None:
    sales, targets = _load()
    sales, _, _, _ = filter_data(sales, targets, period, regions)
    breakdown = build_category_breakdown(sales)
    if breakdown.empty:
        st.info("No sales match the selected filters.")
        return
    top = breakdown.iloc[0]
    st.echarts_chart(
        breakdown_chart_spec(breakdown, "category"),
        height=CHART_HEIGHT,
        alt=(
            f"Revenue by product category for the selected filters, highest in "
            f"{top['category']} at {format_currency(top['revenue'])}"
        ),
    )


st.title("Sales overview", icon=":material/insights:", anchor=False)

with st.container(horizontal=True, vertical_alignment="bottom", gap="medium"):
    period = st.segmented_control(
        "Period",
        PERIOD_OPTIONS,
        default="12M",
        required=True,
        key="period",
        bind="query-params",
    )
    regions = st.pills(
        "Regions",
        REGIONS,
        default=REGIONS,
        selection_mode="multi",
        key="regions",
        bind="query-params",
        help="Leave empty to include all regions.",
    )

period = period or "12M"
selected_regions = _selected_regions(regions)
period_summary = (
    f"Last {PERIOD_MONTHS[period]} months"
    if period in PERIOD_MONTHS
    else "All available months"
)
regions_summary = (
    "All regions"
    if len(selected_regions) == len(REGIONS)
    else ", ".join(selected_regions)
)
st.caption(f"{period_summary} · {regions_summary}")

with st.skeleton(height=KPI_HEIGHT):
    kpi_row(period, selected_regions)

with st.card(
    "Revenue trend vs target",
    icon=":material/trending_up:",
    caption="Monthly actual revenue against target",
    help="Monthly revenue and target totals for the selected period and regions.",
) as card:
    card.header_extras.download_button(
        "Download CSV",
        data=lambda: trend_csv(period, selected_regions),
        file_name=f"revenue_trend_{period.lower()}.csv",
        mime="text/csv",
        icon=":material/download:",
        type="tertiary",
        key="download_trend",
        on_click="ignore",
    )
    with st.skeleton(height=CHART_HEIGHT):
        revenue_trend_chart(period, selected_regions)

region_col, category_col = st.columns(2, gap="medium")

with region_col:
    with st.card(
        "Revenue by region",
        icon=":material/map:",
        caption="Selected period and regions, highest first",
        help="Revenue totals by region for the selected period.",
    ) as card:
        card.header_extras.download_button(
            "Download CSV",
            data=lambda: region_csv(period, selected_regions),
            file_name=f"revenue_by_region_{period.lower()}.csv",
            mime="text/csv",
            icon=":material/download:",
            type="tertiary",
            key="download_region",
            on_click="ignore",
        )
        with st.skeleton(height=CHART_HEIGHT):
            revenue_by_region_chart(period, selected_regions)

with category_col:
    with st.card(
        "Revenue by category",
        icon=":material/category:",
        caption="Selected period and regions, highest first",
        help="Revenue totals by product category for the selected period.",
    ) as card:
        card.header_extras.download_button(
            "Download CSV",
            data=lambda: category_csv(period, selected_regions),
            file_name=f"revenue_by_category_{period.lower()}.csv",
            mime="text/csv",
            icon=":material/download:",
            type="tertiary",
            key="download_category",
            on_click="ignore",
        )
        with st.skeleton(height=CHART_HEIGHT):
            revenue_by_category_chart(period, selected_regions)
