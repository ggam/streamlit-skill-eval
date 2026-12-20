"""Sales dashboard: KPIs against target, trend, and regional/category breakdowns."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pandas as pd
import streamlit as st

from warehouse import REGIONS, daily_sales, monthly_targets

st.set_page_config(
    page_title="Sales dashboard",
    page_icon=":material/insights:",
    layout="wide",
)

DATA_START = date(2025, 1, 1)
DATA_END = date(2026, 11, 30)

PERIODS = ["3M", "6M", "12M", "YTD", "All"]
PERIOD_LABELS = {
    "3M": "Last 3 months",
    "6M": "Last 6 months",
    "12M": "Last 12 months",
    "YTD": "Year to date",
    "All": "All time",
}
DEFAULT_PERIOD = "12M"

CHART_HEIGHT = 320
KPI_HEIGHT = 186


@st.cache_data(ttl="15m")
def load_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load the warehouse once; period and region filters are applied locally."""
    with ThreadPoolExecutor(max_workers=2) as executor:
        sales_future = executor.submit(daily_sales, DATA_START, DATA_END)
        targets_future = executor.submit(monthly_targets)
        return sales_future.result(), targets_future.result()


def period_bounds(period: str) -> tuple[date, date]:
    end = DATA_END
    if period == "All":
        return DATA_START, end
    if period == "YTD":
        return date(end.year, 1, 1), end

    months = int(period.removesuffix("M"))
    month_index = end.year * 12 + end.month - 1 - (months - 1)
    year, month = divmod(month_index, 12)
    return date(year, month + 1, 1), end


def filter_data(
    sales: pd.DataFrame,
    targets: pd.DataFrame,
    start: date,
    end: date,
    regions: tuple[str, ...],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    in_period = (sales["date"] >= pd.Timestamp(start)) & (
        sales["date"] <= pd.Timestamp(end)
    )
    if regions:
        in_period &= sales["region"].isin(regions)
    filtered_sales = sales.loc[in_period].copy()

    month_start = pd.Timestamp(start).replace(day=1)
    month_end = pd.Timestamp(end).replace(day=1)
    in_months = (targets["month"] >= month_start) & (targets["month"] <= month_end)
    if regions:
        in_months &= targets["region"].isin(regions)
    return filtered_sales, targets.loc[in_months].copy()


def trend_frame(
    sales: pd.DataFrame, targets: pd.DataFrame, start: date, end: date
) -> pd.DataFrame:
    months = pd.date_range(
        pd.Timestamp(start).replace(day=1),
        pd.Timestamp(end).replace(day=1),
        freq="MS",
    )
    monthly_sales = (
        sales.assign(month=sales["date"].dt.to_period("M").dt.to_timestamp())
        .groupby("month")["revenue"]
        .sum()
    )
    monthly_targets = targets.groupby("month")["revenue_target"].sum()

    frame = pd.DataFrame({"month": months})
    frame["Revenue"] = frame["month"].map(monthly_sales).fillna(0.0)
    frame["Target"] = frame["month"].map(monthly_targets).fillna(0.0)
    frame["Variance"] = frame["Revenue"] - frame["Target"]
    frame["Attainment"] = frame["Revenue"] / frame["Target"].where(frame["Target"] > 0)
    return frame


def region_frame(
    sales: pd.DataFrame, targets: pd.DataFrame, regions: tuple[str, ...]
) -> pd.DataFrame:
    names = list(regions) if regions else REGIONS
    actual = sales.groupby("region", as_index=False).agg(
        Revenue=("revenue", "sum"), Orders=("orders", "sum")
    )
    target = targets.groupby("region", as_index=False).agg(
        Target=("revenue_target", "sum")
    )
    frame = (
        pd.DataFrame({"Region": names})
        .merge(actual, left_on="Region", right_on="region", how="left")
        .drop(columns="region")
        .merge(target, left_on="Region", right_on="region", how="left")
        .drop(columns="region")
    )
    frame[["Revenue", "Orders", "Target"]] = (
        frame[["Revenue", "Orders", "Target"]].fillna(0.0)
    )
    frame["Variance"] = frame["Revenue"] - frame["Target"]
    frame["Attainment"] = frame["Revenue"] / frame["Target"].where(frame["Target"] > 0)
    return frame.sort_values("Revenue", ascending=False, ignore_index=True)


def category_frame(sales: pd.DataFrame) -> pd.DataFrame:
    frame = (
        sales.groupby("category", as_index=False)
        .agg(Revenue=("revenue", "sum"), Orders=("orders", "sum"), Units=("units", "sum"))
        .sort_values("Revenue", ascending=False, ignore_index=True)
    )
    total = frame["Revenue"].sum()
    frame["Share"] = frame["Revenue"] / total if total else 0.0
    return frame


def csv_bytes(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False).encode("utf-8")


def money(value: float, signed: bool = False) -> str:
    sign = "+" if signed and value > 0 else ("-" if value < 0 else "")
    magnitude = abs(value)
    if magnitude >= 1_000_000:
        body = f"${magnitude / 1_000_000:,.2f}M"
    elif magnitude >= 1_000:
        body = f"${magnitude / 1_000:,.1f}K"
    else:
        body = f"${magnitude:,.0f}"
    return f"{sign}{body}"


def trend_export(period: str, regions: tuple[str, ...]) -> bytes:
    sales, targets = load_data()
    start, end = period_bounds(period)
    sales_f, targets_f = filter_data(sales, targets, start, end, regions)
    frame = trend_frame(sales_f, targets_f, start, end)
    export = pd.DataFrame(
        {
            "Month": frame["month"].dt.strftime("%Y-%m"),
            "Revenue": frame["Revenue"].round(2),
            "Target": frame["Target"].round(2),
            "Variance": frame["Variance"].round(2),
            "Attainment %": (frame["Attainment"] * 100).round(1),
        }
    )
    return csv_bytes(export)


def region_export(period: str, regions: tuple[str, ...]) -> bytes:
    sales, targets = load_data()
    start, end = period_bounds(period)
    sales_f, targets_f = filter_data(sales, targets, start, end, regions)
    frame = region_frame(sales_f, targets_f, regions)
    export = pd.DataFrame(
        {
            "Region": frame["Region"],
            "Revenue": frame["Revenue"].round(2),
            "Target": frame["Target"].round(2),
            "Variance": frame["Variance"].round(2),
            "Attainment %": (frame["Attainment"] * 100).round(1),
            "Orders": frame["Orders"].astype(int),
        }
    )
    return csv_bytes(export)


def category_export(period: str, regions: tuple[str, ...]) -> bytes:
    sales, targets = load_data()
    start, end = period_bounds(period)
    sales_f, _ = filter_data(sales, targets, start, end, regions)
    frame = category_frame(sales_f)
    export = pd.DataFrame(
        {
            "Category": frame["category"],
            "Revenue": frame["Revenue"].round(2),
            "Orders": frame["Orders"].astype(int),
            "Units": frame["Units"].astype(int),
            "Share %": (frame["Share"] * 100).round(1),
        }
    )
    return csv_bytes(export)


def reset_filters() -> None:
    st.session_state.period = DEFAULT_PERIOD
    st.session_state.regions = []


@st.fragment(parallel=True)
def kpi_row(period: str, regions: tuple[str, ...]) -> None:
    sales, targets = load_data()
    start, end = period_bounds(period)
    sales_f, targets_f = filter_data(sales, targets, start, end, regions)
    actual = float(sales_f["revenue"].sum())
    target = float(targets_f["revenue_target"].sum())
    variance = actual - target
    attainment = actual / target if target else None
    orders = int(sales_f["orders"].sum())
    trend = trend_frame(sales_f, targets_f, start, end)

    with st.grid(4, row_height=KPI_HEIGHT, gap="medium"):
        st.metric(
            "Revenue",
            money(actual),
            f"{attainment - 1:+.1%}" if attainment is not None else None,
            delta_description="vs target",
            chart_data=trend["Revenue"],
            chart_type="line",
            border=True,
            height="stretch",
        )
        st.metric("Revenue target", money(target), border=True, height="stretch")
        st.metric(
            "Variance to target",
            money(variance, signed=True),
            border=True,
            height="stretch",
        )
        st.metric("Orders", f"{orders:,}", border=True, height="stretch")


@st.fragment(parallel=True)
def revenue_trend_chart(period: str, regions: tuple[str, ...]) -> None:
    sales, targets = load_data()
    start, end = period_bounds(period)
    sales_f, targets_f = filter_data(sales, targets, start, end, regions)
    trend = trend_frame(sales_f, targets_f, start, end)
    chart_data = trend.assign(
        Month=trend["month"].dt.strftime("%b %Y")
    )[["Month", "Revenue", "Target"]]

    actual = float(trend["Revenue"].sum())
    target = float(trend["Target"].sum())
    attainment = actual / target if target else None
    alt = (
        f"Monthly revenue from {start:%b %Y} to {end:%b %Y}: "
        f"{money(actual)} actual versus {money(target)} target"
    )
    if attainment is not None:
        alt += f", {attainment:.0%} of target"

    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
            "legend": {"top": 0},
            "grid": {"left": 8, "right": 16, "top": 36, "bottom": 8, "containLabel": True},
            "dataset": {"source": chart_data},
            "xAxis": {
                "type": "category",
                "boundaryGap": False,
                "axisLabel": {"hideOverlap": True},
            },
            "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
            "series": [
                {
                    "type": "line",
                    "name": "Revenue",
                    "encode": {"x": "Month", "y": "Revenue"},
                    "smooth": True,
                    "showSymbol": False,
                    "areaStyle": {"opacity": 0.08},
                },
                {
                    "type": "line",
                    "name": "Target",
                    "encode": {"x": "Month", "y": "Target"},
                    "showSymbol": False,
                    "lineStyle": {"type": "dashed"},
                },
            ],
        },
        height=CHART_HEIGHT,
        alt=alt,
    )


@st.fragment(parallel=True)
def region_chart(period: str, regions: tuple[str, ...]) -> None:
    sales, targets = load_data()
    start, end = period_bounds(period)
    sales_f, targets_f = filter_data(sales, targets, start, end, regions)
    frame = region_frame(sales_f, targets_f, regions)
    chart_data = frame[["Region", "Revenue", "Target"]]

    if frame.empty:
        st.info("No sales match the selected filters.")
        return

    top = frame.iloc[0]
    alt = (
        f"Revenue by region versus target: {top['Region']} leads with "
        f"{money(top['Revenue'])} against a {money(top['Target'])} target"
    )
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
            "legend": {"top": 0},
            "grid": {"left": 8, "right": 16, "top": 36, "bottom": 8, "containLabel": True},
            "dataset": {"source": chart_data},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
            "series": [
                {
                    "type": "bar",
                    "name": "Revenue",
                    "encode": {"x": "Region", "y": "Revenue"},
                },
                {
                    "type": "bar",
                    "name": "Target",
                    "encode": {"x": "Region", "y": "Target"},
                },
            ],
        },
        height=CHART_HEIGHT,
        alt=alt,
    )


@st.fragment(parallel=True)
def category_chart(period: str, regions: tuple[str, ...]) -> None:
    sales, targets = load_data()
    start, end = period_bounds(period)
    sales_f, _ = filter_data(sales, targets, start, end, regions)
    frame = category_frame(sales_f)

    if frame.empty:
        st.info("No sales match the selected filters.")
        return

    chart_data = frame[["category", "Revenue"]].rename(columns={"category": "Category"})
    top = frame.iloc[0]
    alt = (
        f"Revenue by product category: {top['category']} leads with "
        f"{money(top['Revenue'])}, {top['Share']:.0%} of selected revenue"
    )
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
            "grid": {"left": 8, "right": 24, "top": 12, "bottom": 8, "containLabel": True},
            "dataset": {"source": chart_data},
            "xAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
            "yAxis": {"type": "category", "inverse": True},
            "series": [
                {
                    "type": "bar",
                    "name": "Revenue",
                    "encode": {"x": "Revenue", "y": "Category"},
                }
            ],
        },
        height=CHART_HEIGHT,
        alt=alt,
    )


# Header and global filters
with st.container(horizontal=True, vertical_alignment="center"):
    st.title("Sales dashboard", icon=":material/insights:", anchor=False)
    st.button(
        "Reset",
        icon=":material/restart_alt:",
        type="tertiary",
        on_click=reset_filters,
    )

with st.container(horizontal=True, vertical_alignment="bottom", gap="medium"):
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
        help="Leave empty to include all regions.",
    )

selected_regions = tuple(regions or [])
period = period or DEFAULT_PERIOD
start, end = period_bounds(period)
region_summary = ", ".join(selected_regions) if selected_regions else "All regions"
st.caption(
    f"{PERIOD_LABELS[period]} ({start:%b %Y}–{end:%b %Y}) · {region_summary}"
)

# KPI row: the main script draws the skeleton, the fragment fills it.
with st.skeleton(height=KPI_HEIGHT):
    kpi_row(period, selected_regions)

# Revenue trend
with st.card(
    "Revenue trend vs target",
    caption="Monthly revenue compared with the monthly target",
):
    with st.skeleton(height=CHART_HEIGHT):
        revenue_trend_chart(period, selected_regions)
    st.download_button(
        "Download trend CSV",
        lambda: trend_export(period, selected_regions),
        file_name=f"revenue_trend_{period}.csv",
        mime="text/csv",
        icon=":material/download:",
        type="tertiary",
        on_click="ignore",
        key="download_trend",
    )

region_col, category_col = st.columns(2)
with region_col.card(
    "Revenue by region",
    caption="Actual revenue versus target for the selected regions",
):
    with st.skeleton(height=CHART_HEIGHT):
        region_chart(period, selected_regions)
    st.download_button(
        "Download region CSV",
        lambda: region_export(period, selected_regions),
        file_name=f"revenue_by_region_{period}.csv",
        mime="text/csv",
        icon=":material/download:",
        type="tertiary",
        on_click="ignore",
        key="download_region",
    )

with category_col.card(
    "Revenue by product category",
    caption="Share of revenue across product categories",
):
    with st.skeleton(height=CHART_HEIGHT):
        category_chart(period, selected_regions)
    st.download_button(
        "Download category CSV",
        lambda: category_export(period, selected_regions),
        file_name=f"revenue_by_category_{period}.csv",
        mime="text/csv",
        icon=":material/download:",
        type="tertiary",
        on_click="ignore",
        key="download_category",
    )
