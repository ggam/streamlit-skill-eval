from pathlib import Path

import pandas as pd
import streamlit as st

DATA_PATH = Path(__file__).parent / "sales.csv"

st.set_page_config(page_title="Sales Explorer", page_icon="📈", layout="wide")


@st.cache_data(ttl=3600, max_entries=1)
def load_data(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["date"])
    df["date"] = df["date"].dt.normalize()
    return df


def revenue_over_time(
    df: pd.DataFrame, granularity: str, split_col: str | None
) -> dict:
    freq = {"Daily": "D", "Weekly": "W", "Monthly": "M"}[granularity]
    ts = df.assign(period=df["date"].dt.to_period(freq).dt.start_time)

    if split_col is None:
        source = ts.groupby("period", as_index=False)["revenue"].sum()
        value_cols = ["revenue"]
    else:
        source = (
            ts.groupby(["period", split_col])["revenue"]
            .sum()
            .unstack(split_col)
            .fillna(0.0)
            .reset_index()
        )
        value_cols = [col for col in source.columns if col != "period"]

    series = [
        {
            "type": "line",
            "name": col if split_col is not None else "Revenue",
            "encode": {"x": "period", "y": col},
            "showSymbol": granularity != "Daily",
            "lineStyle": {"width": 2.5},
        }
        for col in value_cols
    ]
    spec: dict = {
        "dataset": {"source": source},
        "tooltip": {"trigger": "axis", "valueFormatter": "$%,.2f"},
        "grid": {
            "left": 10,
            "right": 20,
            "top": 40 if split_col is not None else 20,
            "bottom": 10,
            "containLabel": True,
        },
        "xAxis": {"type": "time"},
        "yAxis": {"type": "value", "axisLabel": {"formatter": "$%,.0f"}},
        "series": series,
    }
    if split_col is not None:
        spec["legend"] = {"top": 0}
    return spec


def breakdown_bar(df: pd.DataFrame, column: str) -> dict:
    agg = (
        df.groupby(column, as_index=False)["revenue"]
        .sum()
        .sort_values("revenue", ascending=False)
    )
    return {
        "dataset": {"source": agg[[column, "revenue"]]},
        "tooltip": {"trigger": "item", "valueFormatter": "$%,.2f"},
        "grid": {"left": 10, "right": 90, "top": 10, "bottom": 10, "containLabel": True},
        "xAxis": {"type": "value", "axisLabel": {"formatter": "$%,.0f"}},
        "yAxis": {
            "type": "category",
            "inverse": True,
            "data": agg[column].tolist(),
            "axisLabel": {"interval": 0},
        },
        "series": [
            {
                "type": "bar",
                "name": "Revenue",
                "encode": {"x": "revenue", "y": column},
                "itemStyle": {"borderRadius": [0, 4, 4, 0]},
                "label": {
                    "show": True,
                    "position": "right",
                    "formatter": "$%,.0f",
                },
            }
        ],
    }


df = load_data(str(DATA_PATH))

with st.sidebar:
    st.header("Filters")
    min_date = df["date"].min().date()
    max_date = df["date"].max().date()
    date_selection = st.date_input(
        "Date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )
    regions = st.multiselect(
        "Region",
        options=sorted(df["region"].unique()),
        default=sorted(df["region"].unique()),
    )
    categories = st.multiselect(
        "Product category",
        options=sorted(df["category"].unique()),
        default=sorted(df["category"].unique()),
    )

if isinstance(date_selection, (tuple, list)):
    start_date = date_selection[0] if len(date_selection) >= 1 else min_date
    end_date = date_selection[1] if len(date_selection) >= 2 else max_date
else:
    start_date = end_date = date_selection

mask = (
    (df["date"] >= pd.Timestamp(start_date))
    & (df["date"] <= pd.Timestamp(end_date))
    & df["region"].isin(regions)
    & df["category"].isin(categories)
)
filtered = df.loc[mask]

st.title("📈 Sales Explorer")
st.caption(
    f"Showing {start_date:%d %b %Y} – {end_date:%d %b %Y} · "
    f"{len(regions)} region(s) · {len(categories)} category(ies)"
)

if filtered.empty:
    st.warning("No sales match the selected filters. Adjust the filters to see data.")
    st.stop()

# Headline KPIs
total_revenue = filtered["revenue"].sum()
total_units = int(filtered["units"].sum())
transactions = len(filtered)
avg_revenue_per_unit = total_revenue / total_units if total_units else 0.0
avg_revenue_per_transaction = total_revenue / transactions if transactions else 0.0

kpi1, kpi2, kpi3, kpi4 = st.columns(4)
kpi1.metric("Total revenue", f"${total_revenue:,.0f}")
kpi2.metric("Units sold", f"{total_units:,}")
kpi3.metric("Avg revenue per unit", f"${avg_revenue_per_unit:,.2f}")
kpi4.metric("Avg transaction value", f"${avg_revenue_per_transaction:,.2f}")

st.divider()

# Revenue over time
st.subheader("Revenue over time")
control1, control2, _ = st.columns([1, 1, 2])
with control1:
    granularity = st.segmented_control(
        "Granularity",
        options=["Daily", "Weekly", "Monthly"],
        default="Monthly",
        required=True,
        key="granularity",
    )
with control2:
    split = st.segmented_control(
        "Split by",
        options=["None", "Region", "Category"],
        default="None",
        required=True,
        key="split",
    )

split_col = {"None": None, "Region": "region", "Category": "category"}[
    split or "None"
]
time_chart = revenue_over_time(
    filtered,
    granularity or "Monthly",
    split_col,
)
st.echarts_chart(
    time_chart,
    height=360,
    alt=f"Line chart of {granularity or 'monthly'} revenue over time.",
)

st.divider()

# Breakdowns
st.subheader("Breakdown by region and product category")
bar_col1, bar_col2 = st.columns(2)
with bar_col1:
    st.markdown("**Revenue by region**")
    st.echarts_chart(
        breakdown_bar(filtered, "region"),
        height=320,
        alt="Bar chart of revenue by region.",
    )
with bar_col2:
    st.markdown("**Revenue by product category**")
    st.echarts_chart(
        breakdown_bar(filtered, "category"),
        height=320,
        alt="Bar chart of revenue by product category.",
    )

st.markdown("**Revenue by region × product category**")
pivot = filtered.pivot_table(
    index="region",
    columns="category",
    values="revenue",
    aggfunc="sum",
    fill_value=0,
    margins=True,
    margins_name="Total",
)
pivot = pivot.round(0)
st.dataframe(
    pivot,
    width="stretch",
    column_config={
        col: st.column_config.NumberColumn(format="$%,.0f")
        for col in pivot.columns
    },
    alt="Table of revenue by region and product category, including totals.",
)

st.divider()

with st.expander("View filtered sales records"):
    st.dataframe(
        filtered.sort_values("date", ascending=False),
        width="stretch",
        hide_index=True,
        column_config={
            "date": st.column_config.DateColumn("Date", format="YYYY-MM-DD"),
            "revenue": st.column_config.NumberColumn("Revenue", format="$%,.2f"),
        },
        alt="Table of the filtered sales records.",
    )
