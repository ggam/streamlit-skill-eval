"""Sales explorer dashboard.

Explores ``sales.csv`` (columns: date, region, category, units, revenue):
- Headline KPIs (revenue, orders, units sold, avg order value) with monthly
  sparklines and a 30-day change delta
- Revenue over time (daily values plus a 7-day moving average, zoomable)
- Revenue breakdowns by region and by product category
- The filtered sales records as a browsable table

Run with: ``streamlit run streamlit_app.py``
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

SALES_CSV = Path(__file__).parent / "sales.csv"

TIME_RANGES = ["1M", "6M", "1Y", "YTD", "All"]
CHART_HEIGHT = 380
BREAKDOWN_HEIGHT = 320


@st.cache_data(show_spinner="Loading sales data...")
def load_sales() -> pd.DataFrame:
    """Load and prepare the sales records. Cached, so it runs once per session."""
    df = pd.read_csv(SALES_CSV, parse_dates=["date"])
    return df.sort_values("date").reset_index(drop=True)


def filter_by_time_range(df: pd.DataFrame, time_range: str) -> pd.DataFrame:
    """Keep rows from ``time_range`` (``1M``, ``6M``, ``1Y``, ``YTD``, or ``All``),
    relative to the latest date in the data."""
    if time_range == "All" or df.empty:
        return df

    max_date = df["date"].max()
    if time_range == "1M":
        min_date = max_date - pd.Timedelta(days=30)
    elif time_range == "6M":
        min_date = max_date - pd.Timedelta(days=180)
    elif time_range == "1Y":
        min_date = max_date - pd.Timedelta(days=365)
    elif time_range == "YTD":
        min_date = pd.Timestamp(date(max_date.year, 1, 1))
    else:
        return df
    return df[df["date"] >= min_date]


def period_change(
    df: pd.DataFrame, aggregate: Callable[[pd.DataFrame], float]
) -> float | None:
    """Percent change of ``aggregate(window_df)`` in the latest 30 days vs the
    previous 30. Returns ``None`` when either window is empty or the old value
    is zero, so the metric can hide its delta.
    """

    def window(offset_days: int) -> pd.DataFrame | None:
        end = df["date"].max() - pd.Timedelta(days=offset_days)
        start = end - pd.Timedelta(days=30)
        window_df = df[(df["date"] > start) & (df["date"] <= end)]
        return window_df if not window_df.empty else None

    recent, previous = window(0), window(30)
    if recent is None or previous is None:
        return None
    old = aggregate(previous)
    if not old:
        return None
    return aggregate(recent) / old - 1


def money(value: float) -> str:
    """Compact dollar string for KPI values, e.g. ``$12.4M``."""
    for unit, suffix in [(1e9, "B"), (1e6, "M"), (1e3, "K")]:
        if abs(value) >= unit:
            return f"${value / unit:,.1f}{suffix}"
    return f"${value:,.0f}"


def reset_filters() -> None:
    """Restore every filter to its default (assigning keys resets the widgets)."""
    st.session_state["period"] = "All"
    st.session_state["regions"] = []
    st.session_state["categories"] = []


st.set_page_config(
    page_title="Sales explorer",
    page_icon=":material/insights:",
    layout="wide",
)

st.title("Sales explorer", icon=":material/insights:", anchor=False)

df_all = load_sales()
all_regions = sorted(df_all["region"].unique())
all_categories = sorted(df_all["category"].unique())

# --- Filter toolbar ---------------------------------------------------------

with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
    st.caption("Explore revenue by date, region, and product category.")
    st.button(
        "Reset",
        icon=":material/restart_alt:",
        type="tertiary",
        on_click=reset_filters,
        help="Clear all filters",
    )

with st.container(horizontal=True, vertical_alignment="center"):
    period = st.segmented_control(
        "Period",
        options=TIME_RANGES,
        default="All",
        required=True,
        key="period",
        label_visibility="collapsed",
    )
    regions = st.pills(
        "Regions",
        options=all_regions,
        selection_mode="multi",
        key="regions",
    )
    categories = st.pills(
        "Categories",
        options=all_categories,
        selection_mode="multi",
        key="categories",
    )

# An empty multi-select means "all".
df = df_all
if regions:
    df = df[df["region"].isin(regions)]
if categories:
    df = df[df["category"].isin(categories)]
df = filter_by_time_range(df, period)

if df.empty:
    st.info("No sales records match the current filters.", icon=":material/filter_alt:")
    st.stop()

first_day, last_day = df["date"].min(), df["date"].max()
st.caption(
    f"{len(df):,} records from {first_day:%b %Y} to {last_day:%b %Y} · "
    f"regions: {', '.join(sorted(df['region'].unique()))} · "
    f"categories: {', '.join(sorted(df['category'].unique()))}"
)

# --- Headline KPIs -----------------------------------------------------------

monthly = df.set_index("date").resample("MS").agg(
    revenue=("revenue", "sum"), units=("units", "sum"), orders=("revenue", "count")
)
monthly["aov"] = monthly["revenue"] / monthly["orders"]
sparklines = None if len(monthly) < 2 else monthly

total_revenue = df["revenue"].sum()
total_units = int(df["units"].sum())
total_orders = len(df)
avg_order = total_revenue / total_orders

sums: dict[str, Callable[[pd.DataFrame], float]] = {
    "Revenue": lambda d: d["revenue"].sum(),
    "Orders": lambda d: float(len(d)),
    "Units sold": lambda d: d["units"].sum(),
    "Avg order value": lambda d: d["revenue"].sum() / len(d),
}
kpis = [
    ("Revenue", money(total_revenue), "revenue"),
    ("Orders", f"{total_orders:,}", "orders"),
    ("Units sold", f"{total_units:,}", "units"),
    ("Avg order value", money(avg_order), "aov"),
]

with st.container(horizontal=True):
    for label, value, sparkline_column in kpis:
        delta = period_change(df, sums[label])
        st.metric(
            label,
            value,
            f"{delta:+.1%}" if delta is not None else None,
            delta_description="last 30 days vs. previous 30" if delta is not None else None,
            chart_data=(
                None if sparklines is None else sparklines[sparkline_column].tolist()
            ),
            chart_type="line",
            border=True,
            help=f"{label} over the selected period; delta compares the last 30 days to the previous 30.",
        )

# --- Revenue over time -------------------------------------------------------

daily = df.groupby("date", as_index=False)["revenue"].sum()
daily["avg_7d"] = daily["revenue"].rolling(7, min_periods=1).mean()
trend_change = daily["revenue"].iloc[-1] / daily["revenue"].iloc[0] - 1

with st.card(
    "Revenue over time",
    icon=":material/show_chart:",
    caption="Daily revenue with a 7-day moving average; drag the slider to zoom.",
):
    st.echarts_chart(
        {
            "legend": {},
            "tooltip": {"trigger": "axis", "valueFormatter": "$%,.0f"},
            "dataset": {"source": daily},
            "xAxis": {"type": "time"},
            "yAxis": {"type": "value", "scale": True},
            "dataZoom": [{"type": "inside"}, {"type": "slider"}],
            "series": [
                {
                    "type": "line",
                    "name": "Daily revenue",
                    "encode": {"x": "date", "y": "revenue"},
                    "showSymbol": False,
                    "areaStyle": {"opacity": 0.25},
                },
                {
                    "type": "line",
                    "name": "7-day average",
                    "encode": {"x": "date", "y": "avg_7d"},
                    "showSymbol": False,
                    "lineStyle": {"type": "dashed"},
                },
            ],
        },
        height=CHART_HEIGHT,
        alt=(
            f"Daily revenue from {first_day:%b %Y} to {last_day:%b %Y}, "
            f"{trend_change:+.0%} across the period"
        ),
    )

# --- Breakdowns by region and category ----------------------------------------


def breakdown_option(totals: pd.DataFrame, dimension: str) -> dict:
    """A single-series bar chart of revenue totals per ``dimension`` value."""
    return {
        "tooltip": {"valueFormatter": "$%,.0f"},
        "dataset": {"source": totals},
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value"},
        "series": [
            {
                "type": "bar",
                "encode": {"x": dimension, "y": "revenue"},
                "label": {"show": True, "position": "top", "formatter": "$%,.0f"},
            }
        ],
    }


region_totals = (
    df.groupby("region", as_index=False)["revenue"].sum().sort_values("revenue", ascending=False)
)
category_totals = (
    df.groupby("category", as_index=False)["revenue"].sum().sort_values("revenue", ascending=False)
)

with st.grid(2):
    with st.card(
        "Revenue by region",
        icon=":material/map:",
        caption="Totals across the selected period.",
    ):
        leader = region_totals.iloc[0]
        st.echarts_chart(
            breakdown_option(region_totals, "region"),
            height=BREAKDOWN_HEIGHT,
            alt=(
                f"Revenue by region, {leader['region']} highest at "
                f"{leader['revenue'] / total_revenue:.0%} of the total"
            ),
        )
    with st.card(
        "Revenue by product category",
        icon=":material/category:",
        caption="Totals across the selected period.",
    ):
        leader = category_totals.iloc[0]
        st.echarts_chart(
            breakdown_option(category_totals, "category"),
            height=BREAKDOWN_HEIGHT,
            alt=(
                f"Revenue by product category, {leader['category']} highest at "
                f"{leader['revenue'] / total_revenue:.0%} of the total"
            ),
        )

# --- Raw records --------------------------------------------------------------

with st.card(
    "Sales records",
    icon=":material/table:",
    caption=f"{len(df):,} records matching the current filters.",
):
    st.dataframe(
        df,
        column_config={
            "date": st.column_config.DateColumn("Date", format="YYYY-MM-DD"),
            "region": st.column_config.TextColumn("Region"),
            "category": st.column_config.TextColumn("Category"),
            "units": st.column_config.NumberColumn("Units", format="%d"),
            "revenue": st.column_config.NumberColumn("Revenue", format="$%.2f"),
        },
        hide_index=True,
        height=400,
        alt="Individual sales records with date, region, category, units, and revenue",
    )