"""Sales explorer — headline KPIs, revenue over time, and segment breakdowns.

Run with ``streamlit run streamlit_app.py``. Reads ``sales.csv`` next to this
file (columns: ``date``, ``region``, ``category``, ``units``, ``revenue``).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

DATA_PATH = Path(__file__).resolve().parent / "sales.csv"
REQUIRED_COLUMNS = {"date", "region", "category", "units", "revenue"}
CHART_HEIGHT = 330
VIEWS = {"chart": ":material/show_chart: Chart", "table": ":material/table: Table"}
GRANULARITIES = ["Daily", "Weekly", "Monthly"]

st.set_page_config(
    page_title="Sales explorer",
    page_icon=":material/storefront:",
    layout="wide",
)


# =============================================================================
# Data
# =============================================================================


@st.cache_data(ttl="10m", show_spinner=False)
def load_sales(path: str) -> pd.DataFrame:
    """Read and normalize the sales CSV; interactive filters run outside."""
    df = pd.read_csv(path)
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"missing columns: {', '.join(sorted(missing))}")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])
    return df.sort_values("date", ignore_index=True)


try:
    sales_all = load_sales(str(DATA_PATH))
except (OSError, ValueError) as exc:
    st.error(f"Could not load sales data from `{DATA_PATH.name}`: {exc}")
    st.stop()

if sales_all.empty:
    st.error(f"`{DATA_PATH.name}` contains no usable rows.")
    st.stop()


# =============================================================================
# Filters
# =============================================================================


def reset_filters() -> None:
    """Restore every control to its default."""
    st.session_state["regions_filter"] = []
    st.session_state["categories_filter"] = []
    st.session_state["granularity"] = "Monthly"
    st.session_state["region_view"] = "chart"
    st.session_state["category_view"] = "chart"


with st.container(horizontal=True, vertical_alignment="center"):
    st.title("Sales explorer", icon=":material/storefront:", anchor=False)
    st.button(
        "Reset", icon=":material/restart_alt:", type="tertiary", on_click=reset_filters
    )

with st.container(horizontal=True, vertical_alignment="bottom"):
    selected_regions = st.pills(
        "Regions",
        options=sorted(sales_all["region"].unique()),
        selection_mode="multi",
        key="regions_filter",
        bind="query-params",
        help="Pick nothing to include every region.",
    )
    selected_categories = st.pills(
        "Categories",
        options=sorted(sales_all["category"].unique()),
        selection_mode="multi",
        key="categories_filter",
        bind="query-params",
        help="Pick nothing to include every category.",
    )

sales = sales_all
if selected_regions:
    sales = sales[sales["region"].isin(selected_regions)]
if selected_categories:
    sales = sales[sales["category"].isin(selected_categories)]

slice_desc = " · ".join(
    [
        "All regions" if not selected_regions else ", ".join(selected_regions),
        "All categories" if not selected_categories else ", ".join(selected_categories),
        f"{sales['date'].min():%b %Y} – {sales['date'].max():%b %Y}",
    ]
)
st.caption(f"Showing {slice_desc}")

if sales.empty:
    st.warning("No sales rows match the current filters.")
    st.stop()


# =============================================================================
# Headline KPIs
# =============================================================================


def growth(current: float, previous: float) -> str | None:
    """Percent change versus the prior window, or None when undefined."""
    if previous == 0 or pd.isna(previous):
        return None
    return f"{current / previous - 1:+.1%}"


def window_sums(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split rows into the latest 30 days and the 30 days before them."""
    max_date = df["date"].max()
    start_current = max_date - pd.Timedelta(days=29)
    start_previous = max_date - pd.Timedelta(days=59)
    current = df.loc[df["date"] >= start_current]
    previous = df.loc[(df["date"] >= start_previous) & (df["date"] < start_current)]
    return current, previous


current_window, previous_window = window_sums(sales)
monthly = sales.groupby(sales["date"].dt.to_period("M"), observed=True).agg(
    revenue=("revenue", "sum"),
    units=("units", "sum"),
    orders=("revenue", "size"),
)
monthly["avg_price"] = monthly["revenue"] / monthly["units"]

# Average price per unit, guarded against empty windows.
avg_price_current = (
    current_window["revenue"].sum() / current_window["units"].sum()
    if current_window["units"].sum()
    else float("nan")
)
avg_price_previous = (
    previous_window["revenue"].sum() / previous_window["units"].sum()
    if previous_window["units"].sum()
    else float("nan")
)

windows_available = (
    len(previous_window) > 0
    and previous_window["units"].sum() > 0
    and not pd.isna(avg_price_previous)
)

kpis: list[tuple[str, str, str | None, pd.Series]] = [
    (
        "Total revenue",
        f"${sales['revenue'].sum():,.0f}",
        growth(current_window["revenue"].sum(), previous_window["revenue"].sum())
        if windows_available
        else None,
        monthly["revenue"],
    ),
    (
        "Units sold",
        f"{int(sales['units'].sum()):,}",
        growth(current_window["units"].sum(), previous_window["units"].sum())
        if windows_available
        else None,
        monthly["units"],
    ),
    (
        "Orders",
        f"{len(sales):,}",
        growth(float(len(current_window)), float(len(previous_window)))
        if windows_available
        else None,
        monthly["orders"],
    ),
    (
        "Avg revenue / unit",
        f"${avg_price_current:,.2f}",
        growth(avg_price_current, avg_price_previous) if windows_available else None,
        monthly["avg_price"],
    ),
]

with st.container(horizontal=True):
    for label, value, delta, sparkline in kpis:
        extra: dict[str, Any] = {}
        if delta is not None:
            extra = {"delta": delta, "delta_description": "vs. prior 30 days"}
        st.metric(
            label,
            value,
            chart_data=sparkline,
            chart_type="line",
            border=True,
            **extra,
        )


# =============================================================================
# Revenue over time
# =============================================================================


def trend_source(df: pd.DataFrame, granularity: str) -> pd.DataFrame:
    """Bucket revenue into daily, weekly (Mon-start), or monthly totals."""
    if granularity == "Daily":
        bucketed = df["date"]
    elif granularity == "Weekly":
        # Each bar sits at the start of its week (Monday).
        bucketed = df["date"].dt.to_period("W-MON").dt.start_time
    else:
        bucketed = df["date"].dt.to_period("M").dt.start_time
    return (
        df.assign(_bucket=bucketed)
        .groupby("_bucket", as_index=False)["revenue"]
        .sum()
        .rename(columns={"_bucket": "date"})
    )


def describe_trend(source: pd.DataFrame, granularity: str) -> str:
    """Summarize the plotted series for the chart's alt text."""
    if source.empty:
        return "Revenue over time: no data"
    first = source["revenue"].iloc[0]
    last = source["revenue"].iloc[-1]
    span = f"{source['date'].iloc[0]:%b %Y} to {source['date'].iloc[-1]:%b %Y}"
    change = f", {last / first - 1:+.0%} start to end" if first else ""
    return f"Revenue per {granularity.lower()}, {span}, ending at ${last:,.0f}{change}"


with st.card(
    "Revenue over time",
    icon=":material/show_chart:",
    caption="Drag the slider to zoom into a period",
) as card:
    granularity = card.header_extras.segmented_control(
        "Granularity",
        options=GRANULARITIES,
        default="Monthly",
        required=True,
        key="granularity",
        label_visibility="collapsed",
    )
    trend = trend_source(sales, granularity)
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
            "dataset": {"source": trend},
            "xAxis": {"type": "time"},
            "yAxis": {"type": "value", "scale": True},
            "dataZoom": [{"type": "inside"}, {"type": "slider"}],
            "series": [
                {
                    "type": "line",
                    "name": "Revenue",
                    "showSymbol": False,
                    "areaStyle": {"opacity": 0.25},
                    "encode": {"x": "date", "y": "revenue"},
                }
            ],
        },
        height=CHART_HEIGHT,
        alt=describe_trend(trend, granularity),
    )


# =============================================================================
# Breakdowns
# =============================================================================


def describe_breakdown(agg: pd.DataFrame, dim: str, title: str) -> str:
    """Summarize a breakdown's leader and share for the chart's alt text."""
    if agg.empty or agg["revenue"].sum() <= 0:
        return f"{title}: no data"
    top = agg.iloc[0]
    share = top["revenue"] / agg["revenue"].sum()
    return (
        f"{title}: {top[dim]} leads at ${top['revenue']:,.0f}, {share:.0%} of revenue"
    )


def breakdown_card(df: pd.DataFrame, dim: str, title: str, icon: str) -> None:
    """One bordered card: revenue (and units) for each value of ``dim``."""
    agg = (
        df.groupby(dim, as_index=False)
        .agg(revenue=("revenue", "sum"), units=("units", "sum"))
        .sort_values("revenue", ascending=False)
    )
    view_key = f"{dim}_view"
    with st.card(title, icon=icon, caption="For the current filter slice") as card:
        view = card.header_extras.segmented_control(
            "View",
            options=list(VIEWS),
            format_func=lambda view: VIEWS[view],
            default="chart",
            required=True,
            key=view_key,
            label_visibility="collapsed",
        )
        alt = describe_breakdown(agg, dim, title)
        if view == "chart":
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
                    "dataset": {"source": agg[[dim, "revenue"]]},
                    "xAxis": {"type": "category"},
                    "yAxis": {"type": "value"},
                    "series": [
                        {
                            "type": "bar",
                            "name": "Revenue",
                            "encode": {"x": dim, "y": "revenue"},
                        }
                    ],
                },
                height=CHART_HEIGHT,
                alt=alt,
            )
        else:
            st.dataframe(
                agg,
                height=CHART_HEIGHT,
                hide_index=True,
                column_config={
                    "revenue": st.column_config.NumberColumn("Revenue", format="$%.0f"),
                    "units": st.column_config.NumberColumn("Units", format="%,d"),
                },
                alt=alt,
            )


with st.grid(2):
    breakdown_card(sales, "region", "Revenue by region", ":material/public:")
    breakdown_card(sales, "category", "Revenue by category", ":material/category:")
