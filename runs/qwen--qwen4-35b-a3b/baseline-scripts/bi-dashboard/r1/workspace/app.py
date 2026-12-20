"""Sales dashboard: headline KPIs vs. target, revenue trend, and breakdowns.

The warehouse queries are slow, so the layout paints first: the main script
draws every card frame and an ``st.skeleton`` at its final size, and each card
body loads inside a ``@st.fragment(parallel=True)`` so the two warehouse
queries overlap. The source data is cached with ``@st.cache_data``; the period
and region filters are applied cheaply outside the cache and bound to the URL
with ``bind="query-params"``, so any view can be shared as a link.
"""

from dataclasses import dataclass
from datetime import date

import pandas as pd
import streamlit as st

from warehouse import REGIONS, daily_sales, monthly_targets

PERIODS = {"3M": 3, "6M": 6, "12M": 12, "All": None}
DEFAULT_PERIOD = "12M"

# Each skeleton gets the height of the content that replaces it, so nothing
# moves when the data arrives.
KPI_HEIGHT = 186
TREND_HEIGHT = 340
BREAKDOWN_HEIGHT = 320


@dataclass(frozen=True)
class Filters:
    """The page's global filters, read from the toolbar widgets."""

    period: str
    regions: tuple[str, ...]

    @property
    def months(self) -> int | None:
        return PERIODS[self.period]

    @property
    def selected_regions(self) -> list[str]:
        return list(self.regions) or REGIONS

    def describe(self) -> str:
        regions = "All regions" if not self.regions else ", ".join(self.regions)
        period = "all time" if self.months is None else f"last {self.months} months"
        return f"{regions} · {period}"


# =============================================================================
# Data
# =============================================================================


@st.cache_data(ttl="15m", show_spinner="Loading sales from the warehouse...")
def load_sales() -> pd.DataFrame:
    """Load the full sales history once; filters are applied outside the cache."""
    last_day = (
        pd.Timestamp(date.today()).to_period("M").to_timestamp() - pd.Timedelta(days=1)
    )
    return daily_sales(date(2025, 1, 1), last_day.date())


@st.cache_data(ttl="15m", show_spinner="Loading targets from the warehouse...")
def load_targets() -> pd.DataFrame:
    return monthly_targets()


def filtered_sales(filters: Filters) -> pd.DataFrame:
    return load_sales().query("region in @filters.selected_regions")


def windows(sales: pd.DataFrame, months: int | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Rows in the selected period, and rows in the equal period before it."""
    if months is None:
        return sales, sales.iloc[0:0]
    start = sales["date"].max().to_period("M").to_timestamp() - pd.DateOffset(
        months=months - 1
    )
    prev_start = start - pd.DateOffset(months=months)
    return (
        sales[sales["date"] >= start],
        sales[(sales["date"] >= prev_start) & (sales["date"] < start)],
    )


def monthly_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Revenue, orders, and average order value per month."""
    monthly = (
        df.groupby(df["date"].dt.to_period("M").dt.to_timestamp(), as_index=False)
        .agg(revenue=("revenue", "sum"), orders=("orders", "sum"), units=("units", "sum"))
        .rename(columns={"date": "month"})
    )
    monthly["aov"] = monthly["revenue"] / monthly["orders"]
    return monthly


def monthly_with_target(filters: Filters) -> pd.DataFrame:
    cur, _ = windows(filtered_sales(filters), filters.months)
    monthly = monthly_summary(cur)
    targets = load_targets()
    targets = targets[targets["region"].isin(filters.selected_regions)]
    targets = targets[targets["month"].isin(monthly["month"])]
    monthly["target"] = monthly["month"].map(
        targets.groupby("month")["revenue_target"].sum()
    )
    return monthly


def region_breakdown(filters: Filters) -> pd.DataFrame:
    cur, _ = windows(filtered_sales(filters), filters.months)
    return (
        cur.groupby("region", as_index=False)
        .agg(revenue=("revenue", "sum"), orders=("orders", "sum"))
        .sort_values("revenue", ascending=False)
    )


def category_breakdown(filters: Filters) -> pd.DataFrame:
    cur, _ = windows(filtered_sales(filters), filters.months)
    return (
        cur.groupby("category", as_index=False)
        .agg(revenue=("revenue", "sum"), orders=("orders", "sum"))
        .sort_values("revenue", ascending=False)
    )


# =============================================================================
# Helpers
# =============================================================================


def money(amount: float) -> str:
    if amount >= 1_000_000:
        return f"${amount / 1_000_000:,.1f}M"
    return f"${amount:,.0f}"


def pct_change(current: float, previous: float | None) -> str | None:
    if not previous:
        return None
    return f"{current / previous - 1:+.1%}"


def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode()


# The download callables run only on click, after the cached data exists.
def download_monthly(filters: Filters) -> bytes:
    return csv_bytes(monthly_with_target(filters))


def download_regions(filters: Filters) -> bytes:
    return csv_bytes(region_breakdown(filters))


def download_categories(filters: Filters) -> bytes:
    return csv_bytes(category_breakdown(filters))


def reset_filters() -> None:
    # Assign the keys instead of deleting them: deleting doesn't update the
    # browser, and a bound widget would read its old value back from the URL.
    st.session_state.period = DEFAULT_PERIOD
    st.session_state.regions = []


# =============================================================================
# Card bodies — one parallel fragment per card, so the queries overlap
# =============================================================================


@st.fragment(parallel=True)
def kpi_row(filters: Filters) -> None:
    cur, prev = windows(filtered_sales(filters), filters.months)
    monthly = monthly_summary(cur)
    prev_monthly = monthly_summary(prev)
    targets = load_targets()
    targets = targets[targets["region"].isin(filters.selected_regions)]
    target = targets[targets["month"].isin(monthly["month"])]["revenue_target"].sum()

    revenue = cur["revenue"].sum()
    orders = cur["orders"].sum()
    units = cur["units"].sum()
    aov = revenue / orders if orders else 0.0
    prev_aov = (
        prev["revenue"].sum() / prev["orders"].sum() if prev["orders"].sum() else None
    )

    with st.container(horizontal=True):
        st.metric(
            "Revenue",
            money(revenue),
            pct_change(revenue, target),
            delta_description="vs. target",
            chart_data=monthly["revenue"],
            chart_type="area",
            icon=":material/payments:",
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric(
            "Orders",
            f"{orders:,.0f}",
            pct_change(orders, prev["orders"].sum()),
            delta_description="vs. previous period",
            chart_data=monthly["orders"],
            chart_type="bar",
            icon=":material/receipt_long:",
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric(
            "Units",
            f"{units:,.0f}",
            pct_change(units, prev["units"].sum()),
            delta_description="vs. previous period",
            chart_data=monthly["units"],
            chart_type="bar",
            icon=":material/inventory_2:",
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric(
            "Avg order value",
            money(aov),
            pct_change(aov, prev_aov),
            delta_description="vs. previous period",
            chart_data=monthly["aov"],
            chart_type="line",
            icon=":material/shopping_cart:",
            border=True,
            height=KPI_HEIGHT,
        )


@st.fragment(parallel=True)
def trend_body(filters: Filters) -> None:
    monthly = monthly_with_target(filters)
    st.echarts_chart(
        {
            "legend": {},
            "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
            "dataset": {
                "source": monthly.assign(
                    month=monthly["month"].dt.strftime("%b %Y")
                )[["month", "revenue", "target"]]
            },
            "xAxis": {"type": "category"},
            "yAxis": {},
            "series": [
                {
                    "type": "bar",
                    "name": "Revenue",
                    "encode": {"x": "month", "y": "revenue", "tooltip": "revenue"},
                },
                {
                    "type": "line",
                    "name": "Target",
                    "encode": {"x": "month", "y": "target", "tooltip": "target"},
                },
            ],
        },
        height=TREND_HEIGHT,
        alt="Monthly revenue against the monthly revenue target",
    )


@st.fragment(parallel=True)
def region_body(filters: Filters) -> None:
    by_region = region_breakdown(filters)
    st.echarts_chart(
        {
            "tooltip": {"valueFormatter": "dollar"},
            "dataset": {"source": by_region[["region", "revenue"]]},
            "xAxis": {"type": "category"},
            "yAxis": {},
            "series": [{"type": "bar", "encode": {"x": "region", "y": "revenue"}}],
        },
        height=BREAKDOWN_HEIGHT,
        alt="Total revenue by region in the selected period",
    )


@st.fragment(parallel=True)
def category_body(filters: Filters) -> None:
    by_category = category_breakdown(filters)
    st.echarts_chart(
        {
            "legend": {},
            "tooltip": {"valueFormatter": "dollar"},
            "dataset": {"source": by_category[["category", "revenue"]]},
            "series": [
                {
                    "type": "pie",
                    "radius": ["45%", "70%"],
                    "encode": {"itemName": "category", "value": "revenue"},
                    "label": {"formatter": "{b}: {d}%"},
                }
            ],
        },
        height=BREAKDOWN_HEIGHT,
        alt="Share of revenue by product category in the selected period",
    )


# =============================================================================
# Page layout — drawn top to bottom before any slow work starts
# =============================================================================

st.set_page_config(
    page_title="Sales dashboard", page_icon=":material/insights:", layout="wide"
)

with st.container(horizontal=True, vertical_alignment="center"):
    with st.container(gap=None):
        st.title("Sales dashboard", icon=":material/insights:", anchor=False)
    st.button(
        "Reset", icon=":material/restart_alt:", type="tertiary", on_click=reset_filters
    )

with st.container(horizontal=True, vertical_alignment="center"):
    period = st.segmented_control(
        "Period",
        list(PERIODS),
        default=DEFAULT_PERIOD,
        required=True,
        key="period",
        bind="query-params",
        label_visibility="collapsed",
    )
    with st.popover("Filters", icon=":material/tune:", size="medium"):
        regions = st.pills(
            "Regions",
            REGIONS,
            selection_mode="multi",
            key="regions",
            bind="query-params",
            help="Leave empty to include all regions.",
        )

filters = Filters(period=period, regions=tuple(regions or ()))
st.caption(filters.describe())

st.subheader("Headline numbers", anchor=False)
with st.skeleton(height=KPI_HEIGHT):
    kpi_row(filters)

with st.card(
    "Revenue trend",
    icon=":material/trending_up:",
    caption="Monthly revenue against the monthly target",
) as card:
    card.header_extras.download_button(
        "",
        data=lambda: download_monthly(filters),
        file_name="monthly_revenue_vs_target.csv",
        mime="text/csv",
        icon=":material/download:",
        help="Download the monthly revenue and target behind this chart",
        on_click="ignore",
    )
    with st.skeleton(height=TREND_HEIGHT):
        trend_body(filters)

region_col, category_col = st.columns(2)
with region_col.card(
    "Revenue by region", icon=":material/map:", caption="Total revenue per region"
) as card:
    card.header_extras.download_button(
        "",
        data=lambda: download_regions(filters),
        file_name="revenue_by_region.csv",
        mime="text/csv",
        icon=":material/download:",
        help="Download the revenue by region behind this chart",
        on_click="ignore",
    )
    with st.skeleton(height=BREAKDOWN_HEIGHT):
        region_body(filters)

with category_col.card(
    "Revenue by category",
    icon=":material/category:",
    caption="Share of revenue per product category",
) as card:
    card.header_extras.download_button(
        "",
        data=lambda: download_categories(filters),
        file_name="revenue_by_category.csv",
        mime="text/csv",
        icon=":material/download:",
        help="Download the revenue by category behind this chart",
        on_click="ignore",
    )
    with st.skeleton(height=BREAKDOWN_HEIGHT):
        category_body(filters)