"""Interactive sales dashboard for sales.csv."""

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA_PATH = Path(__file__).parent / "sales.csv"

st.set_page_config(
    page_title="Sales Explorer",
    page_icon="📈",
    layout="wide",
)

REGION_COLORS = {
    "North": "#4C78A8",
    "South": "#F58518",
    "East": "#54A24B",
    "West": "#B279A2",
}
CATEGORY_COLORS = {
    "Software": "#4C78A8",
    "Hardware": "#F58518",
    "Services": "#54A24B",
    "Training": "#B279A2",
}
CURRENCY_FORMAT = "$,.0f"


@st.cache_data
def load_data(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["date"])
    df = df.dropna(subset=["date", "region", "category", "units", "revenue"])
    df["date"] = pd.to_datetime(df["date"])
    df["revenue"] = pd.to_numeric(df["revenue"], errors="coerce")
    df["units"] = pd.to_numeric(df["units"], errors="coerce")
    df = df.dropna(subset=["units", "revenue"])
    df["units"] = df["units"].astype(int)
    return df.sort_values("date").reset_index(drop=True)


@st.cache_data
def load_filters(path: str) -> dict:
    df = load_data(path)
    return {
        "min_date": df["date"].min().date(),
        "max_date": df["date"].max().date(),
        "regions": sorted(df["region"].unique()),
        "categories": sorted(df["category"].unique()),
    }


def format_currency(value: float) -> str:
    return f"${value:,.0f}"


def pct_delta(current: float, previous: float | None) -> str | None:
    if previous is None or previous == 0:
        return None
    return f"{(current - previous) / previous:+.1%}"


def prior_period_frame(
    df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp
) -> pd.DataFrame:
    """Return rows from the equivalent window immediately before start..end."""
    start = pd.Timestamp(start)
    end = pd.Timestamp(end)
    span = end - start
    prev_start = start - span - pd.Timedelta(days=1)
    prev_end = start - pd.Timedelta(days=1)
    return df[(df["date"] >= prev_start) & (df["date"] <= prev_end)]


def filter_data(
    df: pd.DataFrame,
    start: pd.Timestamp,
    end: pd.Timestamp,
    regions: list[str],
    categories: list[str],
) -> pd.DataFrame:
    mask = (
        (df["date"] >= start)
        & (df["date"] <= end)
        & (df["region"].isin(regions))
        & (df["category"].isin(categories))
    )
    return df.loc[mask].copy()


def time_series(df: pd.DataFrame, granularity: str) -> pd.DataFrame:
    freq = {"Daily": "D", "Weekly": "W-MON", "Monthly": "MS"}[granularity]
    grouped = (
        df.set_index("date")
        .resample(freq)
        .agg(revenue=("revenue", "sum"), units=("units", "sum"), orders=("revenue", "size"))
        .reset_index()
    )
    # Drop empty periods introduced by resampling when there are gaps.
    return grouped[(grouped["orders"] > 0) | (grouped["revenue"] != 0)]


def revenue_chart(ts: pd.DataFrame) -> alt.Chart:
    base = alt.Chart(ts)
    area = base.mark_area(
        line={"color": "#4C78A8", "strokeWidth": 2},
        color=alt.Gradient(
            gradient="linear",
            stops=[
                alt.GradientStop(color="#4C78A8", offset=0),
                alt.GradientStop(color="rgba(76,120,168,0.05)", offset=1),
            ],
            x1=1,
            x2=1,
            y1=1,
            y2=0,
        ),
    ).encode(
        x=alt.X("date:T", title=None, axis=alt.Axis(format="%b %Y")),
        y=alt.Y(
            "revenue:Q",
            title="Revenue",
            axis=alt.Axis(format=CURRENCY_FORMAT, grid=True),
        ),
        tooltip=[
            alt.Tooltip("date:T", title="Period", format="%b %d, %Y"),
            alt.Tooltip("revenue:Q", title="Revenue", format="$,.2f"),
            alt.Tooltip("orders:Q", title="Orders", format=","),
            alt.Tooltip("units:Q", title="Units", format=","),
        ],
    )
    return area.properties(height=340).interactive()


def bar_chart(
    summary: pd.DataFrame, dimension: str, colors: dict[str, str]
) -> alt.Chart:
    base = alt.Chart(summary)
    bars = base.mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6).encode(
        x=alt.X(f"{dimension}:N", title=None, sort="-y"),
        y=alt.Y(
            "revenue:Q",
            title="Revenue",
            axis=alt.Axis(format=CURRENCY_FORMAT),
        ),
        color=alt.Color(
            f"{dimension}:N",
            scale=alt.Scale(domain=list(colors), range=list(colors.values())),
            legend=None,
        ),
        tooltip=[
            alt.Tooltip(f"{dimension}:N", title=dimension.title()),
            alt.Tooltip("revenue:Q", title="Revenue", format="$,.2f"),
            alt.Tooltip("units:Q", title="Units", format=","),
            alt.Tooltip("orders:Q", title="Orders", format=","),
            alt.Tooltip("share:Q", title="Revenue share", format=".1%"),
        ],
    )
    labels = base.mark_text(dy=-12, fontSize=11, color="#374151").encode(
        x=alt.X(f"{dimension}:N", sort="-y"),
        y=alt.Y("revenue:Q"),
        text=alt.Text("revenue:Q", format="$.2s"),
    )
    return (bars + labels).properties(height=320)


def main() -> None:
    if not DATA_PATH.exists():
        st.error(f"Could not find {DATA_PATH.name}. Place it next to this app.")
        return

    df = load_data(str(DATA_PATH))
    meta = load_filters(str(DATA_PATH))

    st.title("📈 Sales Explorer")
    st.caption("Explore revenue, units, and performance by region and product category.")

    with st.sidebar:
        st.header("Filters")
        date_range = st.date_input(
            "Date range",
            value=(meta["min_date"], meta["max_date"]),
            min_value=meta["min_date"],
            max_value=meta["max_date"],
            format="YYYY-MM-DD",
        )

        if isinstance(date_range, (tuple, list)):
            if len(date_range) == 2:
                start_date, end_date = date_range
            elif len(date_range) == 1:
                start_date = end_date = date_range[0]
            else:
                start_date, end_date = meta["min_date"], meta["max_date"]
        else:
            start_date = end_date = date_range

        if start_date > end_date:
            st.error("Start date must be on or before end date.")
            return

        regions = st.multiselect(
            "Region",
            options=meta["regions"],
            default=meta["regions"],
        )
        categories = st.multiselect(
            "Product category",
            options=meta["categories"],
            default=meta["categories"],
        )

        st.divider()
        granularity = st.radio(
            "Time granularity",
            options=["Daily", "Weekly", "Monthly"],
            index=2,
            horizontal=False,
        )

    start = pd.Timestamp(start_date)
    end = pd.Timestamp(end_date)
    filtered = filter_data(df, start, end, regions, categories)

    if filtered.empty:
        st.warning("No sales match the selected filters. Try widening your selection.")
        return

    # ---- KPI calculations -------------------------------------------------
    total_revenue = float(filtered["revenue"].sum())
    total_units = int(filtered["units"].sum())
    orders = int(len(filtered))
    avg_order_value = total_revenue / orders if orders else 0.0

    prior_source = df[
        df["region"].isin(regions) & df["category"].isin(categories)
    ]
    prior = prior_period_frame(prior_source, start, end)
    has_prior = not prior.empty
    prior_revenue = float(prior["revenue"].sum()) if has_prior else None
    prior_units = int(prior["units"].sum()) if has_prior else None
    prior_orders = int(len(prior)) if has_prior else None
    prior_aov = (
        float(prior["revenue"].sum() / len(prior)) if has_prior and len(prior) else None
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric(
        "Total revenue",
        format_currency(total_revenue),
        delta=pct_delta(total_revenue, prior_revenue),
        help="Sum of revenue for the selected period and filters.",
    )
    k2.metric(
        "Units sold",
        f"{total_units:,}",
        delta=pct_delta(total_units, prior_units),
        help="Total units sold in the selected period.",
    )
    k3.metric(
        "Orders",
        f"{orders:,}",
        delta=pct_delta(orders, prior_orders),
        help="Number of sales line items (rows) in the selected period.",
    )
    k4.metric(
        "Avg order value",
        format_currency(avg_order_value),
        delta=pct_delta(avg_order_value, prior_aov),
        help="Revenue divided by number of orders.",
    )
    if has_prior:
        st.caption("Deltas compare the selected period with the preceding period of equal length.")
    else:
        st.caption("No earlier data is available for a period-over-period comparison.")

    st.divider()

    # ---- Revenue over time ------------------------------------------------
    st.subheader("Revenue over time")
    ts = time_series(filtered, granularity)
    st.altair_chart(revenue_chart(ts), width="stretch")

    # ---- Breakdowns -------------------------------------------------------
    st.subheader("Breakdown by region and product category")
    col1, col2 = st.columns(2)

    region_summary = (
        filtered.groupby("region", as_index=False)
        .agg(revenue=("revenue", "sum"), units=("units", "sum"), orders=("revenue", "size"))
        .sort_values("revenue", ascending=False)
    )
    region_summary["share"] = region_summary["revenue"] / total_revenue

    category_summary = (
        filtered.groupby("category", as_index=False)
        .agg(revenue=("revenue", "sum"), units=("units", "sum"), orders=("revenue", "size"))
        .sort_values("revenue", ascending=False)
    )
    category_summary["share"] = category_summary["revenue"] / total_revenue

    with col1:
        st.markdown("**Revenue by region**")
        st.altair_chart(
            bar_chart(region_summary, "region", REGION_COLORS), width="stretch"
        )

    with col2:
        st.markdown("**Revenue by product category**")
        st.altair_chart(
            bar_chart(category_summary, "category", CATEGORY_COLORS), width="stretch"
        )

    with st.expander("View breakdown tables"):
        table_col1, table_col2 = st.columns(2)
        display_cols = ["revenue", "share", "units", "orders"]
        for container, summary, dim in (
            (table_col1, region_summary, "region"),
            (table_col2, category_summary, "category"),
        ):
            with container:
                st.dataframe(
                    summary[[dim, *display_cols]].rename(
                        columns={
                            dim: dim.title(),
                            "revenue": "Revenue",
                            "share": "Revenue share",
                            "units": "Units",
                            "orders": "Orders",
                        }
                    ),
                    hide_index=True,
                    width="stretch",
                    column_config={
                        "Revenue": st.column_config.NumberColumn(format="$%.2f"),
                        "Revenue share": st.column_config.NumberColumn(format="percent"),
                        "Units": st.column_config.NumberColumn(format="%d"),
                        "Orders": st.column_config.NumberColumn(format="%d"),
                    },
                )

    st.caption(
        f"Showing {len(filtered):,} of {len(df):,} sales rows from "
        f"{start_date:%b %d, %Y} to {end_date:%b %d, %Y}."
    )


if __name__ == "__main__":
    main()
