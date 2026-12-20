from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

DATA_FILE = Path(__file__).resolve().with_name("sales.csv")
REQUIRED_COLUMNS = ["date", "region", "category", "units", "revenue"]
GRANULARITY_FREQUENCIES = {"Monthly": "MS", "Weekly": "W-MON", "Daily": "D"}
CATEGORY_PALETTE = ["#3B82F6", "#14B8A6", "#F59E0B", "#8B5CF6", "#EC4899", "#64748B"]
PRIMARY_COLOR = "#3B82F6"
GRID_LINE_COLOR = "rgba(148, 163, 184, 0.25)"
AXIS_LINE_COLOR = "rgba(148, 163, 184, 0.45)"


@st.cache_data(ttl=3600, max_entries=2)
def load_sales(path: str) -> pd.DataFrame:
    sales = pd.read_csv(path)
    missing = [column for column in REQUIRED_COLUMNS if column not in sales.columns]
    if missing:
        raise ValueError(f"sales.csv is missing required columns: {', '.join(missing)}")

    sales = sales.loc[:, REQUIRED_COLUMNS].copy()
    sales["date"] = pd.to_datetime(sales["date"], errors="coerce")
    sales["units"] = pd.to_numeric(sales["units"], errors="coerce")
    sales["revenue"] = pd.to_numeric(sales["revenue"], errors="coerce")
    sales = sales.dropna(subset=REQUIRED_COLUMNS)

    sales["region"] = sales["region"].astype(str).str.strip()
    sales["category"] = sales["category"].astype(str).str.strip()
    sales = sales.loc[(sales["region"] != "") & (sales["category"] != "")].copy()
    sales["units"] = sales["units"].astype(int)
    sales["revenue"] = sales["revenue"].astype(float)

    if sales.empty:
        raise ValueError("sales.csv contains no valid rows.")
    return sales.reset_index(drop=True)


def format_money(value: float) -> str:
    magnitude = abs(value)
    if magnitude >= 1_000_000:
        return f"${value / 1_000_000:,.2f}M"
    if magnitude >= 10_000:
        return f"${value / 1_000:,.1f}K"
    return f"${value:,.0f}"


def format_date_span(start: date, end: date) -> str:
    first = f"{start:%b} {start.day}, {start.year}"
    if start == end:
        return first
    return f"{first} – {end:%b} {end.day}, {end.year}"


def normalize_date_range(value: object) -> tuple[date, date] | None:
    if isinstance(value, (tuple, list)):
        items = list(value)
        if (
            len(items) == 2
            and isinstance(items[0], date)
            and isinstance(items[1], date)
        ):
            start, end = items
            return (start, end) if start <= end else (end, start)
    return None


def format_period(period_start: pd.Timestamp, granularity: str) -> str:
    if granularity == "Monthly":
        return f"{period_start:%b} {period_start.year}"
    return f"{period_start:%b} {period_start.day}, {period_start.year}"


def format_period_tooltip(period_start: pd.Timestamp, granularity: str, partial: bool) -> str:
    if granularity == "Weekly":
        label = f"Week of {period_start:%b} {period_start.day}, {period_start.year}"
    else:
        label = format_period(period_start, granularity)
    return f"{label} (partial)" if partial else label


def period_end(period_start: pd.Timestamp, granularity: str) -> pd.Timestamp:
    if granularity == "Monthly":
        return period_start + pd.offsets.MonthBegin(1)
    if granularity == "Weekly":
        return period_start + pd.Timedelta(days=7)
    return period_start + pd.Timedelta(days=1)


def build_trend(
    sales: pd.DataFrame,
    granularity: str,
    start_ts: pd.Timestamp,
    end_exclusive: pd.Timestamp,
) -> pd.DataFrame:
    frequency = GRANULARITY_FREQUENCIES[granularity]
    totals = (
        sales.set_index("date")["revenue"]
        .resample(frequency, label="left", closed="left")
        .sum()
    )
    periods: list[str] = []
    tooltip_periods: list[str] = []
    partial: list[bool] = []
    for period in totals.index:
        is_partial = period < start_ts or period_end(period, granularity) > end_exclusive
        periods.append(format_period(period, granularity))
        tooltip_periods.append(format_period_tooltip(period, granularity, is_partial))
        partial.append(is_partial)
    return pd.DataFrame(
        {
            "period": periods,
            "revenue": totals.to_numpy(),
            "tooltip_period": tooltip_periods,
            "revenue_label": [format_money(value) for value in totals.to_numpy()],
            "partial": partial,
        }
    )


def build_breakdown(sales: pd.DataFrame, column: str, total_revenue: float) -> pd.DataFrame:
    stats = (
        sales.groupby(column, as_index=False)["revenue"]
        .sum()
        .sort_values("revenue", ascending=False)
        .reset_index(drop=True)
    )
    stats["share"] = stats["revenue"] / total_revenue * 100 if total_revenue > 0 else 0.0
    stats["label"] = [
        f"{format_money(revenue)} · {share:.1f}%"
        for revenue, share in zip(stats["revenue"], stats["share"], strict=True)
    ]
    return stats


def percent_change(current: float, previous: float) -> float | None:
    if previous <= 0:
        return None
    return (current - previous) / previous * 100


def format_delta(value: float | None) -> str | None:
    if value is None:
        return None
    rounded = round(value, 1)
    return "+0.0%" if rounded == 0 else f"{rounded:+.1f}%"


def trend_chart_spec(trend: pd.DataFrame) -> dict[str, Any]:
    source = trend.loc[:, ["period", "revenue", "tooltip_period", "revenue_label"]]
    return {
        "dataset": {"source": source},
        "grid": {"left": 78, "right": 40, "top": 16, "bottom": 36},
        "tooltip": {
            "trigger": "axis",
            "formatter": "{@tooltip_period}<br/>{@revenue_label} revenue",
            "axisPointer": {
                "type": "line",
                "lineStyle": {"color": AXIS_LINE_COLOR, "type": "dashed"},
            },
        },
        "xAxis": {
            "type": "category",
            "boundaryGap": False,
            "axisTick": {"show": False},
            "axisLine": {"lineStyle": {"color": AXIS_LINE_COLOR}},
            "axisLabel": {"hideOverlap": True},
        },
        "yAxis": {
            "type": "value",
            "axisLine": {"show": False},
            "axisTick": {"show": False},
            "axisLabel": {"formatter": "$%,.0f"},
            "splitLine": {"lineStyle": {"color": GRID_LINE_COLOR}},
        },
        "series": [
            {
                "name": "Revenue",
                "type": "line",
                "encode": {"x": "period", "y": "revenue"},
                "smooth": 0.25,
                "showSymbol": len(trend) <= 31,
                "symbol": "circle",
                "symbolSize": 7,
                "lineStyle": {"color": PRIMARY_COLOR, "width": 3},
                "itemStyle": {"color": PRIMARY_COLOR},
                "areaStyle": {"color": PRIMARY_COLOR, "opacity": 0.12},
                "emphasis": {"focus": "series"},
            }
        ],
    }


def region_chart_spec(region_stats: pd.DataFrame) -> dict[str, Any]:
    source = region_stats.sort_values("revenue", ascending=True).loc[
        :, ["region", "revenue", "label"]
    ]
    return {
        "dataset": {"source": source},
        "grid": {"left": 12, "right": 122, "top": 12, "bottom": 12, "containLabel": True},
        "tooltip": {
            "trigger": "item",
            "formatter": "{b}<br/>{@label} of revenue",
        },
        "xAxis": {"type": "value", "show": False},
        "yAxis": {
            "type": "category",
            "axisTick": {"show": False},
            "axisLine": {"show": False},
            "axisLabel": {"fontSize": 13, "fontWeight": 500, "margin": 12},
        },
        "series": [
            {
                "name": "Revenue",
                "type": "bar",
                "encode": {"x": "revenue", "y": "region"},
                "barMaxWidth": 26,
                "itemStyle": {"color": PRIMARY_COLOR, "borderRadius": [0, 6, 6, 0]},
                "label": {
                    "show": True,
                    "position": "right",
                    "formatter": "{@label}",
                    "fontSize": 12,
                    "fontWeight": 600,
                },
                "emphasis": {"itemStyle": {"opacity": 0.82}},
            }
        ],
    }


def category_chart_spec(category_stats: pd.DataFrame, total_revenue: float) -> dict[str, Any]:
    source = category_stats.loc[:, ["category", "revenue", "label"]]
    return {
        "color": CATEGORY_PALETTE,
        "dataset": {"source": source},
        "tooltip": {
            "trigger": "item",
            "formatter": "{b}<br/>{@label} of revenue",
        },
        "legend": {
            "bottom": 0,
            "left": "center",
            "icon": "circle",
            "itemWidth": 10,
            "itemHeight": 10,
            "itemGap": 16,
        },
        "title": {
            "text": format_money(total_revenue),
            "subtext": "Total revenue",
            "left": "center",
            "top": "34%",
            "textAlign": "center",
            "textStyle": {"fontSize": 19, "fontWeight": 600},
            "subtextStyle": {"fontSize": 11},
        },
        "series": [
            {
                "name": "Revenue",
                "type": "pie",
                "radius": ["50%", "74%"],
                "center": ["50%", "43%"],
                "encode": {"itemName": "category", "value": "revenue"},
                "itemStyle": {
                    "borderColor": "rgba(0, 0, 0, 0)",
                    "borderRadius": 5,
                    "borderWidth": 2,
                },
                "label": {"show": False},
                "labelLine": {"show": False},
                "emphasis": {"scale": True, "scaleSize": 4},
            }
        ],
    }


def main() -> None:
    st.set_page_config(
        page_title="Sales explorer",
        page_icon=":material/monitoring:",
        layout="wide",
    )

    try:
        sales = load_sales(str(DATA_FILE))
    except FileNotFoundError:
        st.error("Could not find sales.csv next to streamlit_app.py.")
        st.stop()
    except Exception as exc:
        st.error(f"Could not load sales.csv: {exc}")
        st.stop()

    min_date = sales["date"].min().date()
    max_date = sales["date"].max().date()
    all_regions = sorted(sales["region"].unique().tolist())
    all_categories = sorted(sales["category"].unique().tolist())

    with st.sidebar:
        st.header("Filters")
        date_range = st.date_input(
            "Date range",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
            format="YYYY-MM-DD",
            key="date_range",
        )
        selected_regions = st.multiselect(
            "Region",
            options=all_regions,
            default=all_regions,
            key="region_filter",
        )
        selected_categories = st.multiselect(
            "Product category",
            options=all_categories,
            default=all_categories,
            key="category_filter",
        )
        granularity = st.segmented_control(
            "Time granularity",
            options=list(GRANULARITY_FREQUENCIES),
            default="Monthly",
            required=True,
            key="granularity",
            width="stretch",
        )
        if granularity not in GRANULARITY_FREQUENCIES:
            granularity = "Monthly"

        st.caption(f"Data: {format_date_span(min_date, max_date)}")

    st.title("Sales explorer")
    st.caption(
        "Explore revenue trends and product mix across regions. "
        "Use the filters to drill into a period or segment."
    )

    if not selected_regions or not selected_categories:
        st.warning("Select at least one region and one product category to see results.")
        st.stop()

    resolved_range = normalize_date_range(date_range)
    start_date, end_date = resolved_range or (min_date, max_date)
    start_ts = pd.Timestamp(start_date)
    end_exclusive = pd.Timestamp(end_date) + pd.Timedelta(days=1)

    region_mask = sales["region"].isin(selected_regions)
    category_mask = sales["category"].isin(selected_categories)
    selected_mask = (
        region_mask
        & category_mask
        & (sales["date"] >= start_ts)
        & (sales["date"] < end_exclusive)
    )
    filtered = sales.loc[selected_mask].copy()

    if filtered.empty:
        st.warning("No sales match the selected filters. Try widening the date range or segments.")
        st.stop()

    with st.sidebar:
        st.download_button(
            "Download filtered CSV",
            data=filtered.to_csv(index=False).encode("utf-8"),
            file_name="filtered_sales.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch",
        )

    period_days = (end_date - start_date).days + 1
    prior_start = start_ts - pd.Timedelta(days=period_days)
    prior = sales.loc[
        region_mask
        & category_mask
        & (sales["date"] >= prior_start)
        & (sales["date"] < start_ts)
    ]
    has_prior = prior_start >= sales["date"].min().normalize() and not prior.empty

    total_revenue = float(filtered["revenue"].sum())
    total_units = int(filtered["units"].sum())
    transactions = len(filtered)
    average_order_value = total_revenue / transactions

    if has_prior:
        prior_revenue = float(prior["revenue"].sum())
        prior_units = int(prior["units"].sum())
        prior_transactions = len(prior)
        prior_average_order_value = prior_revenue / prior_transactions
        revenue_delta = percent_change(total_revenue, prior_revenue)
        units_delta = percent_change(float(total_units), float(prior_units))
        transactions_delta = percent_change(float(transactions), float(prior_transactions))
        average_order_delta = percent_change(average_order_value, prior_average_order_value)
    else:
        revenue_delta = units_delta = transactions_delta = average_order_delta = None

    delta_description = "vs prior period"
    kpi_columns = st.columns(4, gap="small")
    with kpi_columns[0]:
        st.metric(
            "Total revenue",
            format_money(total_revenue),
            delta=format_delta(revenue_delta),
            delta_description=delta_description if revenue_delta is not None else None,
            icon=":material/payments:",
            help="Sum of revenue for the selected transactions.",
            border=True,
            height="stretch",
        )
    with kpi_columns[1]:
        st.metric(
            "Units sold",
            f"{total_units:,}",
            delta=format_delta(units_delta),
            delta_description=delta_description if units_delta is not None else None,
            icon=":material/inventory_2:",
            help="Total units across the selected transactions.",
            border=True,
            height="stretch",
        )
    with kpi_columns[2]:
        st.metric(
            "Transactions",
            f"{transactions:,}",
            delta=format_delta(transactions_delta),
            delta_description=delta_description if transactions_delta is not None else None,
            icon=":material/receipt_long:",
            help="Each row in the data counts as one transaction.",
            border=True,
            height="stretch",
        )
    with kpi_columns[3]:
        st.metric(
            "Average order value",
            f"${average_order_value:,.0f}",
            delta=format_delta(average_order_delta),
            delta_description=delta_description if average_order_delta is not None else None,
            icon=":material/shopping_cart:",
            help="Total revenue divided by transactions.",
            border=True,
            height="stretch",
        )

    period_label = format_date_span(start_date, end_date)
    st.caption(
        f"Showing **{transactions:,}** transactions from **{period_label}** · "
        f"{len(selected_regions)} of {len(all_regions)} regions · "
        f"{len(selected_categories)} of {len(all_categories)} product categories"
    )

    trend = build_trend(filtered, granularity, start_ts, end_exclusive)
    peak_index = trend["revenue"].idxmax()
    peak_period = str(trend.loc[peak_index, "period"])
    peak_revenue = float(trend.loc[peak_index, "revenue"])
    period_noun = "period" if len(trend) == 1 else "periods"
    trend_alt = (
        f"Line chart of {granularity.lower()} revenue with {len(trend):,} {period_noun}. "
        f"Revenue peaks at {format_money(peak_revenue)} in {peak_period}."
    )

    with st.card(
        "Revenue over time",
        caption=f"{granularity} totals · {len(trend):,} {period_noun}",
        icon=":material/show_chart:",
        help=(
            "Periods are calendar months, weeks starting on Monday, or days. "
            "Partial periods at the edges are labeled in the tooltip."
        ),
    ):
        st.echarts_chart(trend_chart_spec(trend), height=340, alt=trend_alt)

    region_stats = build_breakdown(filtered, "region", total_revenue)
    category_stats = build_breakdown(filtered, "category", total_revenue)

    top_region = region_stats.iloc[0]
    top_region_name = str(top_region["region"])
    top_region_revenue = float(top_region["revenue"])
    top_region_share = float(top_region["share"])
    region_alt = (
        f"Horizontal bar chart of revenue by region. {top_region_name} leads with "
        f"{format_money(top_region_revenue)}, or {top_region_share:.1f}% of total revenue."
    )

    top_category = category_stats.iloc[0]
    top_category_name = str(top_category["category"])
    top_category_share = float(top_category["share"])
    category_alt = (
        f"Donut chart of revenue by product category. {top_category_name} is the largest "
        f"category at {top_category_share:.1f}% of total revenue."
    )

    left, right = st.columns(2, gap="medium")
    with left:
        with st.card("Revenue by region", caption="Share of selected revenue", icon=":material/public:"):
            st.echarts_chart(region_chart_spec(region_stats), height=300, alt=region_alt)
    with right:
        with st.card(
            "Revenue by product category",
            caption="Share of selected revenue",
            icon=":material/category:",
        ):
            st.echarts_chart(
                category_chart_spec(category_stats, total_revenue),
                height=300,
                alt=category_alt,
            )

    with st.expander("Region and category detail", icon=":material/table_chart:"):
        matrix_tab, transactions_tab = st.tabs(["Region × category", "Transactions"])
        with matrix_tab:
            matrix = filtered.pivot_table(
                index="region",
                columns="category",
                values="revenue",
                aggfunc="sum",
                fill_value=0.0,
            )
            matrix["Total"] = matrix.sum(axis=1)
            matrix = matrix.sort_values("Total", ascending=False)
            matrix.loc["Total"] = matrix.sum(axis=0)
            matrix = matrix.reset_index().rename(columns={"region": "Region"})
            matrix.columns.name = None

            matrix_config = {
                column: st.column_config.NumberColumn(format="$%,.0f")
                for column in matrix.columns
                if column != "Region"
            }
            st.dataframe(
                matrix,
                hide_index=True,
                width="stretch",
                column_config=matrix_config,
                alt=(
                    f"Table of revenue by region and product category for the selected filters, "
                    f"totaling {format_money(total_revenue)}."
                ),
            )
            st.caption("Revenue in USD. Columns and the final row show totals for the current filters.")

        with transactions_tab:
            transactions_table = filtered.sort_values("date", ascending=False).loc[
                :, REQUIRED_COLUMNS
            ]
            transaction_config = {
                "date": st.column_config.DateColumn("Date", format="iso8601"),
                "region": st.column_config.TextColumn("Region"),
                "category": st.column_config.TextColumn("Product category"),
                "units": st.column_config.NumberColumn("Units", format="%,d"),
                "revenue": st.column_config.NumberColumn("Revenue", format="$%,.2f"),
            }
            st.dataframe(
                transactions_table,
                hide_index=True,
                width="stretch",
                height=340,
                column_config=transaction_config,
                alt=(
                    "Transactions table sorted by date, newest first, with region, "
                    "product category, units, and revenue for each sale."
                ),
            )


if __name__ == "__main__":
    main()
