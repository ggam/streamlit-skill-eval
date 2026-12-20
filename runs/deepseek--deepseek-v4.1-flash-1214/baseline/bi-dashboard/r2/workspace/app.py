from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from warehouse import REGIONS, daily_sales, monthly_targets

st.set_page_config(
    page_title="Sales performance dashboard",
    page_icon=":material/insights:",
    layout="wide",
)

DATA_START = date(2025, 1, 1)
PERIODS = {
    "3M": 3,
    "6M": 6,
    "12M": 12,
    "All": None,
}
PERIOD_LABELS = {
    "3M": "Last 3 months",
    "6M": "Last 6 months",
    "12M": "Last 12 months",
    "All": "All time",
}
DEFAULT_PERIOD = "12M"

KPI_HEIGHT = 132
CHART_HEIGHT = 340


# =============================================================================
# Cached warehouse loads
# =============================================================================


def _last_full_month_end(today: date | None = None) -> date:
    today = today or date.today()
    return today.replace(day=1) - timedelta(days=1)


@st.cache_data(
    ttl="15m",
    refresh_mode="background",
    show_spinner="Loading sales from the warehouse…",
)
def load_sales() -> pd.DataFrame:
    """Load the full available sales history once, then filter in memory."""
    return daily_sales(DATA_START, _last_full_month_end())


@st.cache_data(
    ttl="15m",
    refresh_mode="background",
    show_spinner="Loading targets from the warehouse…",
)
def load_targets() -> pd.DataFrame:
    """Load monthly regional revenue targets."""
    return monthly_targets()


# =============================================================================
# Data helpers
# =============================================================================


def period_bounds(sales: pd.DataFrame, period: str) -> tuple[pd.Timestamp, pd.Timestamp] | None:
    """Return the first and last date of the selected period.

    Periods are whole months ending with the latest full month in the data.
    """
    if sales.empty:
        return None
    end = sales["date"].max().normalize()
    months = PERIODS[period]
    if months is None:
        start = sales["date"].min().normalize()
    else:
        start = end.replace(day=1) - pd.DateOffset(months=months - 1)
    return start.normalize(), end


def filter_sales(
    sales: pd.DataFrame, period: str, regions: list[str]
) -> pd.DataFrame:
    bounds = period_bounds(sales, period)
    if bounds is None:
        return sales.iloc[0:0]
    start, end = bounds
    in_window = (sales["date"] >= start) & (sales["date"] <= end)
    return sales.loc[in_window & sales["region"].isin(regions)].copy()


def period_target(
    targets: pd.DataFrame,
    sales: pd.DataFrame,
    period: str,
    regions: list[str],
) -> float | None:
    bounds = period_bounds(sales, period)
    if bounds is None or targets.empty:
        return None
    start, end = bounds
    start_month = start.to_period("M").to_timestamp()
    end_month = end.to_period("M").to_timestamp()
    in_window = (targets["month"] >= start_month) & (targets["month"] <= end_month)
    selected = targets.loc[in_window & targets["region"].isin(regions)]
    if selected.empty:
        return None
    return float(selected["revenue_target"].sum())


def build_trend(sales: pd.DataFrame) -> pd.DataFrame:
    if sales.empty:
        return pd.DataFrame(
            {
                "date": pd.Series(dtype="datetime64[ns]"),
                "revenue": pd.Series(dtype="float64"),
                "revenue_7d_avg": pd.Series(dtype="float64"),
            }
        )
    daily = sales.groupby("date", as_index=False)["revenue"].sum()
    daily = (
        daily.set_index("date")
        .asfreq("D", fill_value=0.0)
        .reset_index()
        .sort_values("date")
    )
    daily["revenue"] = daily["revenue"].round(2)
    daily["revenue_7d_avg"] = daily["revenue"].rolling(7, min_periods=1).mean().round(2)
    return daily


def build_breakdown(sales: pd.DataFrame, dimension: str) -> pd.DataFrame:
    columns = ["revenue", "orders", "units"]
    grouped = (
        sales.groupby(dimension, as_index=False)[columns]
        .sum()
        .sort_values("revenue", ascending=False)
        .reset_index(drop=True)
    )
    total = grouped["revenue"].sum()
    grouped["revenue_share_pct"] = (
        (grouped["revenue"] / total * 100).round(1) if total else 0.0
    )
    grouped["revenue"] = grouped["revenue"].round(2)
    return grouped


# =============================================================================
# Formatting and downloads
# =============================================================================


def money(value: float) -> str:
    value = float(value)
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:,.2f}M"
    if abs(value) >= 1_000:
        return f"${value / 1_000:,.1f}K"
    return f"${value:,.0f}"


def signed_money(value: float) -> str:
    sign = "+" if value >= 0 else "-"
    return f"{sign}{money(abs(value))}"


def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def export_trend_csv(period: str, regions: list[str]) -> bytes:
    return csv_bytes(build_trend(filter_sales(load_sales(), period, regions)))


def export_region_csv(period: str, regions: list[str]) -> bytes:
    return csv_bytes(build_breakdown(filter_sales(load_sales(), period, regions), "region"))


def export_category_csv(period: str, regions: list[str]) -> bytes:
    return csv_bytes(build_breakdown(filter_sales(load_sales(), period, regions), "category"))


# =============================================================================
# Cards (parallel fragments load concurrently on a full app rerun)
# =============================================================================


@st.fragment(parallel=True)
def kpi_row(period: str, regions: list[str]) -> None:
    # Start the target query first so it overlaps the sales queries in the
    # other cards, then read the shared cached sales result.
    targets = load_targets()
    sales = load_sales()
    selected = filter_sales(sales, period, regions)
    actual = float(selected["revenue"].sum())
    target = period_target(targets, sales, period, regions)
    orders = int(selected["orders"].sum())

    with st.grid(4, gap="medium"):
        st.metric(
            "Revenue",
            money(actual),
            f"{actual / target - 1:+.1%}" if target else None,
            delta_description="vs. target",
            border=True,
            height=KPI_HEIGHT,
            help="Revenue for the selected period and regions, compared with the sum of monthly regional targets.",
        )
        st.metric(
            "Revenue target",
            money(target) if target is not None else "—",
            border=True,
            height=KPI_HEIGHT,
            help="Sum of monthly revenue targets for the selected period and regions.",
        )
        st.metric(
            "Variance to target",
            signed_money(actual - target) if target is not None else "—",
            border=True,
            height=KPI_HEIGHT,
            help="Actual revenue minus the revenue target for the selected period and regions.",
        )
        st.metric(
            "Orders",
            f"{orders:,}",
            border=True,
            height=KPI_HEIGHT,
            help="Total orders for the selected period and regions.",
        )


@st.fragment(parallel=True)
def trend_card(period: str, regions: list[str]) -> None:
    daily = build_trend(filter_sales(load_sales(), period, regions))
    if daily.empty:
        st.info("No sales data matches the selected filters.", icon=":material/info:")
        return

    start = daily["date"].min()
    end = daily["date"].max()
    first_avg = daily["revenue_7d_avg"].iloc[0]
    last_avg = daily["revenue_7d_avg"].iloc[-1]
    if first_avg:
        change = last_avg / first_avg - 1
        trend_text = f"7-day average {'up' if change >= 0 else 'down'} {abs(change):.1%} over the period"
    else:
        trend_text = f"latest 7-day average {money(last_avg)}"

    option = {
        "dataset": {"source": daily},
        "legend": {},
        "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
        "xAxis": {"type": "time"},
        "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
        "dataZoom": [{"type": "inside"}, {"type": "slider"}],
        "series": [
            {
                "type": "line",
                "name": "Daily revenue",
                "encode": {"x": "date", "y": "revenue"},
                "showSymbol": False,
                "areaStyle": {"opacity": 0.12},
            },
            {
                "type": "line",
                "name": "7-day average",
                "encode": {"x": "date", "y": "revenue_7d_avg"},
                "showSymbol": False,
                "lineStyle": {"width": 2},
            },
        ],
    }
    st.echarts_chart(
        option,
        height=CHART_HEIGHT,
        key="revenue_trend_chart",
        alt=f"Daily revenue from {start:%b %d, %Y} to {end:%b %d, %Y}; {trend_text}.",
    )


@st.fragment(parallel=True)
def region_card(period: str, regions: list[str]) -> None:
    breakdown = build_breakdown(
        filter_sales(load_sales(), period, regions), "region"
    )
    if breakdown.empty:
        st.info("No regional sales match the selected filters.", icon=":material/info:")
        return

    top = breakdown.iloc[0]
    # Ascending order puts the largest bar at the top of a horizontal chart.
    chart_data = breakdown.sort_values("revenue", ascending=True)
    option = {
        "dataset": {"source": chart_data},
        "tooltip": {
            "trigger": "axis",
            "axisPointer": {"type": "shadow"},
            "valueFormatter": "dollar",
        },
        "xAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
        "yAxis": {"type": "category", "axisLabel": {"interval": 0}},
        "series": [
            {
                "type": "bar",
                "name": "Revenue",
                "encode": {"x": "revenue", "y": "region"},
            }
        ],
    }
    st.echarts_chart(
        option,
        height=CHART_HEIGHT,
        key="revenue_region_chart",
        alt=(
            f"Revenue by region, {PERIOD_LABELS[period].lower()}; "
            f"{top['region']} highest at {money(top['revenue'])}."
        ),
    )


@st.fragment(parallel=True)
def category_card(period: str, regions: list[str]) -> None:
    breakdown = build_breakdown(
        filter_sales(load_sales(), period, regions), "category"
    )
    if breakdown.empty:
        st.info("No category sales match the selected filters.", icon=":material/info:")
        return

    top = breakdown.iloc[0]
    option = {
        "dataset": {"source": breakdown},
        "tooltip": {
            "trigger": "axis",
            "axisPointer": {"type": "shadow"},
            "valueFormatter": "dollar",
        },
        "xAxis": {"type": "category", "axisLabel": {"interval": 0}},
        "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
        "series": [
            {
                "type": "bar",
                "name": "Revenue",
                "encode": {"x": "category", "y": "revenue"},
            }
        ],
    }
    st.echarts_chart(
        option,
        height=CHART_HEIGHT,
        key="revenue_category_chart",
        alt=(
            f"Revenue by product category, {PERIOD_LABELS[period].lower()}; "
            f"{top['category']} highest at {money(top['revenue'])}."
        ),
    )


# =============================================================================
# Page layout
# =============================================================================


def reset_filters() -> None:
    # Assigning the keys resets the widgets and their URL query parameters.
    st.session_state["period"] = DEFAULT_PERIOD
    st.session_state["regions"] = []


with st.container(horizontal=True, vertical_alignment="center"):
    with st.container(gap=None):
        st.title("Sales performance", icon=":material/insights:", anchor=False)
        summary = st.empty()
    st.button(
        "Reset filters",
        icon=":material/restart_alt:",
        type="tertiary",
        on_click=reset_filters,
    )

with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
    period = st.segmented_control(
        "Period",
        list(PERIODS),
        default=DEFAULT_PERIOD,
        required=True,
        key="period",
        bind="query-params",
        label_visibility="collapsed",
    )
    selected_regions = st.pills(
        "Regions",
        REGIONS,
        selection_mode="multi",
        key="regions",
        bind="query-params",
        label_visibility="collapsed",
        help="Leave empty to include all regions.",
    )

regions = [r for r in (selected_regions or []) if r in REGIONS] or REGIONS
region_summary = (
    "All regions"
    if len(regions) == len(REGIONS)
    else ", ".join(region for region in REGIONS if region in regions)
)
summary.caption(
    f"{PERIOD_LABELS[period]} · {region_summary} · Copy the page URL to share this exact view."
)

# The main script draws every card frame and skeleton first. Each parallel
# fragment then fills its slot, so the page keeps its layout while the slow
# warehouse queries run.
with st.skeleton(height=KPI_HEIGHT):
    kpi_row(period, regions)

with st.card(
    "Revenue trend",
    icon=":material/show_chart:",
    caption="Daily revenue with a 7-day moving average",
) as card:
    card.header_extras.download_button(
        "Download CSV",
        data=lambda: export_trend_csv(period, regions),
        file_name="revenue_trend.csv",
        mime="text/csv",
        icon=":material/download:",
        key="download_trend",
        on_click="ignore",
    )
    with st.skeleton(height=CHART_HEIGHT):
        trend_card(period, regions)

region_col, category_col = st.columns(2)
with region_col.card(
    "Revenue by region",
    icon=":material/location_on:",
    caption="Revenue for the selected regions",
) as card:
    card.header_extras.download_button(
        "Download CSV",
        data=lambda: export_region_csv(period, regions),
        file_name="revenue_by_region.csv",
        mime="text/csv",
        icon=":material/download:",
        key="download_region",
        on_click="ignore",
    )
    with st.skeleton(height=CHART_HEIGHT):
        region_card(period, regions)

with category_col.card(
    "Revenue by category",
    icon=":material/category:",
    caption="Revenue by product category",
) as card:
    card.header_extras.download_button(
        "Download CSV",
        data=lambda: export_category_csv(period, regions),
        file_name="revenue_by_category.csv",
        mime="text/csv",
        icon=":material/download:",
        key="download_category",
        on_click="ignore",
    )
    with st.skeleton(height=CHART_HEIGHT):
        category_card(period, regions)
