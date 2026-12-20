import pandas as pd

import streamlit as st
from analytics import forecast, read_orders, segment_customers

st.set_page_config(page_title="Sales report", layout="wide")
st.title("Weekly sales report")


# --- Cached wrappers around the (slow, owned-by-data-team) analytics calls ---


@st.cache_data(ttl="1h", show_spinner=False)
def load_orders() -> pd.DataFrame:
    """Full order history from the gateway (~1.5 s). Paid once, not on every rerun."""
    return read_orders()


def apply_filters(
    orders: pd.DataFrame, start, end, regions, category: str
) -> pd.DataFrame:
    """Cheap row filtering. Runs outside the cache on every rerun (milliseconds)."""
    view = orders
    if start is not None:
        view = view[view["date"].dt.date >= start]
    if end is not None:
        view = view[view["date"].dt.date <= end]
    if regions:
        view = view[view["region"].isin(regions)]
    if category != "All":
        view = view[view["category"] == category]
    return view


@st.cache_data(ttl="1h", show_spinner=False)
def get_forecast(daily_revenue: pd.Series) -> pd.DataFrame:
    """Forecast model (~1 s), cached per daily-revenue series. The series is small,
    so hashing the cache key is cheap."""
    return forecast(daily_revenue)


@st.cache_data(ttl="1h", show_spinner=False)
def get_segments(start, end, regions: tuple[str, ...], category: str) -> pd.DataFrame:
    """Segmentation model (~1 s), cached by the filter selection instead of by the
    filtered DataFrame: hashing ~60,000 rows on every rerun would cost as much as
    the win it saves. The filtered view is rebuilt inside the cache from the
    already-cached orders."""
    view = apply_filters(load_orders(), start, end, regions, category)
    return segment_customers(view)


orders = load_orders()

with st.sidebar:
    st.header("Filters")
    first, last = orders["date"].min().date(), orders["date"].max().date()
    period = st.date_input("Period", (first, last), min_value=first, max_value=last)
    regions = st.multiselect("Regions", sorted(orders["region"].unique()), default=None)
    category = st.selectbox("Category", ["All"] + sorted(orders["category"].unique()))

# Reduce the filter state to hashable primitives used as cache keys.
start = end = None
if isinstance(period, (tuple, list)):
    if len(period) > 0 and period[0] is not None:
        start = period[0]
    if len(period) > 1 and period[1] is not None:
        end = period[1]
regions_key = tuple(sorted(regions)) if regions else ()

view = apply_filters(orders, start, end, regions, category)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Revenue", f"${view['revenue'].sum():,.0f}")
col2.metric("Orders", f"{len(view):,}")
col3.metric("Customers", f"{view['customer'].nunique():,}")
col4.metric("Average order", f"${view['revenue'].mean():,.0f}" if len(view) else "-")

# Dynamic tabs: only the selected tab's body runs on a rerun. Switching tabs is a
# full rerun, but every expensive call below is cached, so it costs milliseconds.
trend_tab, customers_tab, products_tab = st.tabs(
    ["Trend", "Customers", "Products"], on_change="rerun"
)

if trend_tab.open:
    with trend_tab:
        st.subheader("Daily revenue and 30-day forecast")
        daily = view.groupby(view["date"].dt.normalize())["revenue"].sum()
        with st.skeleton(height=350):
            outlook = get_forecast(daily)
            chart = pd.concat(
                [
                    daily.rename("revenue").to_frame(),
                    outlook.set_index("date")[["forecast"]],
                ]
            )
            st.line_chart(chart)

if customers_tab.open:
    with customers_tab:
        with st.skeleton(height=550):
            segments = get_segments(start, end, regions_key, category)
            st.subheader("Customer segments")
            st.bar_chart(segments["segment"].value_counts())
            st.subheader("Top customers")
            st.dataframe(segments.head(25), hide_index=True)

if products_tab.open:
    with products_tab:
        st.subheader("Revenue by product and month")
        pivot = view.pivot_table(
            index="product",
            columns=view["date"].dt.strftime("%Y-%m"),
            values="revenue",
            aggfunc="sum",
        )
        st.dataframe(pivot)

# Dynamic expander: the full 60,000-row table is only serialized while it is open.
orders_box = st.expander("All orders", on_change="rerun")
if orders_box.open:
    with orders_box:
        st.dataframe(view, hide_index=True)

st.download_button(
    "Download these orders", view.to_csv(index=False), "orders.csv"
)


@st.fragment
def notes_section():
    st.subheader("Notes for the weekly meeting")
    st.text_area("Notes", height=150)


# Editing notes reruns only this fragment, never the whole report.
notes_section()