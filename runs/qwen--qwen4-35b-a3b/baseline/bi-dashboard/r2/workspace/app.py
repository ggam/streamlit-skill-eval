"""Sales dashboard: KPIs vs target, revenue trend, region and category breakdowns.

- Period and region filters are bound to the URL (``bind="query-params"``), so
  every view can be shared as a link.
- The slow warehouse queries are cached and run inside parallel fragments
  behind ``st.skeleton`` placeholders: the layout paints first and the cards
  fill in as the data arrives.
- Each chart card has a CSV download of the data behind it.
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

import warehouse

st.set_page_config(
    page_title="Sales dashboard", page_icon=":material/insights:", layout="wide"
)

DATA_START = date(2025, 1, 1)
# Period key -> friendly label. The number of calendar months the window
# covers, counting back from the latest month with data ("All" = everything).
PERIODS: dict[str, str] = {
    "3M": "Last 3 months",
    "6M": "Last 6 months",
    "12M": "Last 12 months",
    "All": "All time",
}
PERIOD_MONTHS: dict[str, int | None] = {"3M": 3, "6M": 6, "12M": 12, "All": None}

DEFAULT_PERIOD = "12M"

# Each skeleton has the height of the content that replaces it, so nothing
# moves when the data arrives.
KPI_HEIGHT = 186
CHART_HEIGHT = 320


# =============================================================================
# Data (cached; the warehouse takes a couple of seconds per query)
# =============================================================================


@st.cache_data(ttl="15m")
def load_sales() -> pd.DataFrame:
    return warehouse.daily_sales(DATA_START, date.today())


@st.cache_data(ttl="1h")
def load_targets() -> pd.DataFrame:
    return warehouse.monthly_targets()


def period_window(anchor: date, period: str) -> tuple[date, date]:
    """Full calendar months ending in the anchor's month, counting back."""
    months = PERIOD_MONTHS[period]
    if months is None:
        return DATA_START, anchor
    slot = anchor.year * 12 + anchor.month - 1 - (months - 1)
    return date(slot // 12, slot % 12 + 1, 1), anchor


def prior_window(start: date, period: str) -> tuple[date, date] | None:
    """The equally long window just before ``start``, clamped to the data."""
    months = PERIOD_MONTHS[period]
    if months is None:
        return None
    slot = start.year * 12 + start.month - 1 - months
    prior_start = date(slot // 12, slot % 12 + 1, 1)
    prior_end = start - timedelta(days=1)
    if prior_end < DATA_START:
        return None
    return max(prior_start, DATA_START), prior_end


def build_view(
    period: str, regions: list[str]
) -> tuple[dict[str, pd.DataFrame], dict[str, int | None]]:
    """Aggregate the warehouse data for the selected period and regions.

    Runs the cached warehouse loads (shared across fragments, so each query
    runs once) and returns the frames behind every card plus the orders and
    units totals for the preceding window (for KPI deltas).
    """
    sales = load_sales()
    targets = load_targets()
    anchor = sales["date"].max().date()
    start, end = period_window(anchor, period)

    in_window = (sales["date"] >= pd.Timestamp(start)) & (
        sales["date"] <= pd.Timestamp(end)
    )
    sales_in = sales[in_window]
    if regions:
        sales_in = sales_in[sales_in["region"].isin(regions)]
    targets_in = targets[
        (targets["month"] >= pd.Timestamp(start)) & (targets["month"] <= pd.Timestamp(end))
    ]
    if regions:
        targets_in = targets_in[targets_in["region"].isin(regions)]

    months = pd.period_range(pd.Period(start, "M"), pd.Period(end, "M"), freq="M")
    month_key = sales_in["date"].dt.to_period("M").astype(str)
    target_key = targets_in["month"].dt.to_period("M").astype(str)
    monthly = pd.DataFrame({"month": months.astype(str)})
    monthly = monthly.merge(
        sales_in.assign(month=month_key).groupby("month")[["revenue", "orders", "units"]].sum(),
        left_on="month",
        right_index=True,
        how="left",
    )
    monthly = monthly.merge(
        targets_in.assign(month=target_key)
        .groupby("month")["revenue_target"]
        .sum()
        .rename("target"),
        left_on="month",
        right_index=True,
        how="left",
    ).fillna(0)

    region_order = regions if regions else warehouse.REGIONS
    by_region = (
        sales_in.groupby("region")[["revenue", "orders", "units"]]
        .sum()
        .join(targets_in.groupby("region")["revenue_target"].sum())
        .reindex(region_order)
        .fillna(0)
        .sort_values("revenue", ascending=False)
        .reset_index()
    )
    by_category = (
        sales_in.groupby("category")[["revenue"]].sum().reindex(warehouse.CATEGORIES).fillna(0).reset_index()
    )

    prior: dict[str, int | None] = {"orders": None, "units": None}
    window = prior_window(start, period)
    if window is not None:
        prior_in = sales[
            (sales["date"] >= pd.Timestamp(window[0]))
            & (sales["date"] <= pd.Timestamp(window[1]))
        ]
        if regions:
            prior_in = prior_in[prior_in["region"].isin(regions)]
        prior["orders"] = int(prior_in["orders"].sum())
        prior["units"] = int(prior_in["units"].sum())

    return (
        {"monthly": monthly, "region": by_region, "category": by_category},
        prior,
    )


def csv_bytes(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False).encode("utf-8")


# =============================================================================
# Cards (parallel fragments: they load concurrently behind skeletons)
# =============================================================================


@st.fragment(parallel=True)
def kpi_row(period: str, regions: list[str]) -> None:
    frames, prior = build_view(period, regions)
    monthly = frames["monthly"]
    revenue = float(monthly["revenue"].sum())
    target = float(monthly["target"].sum())
    orders = int(monthly["orders"].sum())
    units = int(monthly["units"].sum())

    gap = revenue - target
    gap_delta = f"{'+' if gap >= 0 else '-'}${abs(gap):,.0f}"

    def pct_change(current: float, previous: int | None) -> str | None:
        if previous:
            return f"{current / previous - 1:+.1%}"
        return None

    has_prior = prior["orders"] is not None
    prior_description = "vs prior period" if has_prior else None

    with st.container(horizontal=True):
        st.metric(
            "Revenue",
            f"${revenue:,.0f}",
            gap_delta,
            delta_description="vs target",
            help="Revenue in the selected period minus the target for the same "
            "months and regions.",
            chart_data=monthly["revenue"],
            chart_type="area",
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric(
            "Orders",
            f"{orders:,}",
            pct_change(orders, prior["orders"]),
            delta_description=prior_description,
            chart_data=monthly["orders"],
            chart_type="bar",
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric(
            "Units sold",
            f"{units:,}",
            pct_change(units, prior["units"]),
            delta_description=prior_description,
            chart_data=monthly["units"],
            chart_type="bar",
            border=True,
            height=KPI_HEIGHT,
        )


@st.fragment(parallel=True)
def trend_chart(period: str, regions: list[str]) -> None:
    monthly = build_view(period, regions)[0]["monthly"]
    met = int((monthly["revenue"] >= monthly["target"]).sum())
    st.echarts_chart(
        {
            "legend": {},
            "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
            "dataset": {"source": monthly},
            "xAxis": {"type": "category"},
            "yAxis": {},
            "series": [
                {
                    "type": "line",
                    "name": "Revenue",
                    "encode": {"x": "month", "y": "revenue"},
                    "showSymbol": False,
                    "areaStyle": {"opacity": 0.15},
                },
                {
                    "type": "line",
                    "name": "Target",
                    "encode": {"x": "month", "y": "target"},
                    "showSymbol": False,
                    "lineStyle": {"type": "dashed"},
                },
            ],
        },
        height=CHART_HEIGHT,
        alt=f"Monthly revenue against target over {len(monthly)} months; "
        f"revenue met or beat target in {met} of {len(monthly)} months",
    )


@st.fragment(parallel=True)
def region_chart(period: str, regions: list[str]) -> None:
    by_region = build_view(period, regions)[0]["region"]
    top = by_region.iloc[0]
    st.echarts_chart(
        {
            "legend": {},
            "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
            "dataset": {"source": by_region},
            "xAxis": {"type": "category"},
            "yAxis": {},
            "series": [
                {
                    "type": "bar",
                    "name": "Revenue",
                    "encode": {"x": "region", "y": "revenue"},
                },
                {
                    "type": "bar",
                    "name": "Target",
                    "encode": {"x": "region", "y": "revenue_target"},
                },
            ],
        },
        height=CHART_HEIGHT,
        alt=f"Revenue vs target by region; {top['region']} leads with "
        f"${top['revenue']:,.0f}",
    )


@st.fragment(parallel=True)
def category_chart(period: str, regions: list[str]) -> None:
    by_category = build_view(period, regions)[0]["category"]
    top = by_category.loc[by_category["revenue"].idxmax()]
    st.echarts_chart(
        {
            "legend": {},
            "tooltip": {"trigger": "item", "valueFormatter": "dollar"},
            "dataset": {"source": by_category},
            "series": [
                {
                    "type": "pie",
                    "radius": ["40%", "70%"],
                    "encode": {"itemName": "category", "value": "revenue"},
                    "label": {"formatter": "{b}\n{d}%"},
                }
            ],
        },
        height=CHART_HEIGHT,
        alt=f"Share of revenue by product category; {top['category']} is "
        f"largest at {top['revenue'] / by_category['revenue'].sum():.0%}",
    )


# =============================================================================
# Page layout
# =============================================================================


def reset_filters() -> None:
    # Assign the keys instead of deleting them: deleting doesn't update the
    # browser, and a bound widget would read its old value back from the URL.
    st.session_state.period = DEFAULT_PERIOD
    st.session_state.regions = []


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
    regions = st.pills(
        "Regions",
        warehouse.REGIONS,
        selection_mode="multi",
        key="regions",
        bind="query-params",
        help="Leave empty to include all regions.",
    )
    st.button(
        "Reset",
        icon=":material/restart_alt:",
        type="tertiary",
        size="medium",
        on_click=reset_filters,
    )

st.caption(
    f"{PERIODS[period]} · {', '.join(regions) if regions else 'All regions'} · "
    "Share this page's URL to reopen the same view."
)

# The main script draws every card's frame and skeleton, so the page holds its
# final size from the first paint while the parallel fragments load.
with st.skeleton(height=KPI_HEIGHT):
    kpi_row(period, regions)

with st.card(
    "Revenue trend",
    icon=":material/show_chart:",
    caption=f"{PERIODS[period]} — revenue vs monthly target",
) as card:
    card.header_extras.download_button(
        "CSV",
        lambda: csv_bytes(build_view(period, regions)[0]["monthly"]),
        file_name="revenue_by_month.csv",
        mime="text/csv",
        icon=":material/download:",
        on_click="ignore",
    )
    with st.skeleton(height=CHART_HEIGHT):
        trend_chart(period, regions)

region_col, category_col = st.columns(2)
with region_col.card(
    "Revenue by region",
    icon=":material/map:",
    caption=f"{PERIODS[period]} — revenue vs target",
) as card:
    card.header_extras.download_button(
        "CSV",
        lambda: csv_bytes(build_view(period, regions)[0]["region"]),
        file_name="revenue_by_region.csv",
        mime="text/csv",
        icon=":material/download:",
        on_click="ignore",
    )
    with st.skeleton(height=CHART_HEIGHT):
        region_chart(period, regions)

with category_col.card(
    "Revenue by category",
    icon=":material/category:",
    caption=f"{PERIODS[period]} — share of revenue",
) as card:
    card.header_extras.download_button(
        "CSV",
        lambda: csv_bytes(build_view(period, regions)[0]["category"]),
        file_name="revenue_by_category.csv",
        mime="text/csv",
        icon=":material/download:",
        on_click="ignore",
    )
    with st.skeleton(height=CHART_HEIGHT):
        category_chart(period, regions)