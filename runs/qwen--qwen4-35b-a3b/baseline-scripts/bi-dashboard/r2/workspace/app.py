"""Sales dashboard.

Headline revenue numbers compared with target, the revenue trend, and
breakdowns by region and product category. The period and region filters are
bound to the URL, so any view can be shared as a link. Each chart offers a
CSV download of the data behind it.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

import warehouse

st.set_page_config(
    page_title="Sales dashboard",
    page_icon=":material/monitoring:",
    layout="wide",
)

DATA_START = pd.Timestamp("2025-01-01")
# The warehouse is loaded up to the end of the last full month.
DATA_END = pd.Timestamp.today().normalize().replace(day=1) - pd.Timedelta(days=1)

PERIODS = ["3M", "6M", "12M", "YTD", "All"]
KPI_HEIGHT = 184
TREND_HEIGHT = 360
BREAKDOWN_HEIGHT = 340


# --- Data ---------------------------------------------------------------


@st.cache_data(ttl="15m", show_spinner="Loading sales…")
def load_sales() -> pd.DataFrame:
    """The full history in one query; period and region filters are applied
    outside the cache so changing them never hits the warehouse again."""
    return warehouse.daily_sales(DATA_START.date(), DATA_END.date())


@st.cache_data(ttl="15m", show_spinner="Loading targets…")
def load_targets() -> pd.DataFrame:
    return warehouse.monthly_targets()


def period_window(period: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Start and end of the selected period, anchored to the data end."""
    if period == "All":
        return DATA_START, DATA_END
    if period == "YTD":
        return pd.Timestamp(DATA_END.year, 1, 1), DATA_END
    months = int(period.removesuffix("M"))
    start = DATA_END.replace(day=1) - pd.DateOffset(months=months - 1)
    return max(start, DATA_START), DATA_END


def filter_sales(sales: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, regions: list[str]) -> pd.DataFrame:
    out = sales[(sales["date"] >= start) & (sales["date"] <= end)]
    return out if not regions else out[out["region"].isin(regions)]


def filter_targets(targets: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, regions: list[str]) -> pd.DataFrame:
    out = targets[(targets["month"] >= start) & (targets["month"] <= end)]
    return out if not regions else out[out["region"].isin(regions)]


# --- Cards --------------------------------------------------------------
# Each card is a parallel fragment: on a full rerun they load concurrently
# (the two slow queries overlap and are shared through the cache), and the
# main script paints the toolbar and KPI skeletons first so the page is never
# blank while the warehouse works.


@st.fragment(parallel=True)
def kpi_row(period: str, regions: list[str]) -> None:
    """Headline numbers for the period, revenue compared with target."""
    start, end = period_window(period)
    sales = filter_sales(load_sales(), start, end, regions)
    targets = filter_targets(load_targets(), start, end, regions)

    revenue = sales["revenue"].sum()
    orders = sales["orders"].sum()
    target = targets["revenue_target"].sum()
    monthly_revenue = sales.groupby(pd.Grouper(key="date", freq="MS"))["revenue"].sum()

    with st.container(horizontal=True):
        st.metric(
            "Revenue",
            f"${revenue:,.0f}",
            help="Total revenue in the period",
            chart_data=monthly_revenue,
            chart_type="line",
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric(
            "Target",
            f"${target:,.0f}",
            help="Sum of the monthly revenue targets in the period",
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric(
            "Revenue vs target",
            f"{revenue / target:.1%}" if target else "—",
            help="Revenue as a share of target",
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric("Orders", f"{orders:,.0f}", border=True, height=KPI_HEIGHT)


@st.fragment(parallel=True)
def trend_card(period: str, regions: list[str]) -> None:
    """Monthly revenue against the monthly target."""
    with st.card("Revenue trend", icon=":material/show_chart:", caption="Monthly revenue vs target"):
        with st.skeleton(height=TREND_HEIGHT):
            start, end = period_window(period)
            sales = filter_sales(load_sales(), start, end, regions)
            targets = filter_targets(load_targets(), start, end, regions)

            monthly = pd.concat(
                [
                    sales.groupby(pd.Grouper(key="date", freq="MS"))["revenue"].sum().rename("revenue"),
                    targets.groupby("month")["revenue_target"].sum().rename("target"),
                ],
                axis=1,
            )
            monthly.index.name = "month"
            monthly = monthly.reset_index()

            st.echarts_chart(
                {
                    "legend": {},
                    "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
                    "dataset": {"source": monthly},
                    "xAxis": {"type": "time"},
                    "yAxis": {"type": "value"},
                    "series": [
                        {
                            "type": "line",
                            "name": "Revenue",
                            "encode": {"x": "month", "y": "revenue"},
                            "showSymbol": False,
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
                height=TREND_HEIGHT,
                alt="Monthly revenue compared with target over the selected period",
            )
            st.download_button(
                "Download CSV",
                data=monthly.to_csv(index=False).encode("utf-8"),
                file_name="revenue_trend.csv",
                icon=":material/download:",
                type="tertiary",
                on_click="ignore",
            )


@st.fragment(parallel=True)
def breakdown_card(period: str, regions: list[str], dimension: str, title: str) -> None:
    """Revenue summed over one dimension, e.g. region or product category."""
    with st.card(title, icon=":material/bar_chart:"):
        with st.skeleton(height=BREAKDOWN_HEIGHT):
            start, end = period_window(period)
            sales = filter_sales(load_sales(), start, end, regions)
            by_dim = (
                sales.groupby(dimension, as_index=False)["revenue"]
                .sum()
                .sort_values("revenue", ascending=False)
            )
            st.echarts_chart(
                {
                    "tooltip": {"valueFormatter": "dollar"},
                    "dataset": {"source": by_dim},
                    "xAxis": {"type": "category"},
                    "yAxis": {"type": "value"},
                    "series": [
                        {"type": "bar", "encode": {"x": dimension, "y": "revenue"}}
                    ],
                },
                height=BREAKDOWN_HEIGHT,
                alt=f"Revenue by {dimension} in the selected period",
            )
            st.download_button(
                "Download CSV",
                data=by_dim.to_csv(index=False).encode("utf-8"),
                file_name=f"revenue_by_{dimension}.csv",
                icon=":material/download:",
                type="tertiary",
                on_click="ignore",
            )


# --- Page ---------------------------------------------------------------


def reset_filters() -> None:
    # Assigning the keys of bound widgets in a callback resets them and
    # their URL parameters.
    st.session_state.period = "12M"
    st.session_state.regions = []


with st.container(horizontal=True, vertical_alignment="center"):
    st.title("Sales dashboard", icon=":material/monitoring:", anchor=False)
    st.button("Reset", icon=":material/restart_alt:", type="tertiary", on_click=reset_filters)

with st.container(horizontal=True, vertical_alignment="center"):
    period = st.segmented_control(
        "Period",
        PERIODS,
        default="12M",
        required=True,
        key="period",
        bind="query-params",
    )
    regions = st.pills(
        "Regions",
        warehouse.REGIONS,
        selection_mode="multi",
        key="regions",
        bind="query-params",
    )

selected_regions = regions or []
start, end = period_window(period)
st.caption(
    f"{start:%b %Y} – {end:%b %Y} · {', '.join(selected_regions) if selected_regions else 'All regions'}"
)

# The KPI skeleton is drawn by the main script, so the row has its final size
# from the first paint, before any warehouse query returns.
with st.container(horizontal=True):
    with st.skeleton(height=KPI_HEIGHT):
        kpi_row(period, selected_regions)

trend_card(period, selected_regions)

with st.grid(2):
    breakdown_card(period, selected_regions, "region", "Revenue by region")
    breakdown_card(period, selected_regions, "category", "Revenue by product category")