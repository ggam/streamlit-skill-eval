from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from warehouse import REGIONS, daily_sales, monthly_targets

st.set_page_config(
    page_title="Sales performance dashboard",
    page_icon=":material/insights:",
    layout="wide",
)

DATA_START = date(2025, 1, 1)
DATA_END = date(2026, 11, 30)
DEFAULT_PERIOD = "12M"

PERIODS = {
    "3M": "Last 3 months",
    "6M": "Last 6 months",
    "12M": "Last 12 months",
    "YTD": "Year to date",
    "All": "All time",
}
CHART_HEIGHT = 340
KPI_HEIGHT = 150
KPI_SKELETON_HEIGHT = 176


@st.cache_data(ttl="10m", refresh_mode="background", show_spinner=False)
def load_sales(start: date, end: date) -> pd.DataFrame:
    """Fetch daily sales for the selected date range from the warehouse."""
    return daily_sales(start, end)


@st.cache_data(ttl="1h", refresh_mode="background", show_spinner=False)
def load_targets() -> pd.DataFrame:
    """Fetch monthly revenue targets from the warehouse."""
    return monthly_targets()


def months_before_end(months_back: int) -> date:
    """Return the first day of the month ``months_back`` months before DATA_END."""
    month_index = DATA_END.year * 12 + (DATA_END.month - 1) - months_back
    year, month = divmod(month_index, 12)
    return date(year, month + 1, 1)


def period_bounds(period: str) -> tuple[date, date]:
    """Translate a period preset into inclusive start and end dates."""
    end = DATA_END
    if period == "3M":
        start = months_before_end(2)
    elif period == "6M":
        start = months_before_end(5)
    elif period == "12M":
        start = months_before_end(11)
    elif period == "YTD":
        start = date(end.year, 1, 1)
    else:
        start = DATA_START
    return max(start, DATA_START), end


def filter_regions(sales: pd.DataFrame, regions: list[str]) -> pd.DataFrame:
    """Keep sales for the selected regions (empty selection means all)."""
    if not regions:
        return sales
    return sales[sales["region"].isin(regions)]


def targets_for_range(
    targets: pd.DataFrame, start: date, end: date, regions: list[str]
) -> pd.DataFrame:
    """Prorate monthly targets to the selected date range and regions."""
    selected = targets[targets["region"].isin(regions)].copy()
    if selected.empty:
        return selected.assign(prorated_target=pd.Series(dtype="float64"))

    selected["month_end"] = selected["month"] + pd.offsets.MonthEnd(0)
    selected["overlap_start"] = selected["month"].clip(lower=pd.Timestamp(start))
    selected["overlap_end"] = selected["month_end"].clip(upper=pd.Timestamp(end))
    selected = selected[selected["overlap_start"] <= selected["overlap_end"]]
    selected["covered_days"] = (
        selected["overlap_end"] - selected["overlap_start"]
    ).dt.days + 1
    selected["prorated_target"] = (
        selected["revenue_target"]
        * selected["covered_days"]
        / selected["month"].dt.days_in_month
    )
    return selected


def build_trend(sales: pd.DataFrame) -> pd.DataFrame:
    """Aggregate sales into a daily revenue trend with a 7-day average."""
    if sales.empty:
        return pd.DataFrame(
            {
                "date": pd.Series(dtype="datetime64[ns]"),
                "revenue": pd.Series(dtype="float64"),
                "revenue_7d": pd.Series(dtype="float64"),
            }
        )
    trend = (
        sales.groupby("date", as_index=False)["revenue"]
        .sum()
        .sort_values("date")
        .reset_index(drop=True)
    )
    trend["revenue_7d"] = trend["revenue"].rolling(7, min_periods=1).mean()
    return trend


def build_region_table(
    sales: pd.DataFrame, targets: pd.DataFrame, regions: list[str]
) -> pd.DataFrame:
    """Revenue and prorated target by region, sorted by revenue."""
    actual = (
        sales.groupby("region", as_index=False)["revenue"]
        .sum()
        .set_index("region")
    )
    target = (
        targets.groupby("region")["prorated_target"].sum().rename("target")
        if not targets.empty
        else pd.Series(dtype="float64", name="target")
    )
    table = pd.DataFrame(index=regions).rename_axis("region")
    table = table.join(actual).join(target)
    table["revenue"] = table["revenue"].fillna(0.0)
    table["target"] = table["target"].fillna(0.0)
    table["variance"] = table["revenue"] - table["target"]
    # Avoid a divide-by-zero warning while keeping missing attainment as NaN.
    table["attainment"] = (table["revenue"] / table["target"]).where(
        table["target"] != 0
    )
    return (
        table.reset_index()[["region", "revenue", "target", "variance", "attainment"]]
        .sort_values("revenue", ascending=False)
        .reset_index(drop=True)
    )


def build_category_table(sales: pd.DataFrame) -> pd.DataFrame:
    """Revenue, orders, units, and share by product category."""
    if sales.empty:
        return pd.DataFrame(
            {
                "category": pd.Series(dtype="string"),
                "revenue": pd.Series(dtype="float64"),
                "orders": pd.Series(dtype="int64"),
                "units": pd.Series(dtype="int64"),
                "share": pd.Series(dtype="float64"),
            }
        )
    table = (
        sales.groupby("category", as_index=False)
        .agg(revenue=("revenue", "sum"), orders=("orders", "sum"), units=("units", "sum"))
        .sort_values("revenue", ascending=False)
        .reset_index(drop=True)
    )
    total = table["revenue"].sum()
    table["share"] = table["revenue"] / total if total else 0.0
    return table


def money(value: float) -> str:
    """Compact currency label for headline metrics."""
    sign = "-" if value < 0 else ""
    amount = abs(value)
    if amount >= 1_000_000:
        return f"{sign}${amount / 1_000_000:,.2f}M"
    if amount >= 1_000:
        return f"{sign}${amount / 1_000:,.1f}K"
    return f"{sign}${amount:,.0f}"


def signed_money(value: float) -> str:
    """Compact currency with an explicit sign, for metric deltas."""
    sign = "+" if value >= 0 else "-"
    amount = abs(value)
    if amount >= 1_000_000:
        return f"{sign}${amount / 1_000_000:,.2f}M"
    if amount >= 1_000:
        return f"{sign}${amount / 1_000:,.1f}K"
    return f"{sign}${amount:,.0f}"


def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def trend_csv(start: date, end: date, regions: list[str]) -> bytes:
    sales = filter_regions(load_sales(start, end), regions)
    trend = build_trend(sales)
    trend["date"] = trend["date"].dt.strftime("%Y-%m-%d")
    return csv_bytes(
        trend.rename(
            columns={
                "date": "Date",
                "revenue": "Revenue",
                "revenue_7d": "7-day average revenue",
            }
        )
    )


def region_csv(start: date, end: date, regions: list[str]) -> bytes:
    sales = filter_regions(load_sales(start, end), regions)
    targets = targets_for_range(load_targets(), start, end, regions)
    table = build_region_table(sales, targets, regions)
    return csv_bytes(
        table.rename(
            columns={
                "region": "Region",
                "revenue": "Revenue",
                "target": "Revenue target",
                "variance": "Variance to target",
                "attainment": "Target attainment",
            }
        )
    )


def category_csv(start: date, end: date, regions: list[str]) -> bytes:
    sales = filter_regions(load_sales(start, end), regions)
    table = build_category_table(sales)
    return csv_bytes(
        table.rename(
            columns={
                "category": "Product category",
                "revenue": "Revenue",
                "orders": "Orders",
                "units": "Units",
                "share": "Revenue share",
            }
        )
    )


@st.fragment(parallel=True)
def kpi_section(start: date, end: date, regions: list[str], period_label: str) -> None:
    sales = filter_regions(load_sales(start, end), regions)
    targets = targets_for_range(load_targets(), start, end, regions)

    revenue = float(sales["revenue"].sum()) if not sales.empty else 0.0
    target = float(targets["prorated_target"].sum()) if not targets.empty else 0.0
    orders = int(sales["orders"].sum()) if not sales.empty else 0
    variance = revenue - target
    attainment = revenue / target if target else None
    attainment_delta = attainment - 1 if attainment is not None else None

    with st.container(horizontal=True):
        st.metric(
            "Revenue",
            money(revenue),
            f"{attainment_delta:+.1%}" if attainment_delta is not None else None,
            delta_description="vs target",
            help="Total revenue for the selected period and regions, compared with the prorated target.",
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric(
            "Revenue target",
            money(target),
            help="Prorated monthly revenue target for the selected period and regions.",
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric(
            "Target attainment",
            f"{attainment:.1%}" if attainment is not None else "—",
            signed_money(variance) if target else None,
            delta_description="variance to target",
            help="Revenue divided by the revenue target; the delta is actual revenue minus target.",
            border=True,
            height=KPI_HEIGHT,
        )
        st.metric(
            "Orders",
            f"{orders:,}",
            help="Total orders for the selected period and regions.",
            border=True,
            height=KPI_HEIGHT,
        )

    if not sales.empty:
        start_label = sales["date"].min().strftime("%b %d, %Y")
        end_label = sales["date"].max().strftime("%b %d, %Y")
    else:
        start_label, end_label = f"{start:%b %d, %Y}", f"{end:%b %d, %Y}"

    region_text = (
        "all regions"
        if set(regions) == set(REGIONS)
        else ", ".join(regions)
    )
    if attainment is not None:
        comparison = (
            f"Revenue is {attainment:.1%} of target "
            f"({signed_money(variance)})."
        )
    else:
        comparison = "No target is available for this selection."
    st.caption(
        f"{period_label}: {start_label} – {end_label} · {region_text}. {comparison}"
    )


@st.fragment(parallel=True)
def trend_card(start: date, end: date, regions: list[str]) -> None:
    sales = filter_regions(load_sales(start, end), regions)
    trend = build_trend(sales)
    if trend.empty:
        st.info("No sales data for this selection.")
        return

    change = (
        trend["revenue"].iloc[-1] / trend["revenue"].iloc[0] - 1
        if trend["revenue"].iloc[0]
        else None
    )
    direction = "up" if change and change > 0 else "down"
    change_text = f"{abs(change):.1%}" if change is not None else "n/a"
    st.echarts_chart(
        {
            "dataset": {"source": trend},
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
                    "lineStyle": {"width": 1.5},
                    "areaStyle": {"opacity": 0.12},
                },
                {
                    "type": "line",
                    "name": "7-day average",
                    "encode": {"x": "date", "y": "revenue_7d"},
                    "showSymbol": False,
                    "lineStyle": {"width": 2.5},
                },
            ],
        },
        height=CHART_HEIGHT,
        alt=(
            f"Daily revenue from {trend['date'].iloc[0]:%b %d, %Y} to "
            f"{trend['date'].iloc[-1]:%b %d, %Y}, {direction} {change_text} "
            "from the first day to the last."
        ),
    )


@st.fragment(parallel=True)
def region_card(
    start: date, end: date, regions: list[str], period_label: str
) -> None:
    sales = filter_regions(load_sales(start, end), regions)
    targets = targets_for_range(load_targets(), start, end, regions)
    table = build_region_table(sales, targets, regions)
    if table.empty:
        st.info("No regional data for this selection.")
        return

    top = table.iloc[0]
    st.echarts_chart(
        {
            "dataset": {"source": table[["region", "revenue", "target"]]},
            "legend": {},
            "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
            "series": [
                {
                    "type": "bar",
                    "name": "Revenue",
                    "encode": {"x": "region", "y": "revenue"},
                },
                {
                    "type": "bar",
                    "name": "Target",
                    "encode": {"x": "region", "y": "target"},
                },
            ],
        },
        height=CHART_HEIGHT,
        alt=(
            f"Revenue and target by region for {period_label}: "
            f"{top['region']} leads at {money(top['revenue'])}."
        ),
    )


@st.fragment(parallel=True)
def category_card(start: date, end: date, regions: list[str]) -> None:
    sales = filter_regions(load_sales(start, end), regions)
    table = build_category_table(sales)
    if table.empty:
        st.info("No product category data for this selection.")
        return

    top = table.iloc[0]
    st.echarts_chart(
        {
            "dataset": {"source": table[["category", "revenue"]]},
            "tooltip": {
                "trigger": "axis",
                "axisPointer": {"type": "shadow"},
                "valueFormatter": "dollar",
            },
            "xAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
            "yAxis": {"type": "category", "inverse": True},
            "series": [
                {
                    "type": "bar",
                    "name": "Revenue",
                    "encode": {"x": "revenue", "y": "category"},
                }
            ],
        },
        height=CHART_HEIGHT,
        alt=(
            f"Revenue by product category: {top['category']} leads with "
            f"{top['share']:.0%} of revenue."
        ),
    )


def reset_filters() -> None:
    st.session_state["period"] = DEFAULT_PERIOD
    st.session_state["regions"] = list(REGIONS)


with st.container(horizontal=True, vertical_alignment="center"):
    st.title("Sales performance", icon=":material/insights:", anchor=False)
    st.button(
        "Reset filters",
        icon=":material/restart_alt:",
        type="tertiary",
        on_click=reset_filters,
    )

with st.container(horizontal=True, vertical_alignment="bottom", gap="large"):
    period = st.segmented_control(
        "Period",
        options=["3M", "6M", "12M", "YTD", "All"],
        default=DEFAULT_PERIOD,
        required=True,
        key="period",
        bind="query-params",
    )
    region_selection = st.pills(
        "Regions",
        REGIONS,
        default=REGIONS,
        selection_mode="multi",
        key="regions",
        bind="query-params",
        help="Leave empty to include all regions.",
    )

period = period or DEFAULT_PERIOD
selected_regions = [r for r in REGIONS if r in (region_selection or [])]
if not selected_regions:
    selected_regions = list(REGIONS)

start, end = period_bounds(period)
period_label = PERIODS.get(period, period)

with st.skeleton(height=KPI_SKELETON_HEIGHT):
    kpi_section(start, end, selected_regions, period_label)

with st.card(
    "Revenue trend",
    icon=":material/show_chart:",
    caption=f"Daily revenue and 7-day average · {period_label}",
) as card:
    card.header_extras.download_button(
        "Download CSV",
        data=lambda: trend_csv(start, end, selected_regions),
        file_name="revenue_trend.csv",
        mime="text/csv",
        icon=":material/download:",
        type="tertiary",
        size="small",
        on_click="ignore",
        key="download_trend",
    )
    with st.skeleton(height=CHART_HEIGHT):
        trend_card(start, end, selected_regions)

region_col, category_col = st.columns(2)
with region_col:
    with st.card(
        "Revenue by region",
        icon=":material/location_on:",
        caption="Actual revenue compared with target",
    ) as card:
        card.header_extras.download_button(
            "Download CSV",
            data=lambda: region_csv(start, end, selected_regions),
            file_name="revenue_by_region.csv",
            mime="text/csv",
            icon=":material/download:",
            type="tertiary",
            size="small",
            on_click="ignore",
            key="download_region",
        )
        with st.skeleton(height=CHART_HEIGHT):
            region_card(start, end, selected_regions, period_label)

with category_col:
    with st.card(
        "Revenue by product category",
        icon=":material/category:",
        caption="Share of revenue by product category",
    ) as card:
        card.header_extras.download_button(
            "Download CSV",
            data=lambda: category_csv(start, end, selected_regions),
            file_name="revenue_by_category.csv",
            mime="text/csv",
            icon=":material/download:",
            type="tertiary",
            size="small",
            on_click="ignore",
            key="download_category",
        )
        with st.skeleton(height=CHART_HEIGHT):
            category_card(start, end, selected_regions)
