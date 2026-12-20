from __future__ import annotations

import pandas as pd
import streamlit as st

from analytics import forecast, read_orders, segment_customers

st.set_page_config(page_title="Sales report", layout="wide")
st.title("Weekly sales report")


@st.cache_resource(show_spinner="Fetching order history…")
def get_orders() -> pd.DataFrame:
    """The full order history from the gateway. Fetched once per server,
    shared by every session and every rerun."""
    return read_orders()


def _build_view(period: tuple, regions: tuple, category: str) -> pd.DataFrame:
    """Apply the sidebar filters. Cheap enough to run on every rerun."""
    view = get_orders()
    if len(period) == 2:
        view = view[(view["date"].dt.date >= period[0]) & (view["date"].dt.date <= period[1])]
    if regions:
        view = view[view["region"].isin(regions)]
    if category != "All":
        view = view[view["category"] == category]
    return view


# The slow analytics calls are memoized on the *filter selection*, not on the
# 60,000-row dataframe, so warm reruns are pure cache lookups. One entry per
# distinct filter combination; older combinations are evicted.
@st.cache_data(max_entries=50, show_spinner="Building trend and forecast…")
def get_trend_chart(period: tuple, regions: tuple, category: str) -> pd.DataFrame:
    view = _build_view(period, regions, category)
    daily = view.groupby(view["date"].dt.normalize())["revenue"].sum()
    outlook = forecast(daily)
    return pd.concat(
        [
            daily.rename("revenue").to_frame(),
            outlook.set_index("date")[["forecast"]],
        ]
    )


@st.cache_data(max_entries=50, show_spinner="Scoring customers…")
def get_segments(period: tuple, regions: tuple, category: str) -> pd.DataFrame:
    return segment_customers(_build_view(period, regions, category))


@st.cache_data(max_entries=50, show_spinner="Aggregating products…")
def get_product_pivot(period: tuple, regions: tuple, category: str) -> pd.DataFrame:
    view = _build_view(period, regions, category)
    return view.pivot_table(
        index="product", columns=view["date"].dt.strftime("%Y-%m"), values="revenue", aggfunc="sum"
    )


@st.cache_data(max_entries=10, show_spinner=False)
def get_download_csv(period: tuple, regions: tuple, category: str) -> str:
    return _build_view(period, regions, category).to_csv(index=False)


orders = get_orders()

with st.sidebar:
    st.header("Filters")
    first, last = orders["date"].min().date(), orders["date"].max().date()
    period = st.date_input("Period", (first, last), min_value=first, max_value=last, key="period")
    regions = st.multiselect("Regions", sorted(orders["region"].unique()), default=None, key="regions")
    category = st.selectbox("Category", ["All"] + sorted(orders["category"].unique()), key="category")

# Hashable snapshot of the current filter selection, used as cache keys.
if isinstance(period, (tuple, list)):
    period_key = tuple(period)
else:
    period_key = (period,) if period is not None else ()
regions_key = tuple(sorted(regions)) if regions else ()
filter_keys = (period_key, regions_key, category)

view = _build_view(*filter_keys)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Revenue", f"${view['revenue'].sum():,.0f}")
col2.metric("Orders", f"{len(view):,}")
col3.metric("Customers", f"{view['customer'].nunique():,}")
col4.metric("Average order", f"${view['revenue'].mean():,.0f}" if len(view) else "-")

# Dynamic tabs: only the selected tab's body runs on a rerun, so the forecast,
# segmentation and pivot are computed when their tab is shown, never while it
# is hidden.
trend_tab, customers_tab, products_tab = st.tabs(
    ["Trend", "Customers", "Products"], on_change="rerun"
)
if trend_tab.open:
    with trend_tab:
        st.subheader("Daily revenue and 30-day forecast")
        st.line_chart(get_trend_chart(*filter_keys))

if customers_tab.open:
    with customers_tab:
        segments = get_segments(*filter_keys)
        st.subheader("Customer segments")
        st.bar_chart(segments["segment"].value_counts())
        st.subheader("Top customers")
        st.dataframe(segments.head(25), hide_index=True)

if products_tab.open:
    with products_tab:
        st.subheader("Revenue by product and month")
        st.dataframe(get_product_pivot(*filter_keys))

# The full order table is only rendered while the expander is open.
all_orders = st.expander("All orders", on_change="rerun")
if all_orders.open:
    with all_orders:
        st.dataframe(view, hide_index=True)

st.download_button("Download these orders", get_download_csv(*filter_keys), "orders.csv")

st.subheader("Notes for the weekly meeting")
# Notes drive nothing else on the page, so typing never triggers a rerun at
# all; the value is kept in the widget state and sent along on the next rerun.
st.text_area("Notes", height=150, key="notes", on_change="ignore")