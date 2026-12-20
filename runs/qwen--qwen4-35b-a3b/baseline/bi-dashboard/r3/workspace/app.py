"""Sales dashboard.

Headline numbers vs target, the revenue trend against monthly targets, and
breakdowns by region and product category. The period and region filters are
bound to the URL, so every view can be shared as a link. Each chart offers a
CSV download of the data behind it.

The warehouse queries take a couple of seconds, so:

- The loaders are cached with ``st.cache_data`` and a TTL; filters are applied
  to the cached data, not re-queried.
- The page draws its chrome and KPI skeletons first, then four parallel
  fragments (``@st.fragment(parallel=True)``) fill the cards concurrently,
  each holding its slot open with ``st.skeleton`` while it loads.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
import streamlit as st

from warehouse import REGIONS, daily_sales, monthly_targets

st.set_page_config(
    page_title="Sales dashboard",
    page_icon=":material/insights:",
    layout="wide",
)

DATA_START = date(2025, 1, 1)
PERIODS = ["3M", "6M", "12M", "All"]
DEFAULT_PERIOD = "12M"
CHART_HEIGHT = 340
KPI_HEIGHT = 184


# =============================================================================
# Cached warehouse loaders
# =============================================================================


@st.cache_data(ttl="15m", show_spinner="Querying the warehouse…")
def load_sales() -> pd.DataFrame:
    """All daily sales since the data starts, cached for 15 minutes."""
    return daily_sales(DATA_START, date.today())


@st.cache_data(ttl="15m", show_spinner="Querying the warehouse…")
def load_targets() -> pd.DataFrame:
    """Monthly revenue targets per region, cached for 15 minutes."""
    return monthly_targets()


# =============================================================================
# Filtering and aggregation (cheap, run on the cached data)
# =============================================================================


def _dates(sales: pd.DataFrame) -> tuple[pd.Timestamp, pd.Timestamp]:
    return sales["date"].min(), sales["date"].max()


def period_start(
    period: str, min_date: pd.Timestamp, max_date: pd.Timestamp
) -> pd.Timestamp:
    """First day of the selected period, aligned to whole months.

    Windows end at the last day of data, so each period covers whole months.
    """
    if period == "All":
        return min_date
    months = int(period[:-1])
    # First day of the month ``months`` months before the last month of data.
    anchor = max_date.to_period("M").to_timestamp()
    return anchor - pd.DateOffset(months=months - 1)


def prior_window(
    period: str, min_date: pd.Timestamp, max_date: pd.Timestamp
) -> tuple[pd.Timestamp, pd.Timestamp] | None:
    """The same-length window immediately before the selected period."""
    if period == "All":
        return None
    months = int(period[:-1])
    anchor = max_date.to_period("M").to_timestamp()
    start: pd.Timestamp = anchor - pd.DateOffset(months=2 * months - 1)
    # The prior period ends the day before the selected period starts.
    end: pd.Timestamp = anchor - pd.DateOffset(months=months - 1, days=1)
    if end < min_date:
        return None
    return (max(start, min_date), end)


def filter_sales(
    sales: pd.DataFrame,
    start: pd.Timestamp,
    end: pd.Timestamp,
    regions: list[str],
) -> pd.DataFrame:
    in_range = (sales["date"] >= start) & (sales["date"] <= end)
    if regions:
        in_range &= sales["region"].isin(regions)
    return sales.loc[in_range]


def window(sales: pd.DataFrame, period: str, regions: list[str]) -> pd.DataFrame:
    min_date, max_date = _dates(sales)
    return filter_sales(
        sales, period_start(period, min_date, max_date), max_date, regions
    )


def window_target(
    targets: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, regions: list[str]
) -> float:
    in_range = (targets["month"] >= start) & (targets["month"] <= end)
    if regions:
        in_range &= targets["region"].isin(regions)
    return float(targets.loc[in_range, "revenue_target"].sum())


def kpis(period: str, regions: list[str]) -> dict[str, Any]:
    """Headline numbers for the period, plus deltas and sparkline data."""
    sales = load_sales()
    min_date, max_date = _dates(sales)
    start = period_start(period, min_date, max_date)
    current = window(sales, period, regions)

    result: dict[str, Any] = {
        "revenue": float(current["revenue"].sum()),
        "orders": int(current["orders"].sum()),
        "units": int(current["units"].sum()),
        "sparklines": {
            column: current.groupby("date")[column].sum().tolist()
            for column in ("revenue", "orders", "units")
        },
    }

    target = window_target(load_targets(), start, max_date, regions)
    result["revenue_delta"] = (
        f"{result['revenue'] / target - 1:+.1%}" if target else None
    )

    previous = prior_window(period, min_date, max_date)
    if previous is not None:
        prior = filter_sales(sales, previous[0], previous[1], regions)
        for column in ("orders", "units"):
            base = float(prior[column].sum())
            result[f"{column}_delta"] = (
                f"{result[column] / base - 1:+.1%}" if base else None
            )
    else:
        result["orders_delta"] = None
        result["units_delta"] = None
    return result


def monthly_trend(period: str, regions: list[str]) -> pd.DataFrame:
    """Monthly revenue next to the monthly target."""
    sales = load_sales()
    min_date, max_date = _dates(sales)
    start = period_start(period, min_date, max_date)
    current = window(sales, period, regions)

    monthly = current.assign(month=current["date"].dt.to_period("M").dt.to_timestamp())
    monthly = monthly.groupby("month", as_index=False)["revenue"].sum()

    targets = load_targets()
    in_range = (targets["month"] >= start) & (targets["month"] <= max_date)
    if regions:
        in_range &= targets["region"].isin(regions)
    target = (
        targets.loc[in_range]
        .groupby("month", as_index=False)["revenue_target"]
        .sum()
        .rename(columns={"revenue_target": "target"})
    )

    trend = monthly.merge(target, on="month", how="left")
    trend["target"] = trend["target"].fillna(0.0)
    return trend


def region_totals(period: str, regions: list[str]) -> pd.DataFrame:
    current = window(load_sales(), period, regions)
    totals = current.groupby("region", as_index=False)["revenue"].sum()
    return totals.sort_values("revenue", ascending=False, ignore_index=True)


def category_totals(period: str, regions: list[str]) -> pd.DataFrame:
    current = window(load_sales(), period, regions)
    totals = current.groupby("category", as_index=False)["revenue"].sum()
    return totals.sort_values("revenue", ascending=False, ignore_index=True)


# =============================================================================
# Cards (parallel fragments: they load concurrently and rerun in isolation)
# =============================================================================


@st.fragment(parallel=True)
def kpi_card(kind: str, period: str, regions: list[str]) -> None:
    """One bordered KPI: the period total with a delta and a daily sparkline."""
    data = kpis(period, regions)
    sparkline = data["sparklines"][kind]
    if kind == "revenue":
        st.metric(
            "Revenue",
            f"${data['revenue']:,.0f}",
            data["revenue_delta"],
            delta_description="vs target",
            help="Revenue in the selected period, compared with the revenue target",
            chart_data=sparkline,
            chart_type="area",
            border=True,
            height=KPI_HEIGHT,
        )
    else:
        label = "Orders" if kind == "orders" else "Units"
        st.metric(
            label,
            f"{data[kind]:,}",
            data[f"{kind}_delta"],
            delta_description="vs prior period" if data[f"{kind}_delta"] else None,
            chart_data=sparkline,
            chart_type="area",
            border=True,
            height=KPI_HEIGHT,
        )


@st.fragment(parallel=True)
def trend_card(period: str, regions: list[str]) -> None:
    with st.card(
        "Revenue trend",
        icon=":material/show_chart:",
        caption="Monthly revenue vs target",
    ):
        with st.skeleton(height=CHART_HEIGHT):
            trend = monthly_trend(period, regions)
            last = trend.iloc[-1]
            gap = last["revenue"] / last["target"] - 1 if last["target"] else 0.0
            direction = "above" if gap >= 0 else "below"
            st.echarts_chart(
                {
                    "legend": {},
                    "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
                    "dataset": {"source": trend},
                    "xAxis": {"type": "time"},
                    "yAxis": {"type": "value", "scale": True},
                    "series": [
                        {
                            "type": "bar",
                            "name": "Revenue",
                            "encode": {"x": "month", "y": "revenue"},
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
                alt=(
                    f"Monthly revenue vs target from {trend['month'].iloc[0]:%b %Y} to "
                    f"{last['month']:%b %Y}; {last['month']:%B} landed {abs(gap):.0%} "
                    f"{direction} target"
                ),
            )
        st.download_button(
            "Download CSV",
            data=trend.to_csv(index=False).encode(),
            file_name="revenue_trend.csv",
            mime="text/csv",
            icon=":material/download:",
            help="Download the monthly revenue and target data behind this chart",
        )


@st.fragment(parallel=True)
def region_card(period: str, regions: list[str]) -> None:
    with st.card(
        "Revenue by region",
        icon=":material/map:",
        caption="Selected period",
    ):
        with st.skeleton(height=CHART_HEIGHT):
            totals = region_totals(period, regions)
            top = totals.iloc[0]
            st.echarts_chart(
                {
                    "tooltip": {"valueFormatter": "dollar"},
                    "dataset": {"source": totals},
                    "xAxis": {"type": "category"},
                    "yAxis": {"type": "value"},
                    "series": [
                        {"type": "bar", "encode": {"x": "region", "y": "revenue"}}
                    ],
                },
                height=CHART_HEIGHT,
                alt=(
                    f"Revenue by region in the selected period: {top['region']} leads "
                    f"at ${top['revenue']:,.0f}"
                ),
            )
        st.download_button(
            "Download CSV",
            data=totals.to_csv(index=False).encode(),
            file_name="revenue_by_region.csv",
            mime="text/csv",
            icon=":material/download:",
            help="Download the revenue totals behind this chart",
        )


@st.fragment(parallel=True)
def category_card(period: str, regions: list[str]) -> None:
    with st.card(
        "Revenue by category",
        icon=":material/category:",
        caption="Selected period",
    ):
        with st.skeleton(height=CHART_HEIGHT):
            totals = category_totals(period, regions)
            grand_total = totals["revenue"].sum()
            top = totals.iloc[0]
            st.echarts_chart(
                {
                    "legend": {},
                    "tooltip": {"valueFormatter": "dollar"},
                    "dataset": {"source": totals},
                    "series": [
                        {
                            "type": "pie",
                            "radius": ["45%", "70%"],
                            "encode": {"itemName": "category", "value": "revenue"},
                            "label": {"formatter": "{b}: {d}%"},
                        }
                    ],
                },
                height=CHART_HEIGHT,
                alt=(
                    f"Revenue share by category in the selected period: "
                    f"{top['category']} is largest at {top['revenue'] / grand_total:.0%}"
                ),
            )
        st.download_button(
            "Download CSV",
            data=totals.to_csv(index=False).encode(),
            file_name="revenue_by_category.csv",
            mime="text/csv",
            icon=":material/download:",
            help="Download the revenue totals behind this chart",
        )


# =============================================================================
# Page layout
# =============================================================================


def reset_filters() -> None:
    # Assigning a widget's key in a callback resets the widget and its URL
    # parameter.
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
    )
    regions = st.pills(
        "Regions",
        REGIONS,
        selection_mode="multi",
        key="regions",
        bind="query-params",
    )

regions = regions or []  # An empty selection means "all regions".
st.caption(
    f"{period} · {'All regions' if not regions else ', '.join(regions)} · "
    "Data through the end of last month"
)

# KPI row: the main script draws each KPI's skeleton, so the row has its final
# size from the first paint while the warehouse queries run.
with st.container(horizontal=True):
    for kind in ("revenue", "orders", "units"):
        with st.skeleton(height=KPI_HEIGHT):
            kpi_card(kind, period, regions)

# Full-width trend, then the two breakdowns side by side. Each fragment call is
# one grid cell; the grid drops to one column on narrow screens.
trend_card(period, regions)
with st.grid(2):
    region_card(period, regions)
    category_card(period, regions)
