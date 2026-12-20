"""A solution that follows the skill's dashboard guidance and passes every check.

Not part of the fixture: the agent never sees it. It shows the checks can all
pass; run the checks on it with harness/checks.py (21/21).
"""

from datetime import date

import pandas as pd
import streamlit as st

from warehouse import CATEGORIES, REGIONS, daily_sales, monthly_targets

st.set_page_config(page_title="Sales dashboard", page_icon=":material/insights:", layout="wide")

LAST_DAY = date(2026, 11, 30)
PERIODS = {"3M": date(2026, 9, 1), "6M": date(2026, 6, 1), "12M": date(2025, 12, 1), "All": date(2025, 1, 1)}


@st.cache_data(ttl="1h", show_spinner="Querying the warehouse...")
def load_sales(start: date, end: date) -> pd.DataFrame:
    return daily_sales(start, end)


@st.cache_data(ttl="1h")
def load_targets() -> pd.DataFrame:
    return monthly_targets()


def reset_filters() -> None:
    st.session_state.period = "12M"
    st.session_state.regions = []


with st.container(horizontal=True, vertical_alignment="center"):
    st.title("Sales", icon=":material/insights:", anchor=False)
    st.button("Reset", icon=":material/restart_alt:", type="tertiary", on_click=reset_filters)

with st.container(horizontal=True, vertical_alignment="center"):
    period = st.segmented_control(
        "Period", list(PERIODS), default="12M", required=True, key="period", bind="query-params"
    )
    regions = st.pills(
        "Regions", REGIONS, selection_mode="multi", key="regions", bind="query-params"
    )

start = PERIODS[period or "12M"]
selected = regions or REGIONS
st.caption(f"{start:%b %Y} to {LAST_DAY:%b %Y} · {', '.join(selected)}")


def filtered() -> pd.DataFrame:
    sales = load_sales(start, LAST_DAY)
    return sales[sales["region"].isin(selected)]


def csv_of(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False).encode()


@st.fragment(parallel=True)
def kpis() -> None:
    sales = filtered()
    targets = load_targets()
    in_scope = targets[(targets["month"] >= pd.Timestamp(start)) & targets["region"].isin(selected)]
    revenue = float(sales["revenue"].sum())
    target = float(in_scope["revenue_target"].sum())
    with st.container(horizontal=True):
        st.metric("Revenue", f"${revenue / 1e6:,.2f}M", delta=f"{(revenue / target - 1):+.1%} vs target", border=True)
        st.metric("Target", f"${target / 1e6:,.2f}M", border=True)
        st.metric("Orders", f"{int(sales['orders'].sum()):,}", border=True)
        st.metric("Units", f"{int(sales['units'].sum()):,}", border=True)


def chart_card(title: str, icon: str, file_name: str, data, option_of, alt: str) -> None:
    """A card whose header has a download button; drawn inside its fragment."""
    with st.card(title, icon=icon) as card:
        card.header_extras.download_button(
            "", lambda: csv_of(data()), file_name=file_name, icon=":material/download:",
            help="Download data", on_click="ignore",
        )
        with st.skeleton(height=300):
            st.echarts_chart(option_of(data()), height=300, alt=alt)


def monthly() -> pd.DataFrame:
    return filtered().resample("MS", on="date")["revenue"].sum().reset_index()


def line_option(frame: pd.DataFrame) -> dict:
    return {
        "xAxis": {"type": "category", "data": frame["date"].dt.strftime("%b %Y").tolist()},
        "yAxis": {"type": "value"},
        "series": [{"type": "line", "data": frame["revenue"].round(0).tolist()}],
    }


def bar_option(column: str):
    def build(frame: pd.DataFrame) -> dict:
        return {
            "xAxis": {"type": "category", "data": frame[column].tolist()},
            "yAxis": {"type": "value"},
            "series": [{"type": "bar", "data": frame["revenue"].round(0).tolist()}],
        }
    return build


def by(column: str):
    return lambda: filtered().groupby(column, as_index=False)["revenue"].sum()


@st.fragment(parallel=True)
def trend() -> None:
    chart_card("Revenue trend", ":material/trending_up:", "revenue_trend.csv", monthly, line_option,
               "Monthly revenue for the selected period and regions")


@st.fragment(parallel=True)
def by_region() -> None:
    chart_card("By region", ":material/public:", "revenue_by_region.csv", by("region"),
               bar_option("region"), "Revenue by region")


@st.fragment(parallel=True)
def by_category() -> None:
    chart_card("By product category", ":material/category:", "revenue_by_category.csv",
               by("category"), bar_option("category"), "Revenue by product category")


with st.skeleton(height=110):
    kpis()
trend()
left, right = st.columns(2)
with left:
    by_region()
with right:
    by_category()
