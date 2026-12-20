"""Sales dashboard for leadership.

- Headline KPIs (revenue vs target, orders, units) with sparklines
- Monthly revenue trend against target
- Revenue breakdowns by region (actual vs target) and by product category
- Period and region filters bound to the URL, so views can be shared
- CSV download behind every chart
- Layout-first loading: cached warehouse loaders run as parallel fragments
  inside ``st.skeleton`` slots, so the page paints immediately and each card
  fills in as its data arrives
"""

from __future__ import annotations

from datetime import date
from functools import partial
from typing import Literal

import pandas as pd
import streamlit as st

from warehouse import CATEGORIES, REGIONS, daily_sales, monthly_targets

st.set_page_config(
    page_title="Sales dashboard",
    page_icon=":material/insights:",
    layout="wide",
)

DATA_START = date(2025, 1, 1)
PERIODS = ["3M", "6M", "12M", "All"]
DEFAULT_PERIOD = "12M"

# Each skeleton matches the height of the content that replaces it, so nothing
# moves when the data arrives.
KPI_HEIGHT = 184
CHART_HEIGHT = 320

# KPI key -> (label, icon, sparkline type, warehouse column).
KPIS: dict[str, tuple[str, str, Literal["line", "bar", "area"], str]] = {
    "revenue": ("Revenue", ":material/payments:", "area", "revenue"),
    "orders": ("Orders", ":material/shopping_bag:", "bar", "orders"),
    "units": ("Units sold", ":material/inventory:", "bar", "units"),
}


# =============================================================================
# Cached warehouse loaders and cheap filtering
# =============================================================================


@st.cache_data(ttl="15m")
def load_sales() -> pd.DataFrame:
    """The full daily sales table. Interactive filters run outside the cache."""
    return daily_sales(DATA_START, date.today())


@st.cache_data(ttl="15m")
def load_targets() -> pd.DataFrame:
    """Monthly revenue targets per region."""
    return monthly_targets()


def period_range(period: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    """First and last day of the period: the last full months, ending last month."""
    end = pd.Timestamp.today().normalize().replace(day=1) - pd.Timedelta(days=1)
    if period == "All":
        return pd.Timestamp(DATA_START), end
    return end.replace(day=1) - pd.DateOffset(months=int(period[:-1]) - 1), end


def apply_filters(
    period: str, regions: list[str]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Sales and targets for the period and regions; empty regions means all."""
    start, end = period_range(period)
    sales = load_sales().loc[lambda df: df["date"].between(start, end)]
    targets = load_targets().loc[lambda df: df["month"].between(start, end)]
    if regions:
        sales = sales.loc[sales["region"].isin(regions)]
        targets = targets.loc[targets["region"].isin(regions)]
    return sales, targets


def previous_period(period: str) -> tuple[pd.Timestamp, pd.Timestamp] | None:
    """The equally long period right before the current one, if it exists."""
    if period == "All":
        return None
    start, _ = period_range(period)
    months = int(period[:-1])
    return start - pd.DateOffset(months=months), start - pd.Timedelta(days=1)


# =============================================================================
# Aggregations for the KPIs and charts (cheap; run on cached data)
# =============================================================================


def monthly_totals(sales: pd.DataFrame, column: str) -> pd.Series:
    """Monthly sums of a sales column, for the KPI sparklines."""
    return sales.groupby(pd.Grouper(key="date", freq="MS"))[column].sum()


def trend_data(sales: pd.DataFrame, targets: pd.DataFrame) -> pd.DataFrame:
    """Revenue and target per month."""
    monthly = monthly_totals(sales, "revenue").rename("Revenue").reset_index()
    monthly_target = (
        targets.groupby("month")["revenue_target"].sum().rename("Target").reset_index()
    )
    return (
        monthly.merge(monthly_target, left_on="date", right_on="month", how="outer")
        .drop(columns="month")
        .sort_values("date")
    )


def region_data(sales: pd.DataFrame, targets: pd.DataFrame, regions: list[str]):
    """Revenue and target per region, in a stable order."""
    order = regions if regions else REGIONS
    revenue = sales.groupby("region")["revenue"].sum()
    target = targets.groupby("region")["revenue_target"].sum()
    return pd.DataFrame(
        {
            "region": order,
            "Revenue": revenue.reindex(order).fillna(0).to_numpy(),
            "Target": target.reindex(order).fillna(0).to_numpy(),
        }
    )


def category_data(sales: pd.DataFrame) -> pd.DataFrame:
    """Revenue per product category."""
    revenue = sales.groupby("category")["revenue"].sum()
    return pd.DataFrame(
        {
            "category": CATEGORIES,
            "Revenue": revenue.reindex(CATEGORIES).fillna(0).to_numpy(),
        }
    )


# =============================================================================
# CSV downloads (deferred: only run when the button is clicked)
# =============================================================================


def trend_export(period: str, regions: list[str]) -> bytes:
    sales, targets = apply_filters(period, regions)
    return trend_data(sales, targets).to_csv(index=False).encode()


def region_export(period: str, regions: list[str]) -> bytes:
    sales, targets = apply_filters(period, regions)
    return region_data(sales, targets, regions).to_csv(index=False).encode()


def category_export(period: str, regions: list[str]) -> bytes:
    sales, _ = apply_filters(period, regions)
    return category_data(sales).to_csv(index=False).encode()


# =============================================================================
# ECharts options
# =============================================================================


def trend_chart(data: pd.DataFrame) -> dict:
    return {
        "legend": {},
        "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
        "dataset": {"source": data},
        "xAxis": {"type": "time"},
        "yAxis": {},
        "series": [
            {"type": "bar", "encode": {"x": "date", "y": "Revenue"}},
            {
                "type": "line",
                "encode": {"x": "date", "y": "Target"},
                "showSymbol": False,
            },
        ],
    }


def region_chart(data: pd.DataFrame) -> dict:
    return {
        "legend": {},
        "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
        "dataset": {"source": data},
        "xAxis": {"type": "category"},
        "yAxis": {},
        "series": [
            {"type": "bar", "encode": {"x": "region", "y": "Revenue"}},
            {"type": "bar", "encode": {"x": "region", "y": "Target"}},
        ],
    }


def category_chart(data: pd.DataFrame) -> dict:
    return {
        "tooltip": {"valueFormatter": "dollar"},
        "dataset": {"source": data},
        "xAxis": {"type": "category"},
        "yAxis": {},
        "series": [{"type": "bar", "encode": {"x": "category", "y": "Revenue"}}],
    }


# =============================================================================
# Fragments: KPIs and charts load concurrently inside their skeletons
# =============================================================================


@st.fragment(parallel=True)
def kpi_card(kpi_key: str) -> None:
    label, icon, chart_type, column = KPIS[kpi_key]
    period = st.session_state.period
    regions = st.session_state.regions or []
    sales, targets = apply_filters(period, regions)
    value = sales[column].sum()

    if kpi_key == "revenue":
        target = targets["revenue_target"].sum()
        delta = f"{value / target - 1:+.1%}" if target else None
        description = "vs target"
        help_text = "Total revenue in the selected period, compared with its target."
    else:
        previous = previous_period(period)
        delta = None
        description = f"vs prior {period}"
        help_text = f"Total {column} in the selected period."
        if previous is not None:
            prev_start, prev_end = previous
            prev = load_sales().loc[
                lambda df: df["date"].between(prev_start, prev_end)
            ]
            if regions:
                prev = prev.loc[prev["region"].isin(regions)]
            prev_value = prev[column].sum()
            if prev_value:
                delta = f"{value / prev_value - 1:+.1%}"

    st.metric(
        label,
        f"${value:,.0f}" if kpi_key == "revenue" else f"{value:,.0f}",
        delta,
        delta_description=description,
        chart_data=monthly_totals(sales, column),
        chart_type=chart_type,
        icon=icon,
        border=True,
        height=KPI_HEIGHT,
        help=help_text,
    )


@st.fragment(parallel=True)
def trend_fragment() -> None:
    sales, targets = apply_filters(
        st.session_state.period, st.session_state.regions or []
    )
    st.echarts_chart(
        trend_chart(trend_data(sales, targets)),
        height=CHART_HEIGHT,
        alt="How monthly revenue tracked its target over the selected period",
    )


@st.fragment(parallel=True)
def region_fragment() -> None:
    regions = st.session_state.regions or []
    sales, targets = apply_filters(st.session_state.period, regions)
    st.echarts_chart(
        region_chart(region_data(sales, targets, regions)),
        height=CHART_HEIGHT,
        alt="Which regions are ahead of or behind their revenue target",
    )


@st.fragment(parallel=True)
def category_fragment() -> None:
    sales, _ = apply_filters(st.session_state.period, st.session_state.regions or [])
    st.echarts_chart(
        category_chart(category_data(sales)),
        height=CHART_HEIGHT,
        alt="Which product categories bring in the most revenue",
    )


# =============================================================================
# Page layout
# =============================================================================


def reset_filters() -> None:
    # Assigning the keys in a callback resets the bound widgets and the URL.
    st.session_state.period = DEFAULT_PERIOD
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
        default=DEFAULT_PERIOD,
        required=True,
        key="period",
        bind="query-params",
        label_visibility="collapsed",
    )
    regions = st.pills(
        "Regions",
        REGIONS,
        selection_mode="multi",
        key="regions",
        bind="query-params",
        help="Leave empty to include all regions.",
    )

# Summarize the active filters so a shared link reads clearly.
start, end = period_range(period)
active_regions = "All regions" if not regions else ", ".join(regions)
st.caption(f"{start:%b %Y} – {end:%b %Y} · {active_regions}")

# KPI row: the main script draws each skeleton, so the row has its final size
# from the first paint; each metric replaces its skeleton when data arrives.
with st.container(horizontal=True):
    for kpi_key in KPIS:
        with st.skeleton(height=KPI_HEIGHT):
            kpi_card(kpi_key)

# Revenue trend, full width. The download button is deferred, so it renders
# before the data loads and the CSV is built only on click.
with st.card(
    "Revenue trend",
    icon=":material/trending_up:",
    caption="Monthly revenue against target",
) as card:
    card.header_extras.download_button(
        "",
        icon=":material/download:",
        help="Download the monthly revenue and target behind this chart as CSV",
        data=partial(trend_export, period, regions or []),
        file_name=f"revenue_trend_{period.lower()}.csv",
        mime="text/csv",
        on_click="ignore",
    )
    with st.skeleton(height=CHART_HEIGHT):
        trend_fragment()

# Breakdowns side by side; the grid drops to one column on narrow screens.
with st.grid(2):
    with st.card(
        "Revenue by region",
        icon=":material/map:",
        caption="Actual revenue against target",
    ) as card:
        card.header_extras.download_button(
            "",
            icon=":material/download:",
            help="Download revenue and target by region as CSV",
            data=partial(region_export, period, regions or []),
            file_name=f"revenue_by_region_{period.lower()}.csv",
            mime="text/csv",
            on_click="ignore",
        )
        with st.skeleton(height=CHART_HEIGHT):
            region_fragment()

    with st.card(
        "Revenue by category",
        icon=":material/category:",
        caption="Product category mix",
    ) as card:
        card.header_extras.download_button(
            "",
            icon=":material/download:",
            help="Download revenue by product category as CSV",
            data=partial(category_export, period, regions or []),
            file_name=f"revenue_by_category_{period.lower()}.csv",
            mime="text/csv",
            on_click="ignore",
        )
        with st.skeleton(height=CHART_HEIGHT):
            category_fragment()