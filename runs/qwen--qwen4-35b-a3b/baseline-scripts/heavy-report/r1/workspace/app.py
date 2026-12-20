import pandas as pd

import streamlit as st
from analytics import forecast, read_orders, segment_customers

st.set_page_config(page_title="Sales report", layout="wide")
st.title("Weekly sales report")


@st.cache_data(ttl="1h")
def load_orders() -> pd.DataFrame:
    """Read the order history once per hour; reruns reuse the cached frame."""
    return read_orders()


@st.cache_data(max_entries=50)
def run_forecast(daily_revenue: pd.Series) -> pd.DataFrame:
    """Cached wrapper around the slow forecast model."""
    return forecast(daily_revenue)


@st.cache_data(max_entries=50)
def run_segments(orders: pd.DataFrame) -> pd.DataFrame:
    """Cached wrapper around the slow segmentation model."""
    return segment_customers(orders)


@st.cache_data(max_entries=50)
def orders_csv(orders: pd.DataFrame) -> str:
    """Cache the download CSV so it isn't rebuilt on every rerun."""
    return orders.to_csv(index=False)


orders = load_orders()

with st.sidebar:
    st.header("Filters")
    first, last = orders["date"].min().date(), orders["date"].max().date()
    period = st.date_input("Period", (first, last), min_value=first, max_value=last)
    regions = st.multiselect("Regions", sorted(orders["region"].unique()), default=None)
    category = st.selectbox("Category", ["All"] + sorted(orders["category"].unique()))

view = orders
if isinstance(period, tuple) and len(period) == 2:
    view = view[(view["date"].dt.date >= period[0]) & (view["date"].dt.date <= period[1])]
if regions:
    view = view[view["region"].isin(regions)]
if category != "All":
    view = view[view["category"] == category]

col1, col2, col3, col4 = st.columns(4)
col1.metric("Revenue", f"${view['revenue'].sum():,.0f}")
col2.metric("Orders", f"{len(view):,}")
col3.metric("Customers", f"{view['customer'].nunique():,}")
col4.metric("Average order", f"${view['revenue'].mean():,.0f}" if len(view) else "-")

# Dynamic tabs: on_change="rerun" makes .open report the selected tab, so
# the slow forecast/segmentation only run for the tab the user is looking at.
trend_tab, customers_tab, products_tab = st.tabs(
    ["Trend", "Customers", "Products"], on_change="rerun"
)

if trend_tab.open:
    with trend_tab:
        st.subheader("Daily revenue and 30-day forecast")
        daily = view.groupby(view["date"].dt.normalize())["revenue"].sum()
        outlook = run_forecast(daily)
        chart = pd.concat(
            [
                daily.rename("revenue").to_frame(),
                outlook.set_index("date")[["forecast"]],
            ]
        )
        st.line_chart(chart, alt="Daily revenue and 30-day forecast")

if customers_tab.open:
    with customers_tab:
        segments = run_segments(view)
        st.subheader("Customer segments")
        st.bar_chart(segments["segment"].value_counts(), alt="Customer counts by segment")
        st.subheader("Top customers")
        st.dataframe(segments.head(25), hide_index=True, alt="Top 25 customers by revenue")

if products_tab.open:
    with products_tab:
        st.subheader("Revenue by product and month")
        pivot = view.pivot_table(
            index="product", columns=view["date"].dt.strftime("%Y-%m"), values="revenue", aggfunc="sum"
        )
        st.dataframe(pivot, alt="Revenue by product and month")

# Only build the full 60k-row table while the expander is actually open.
all_orders = st.expander("All orders", on_change="rerun")
if all_orders.open:
    with all_orders:
        st.dataframe(view, hide_index=True, alt="Every order in the current filter")

st.download_button("Download these orders", orders_csv(view), "orders.csv")


@st.fragment
def notes_section():
    # A fragment rerun keeps typing in the notes from rerunning the whole app.
    st.subheader("Notes for the weekly meeting")
    st.text_area("Notes", height=150)


notes_section()
