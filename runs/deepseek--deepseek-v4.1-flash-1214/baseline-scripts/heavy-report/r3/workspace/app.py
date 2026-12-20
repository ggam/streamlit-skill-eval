import pandas as pd

import streamlit as st
from analytics import forecast, read_orders, segment_customers

st.set_page_config(page_title="Sales report", layout="wide")

# The order history, models, and serialized download are expensive. Cache them so
# widget interactions (including typing in the notes box) don't redo that work.
@st.cache_data(max_entries=1)
def load_orders():
    return read_orders()


@st.cache_data(max_entries=64)
def filtered_orders(start, end, regions, category):
    view = load_orders()
    if start is not None and end is not None:
        view = view[(view["date"].dt.date >= start) & (view["date"].dt.date <= end)]
    if regions:
        view = view[view["region"].isin(regions)]
    if category != "All":
        view = view[view["category"] == category]
    return view


@st.cache_data(max_entries=64)
def get_daily_and_forecast(start, end, regions, category):
    view = filtered_orders(start, end, regions, category)
    daily = view.groupby(view["date"].dt.normalize())["revenue"].sum()
    return daily, forecast(daily)


@st.cache_data(max_entries=64)
def get_segments(start, end, regions, category):
    return segment_customers(filtered_orders(start, end, regions, category))


@st.cache_data(max_entries=64)
def get_orders_csv(start, end, regions, category):
    return filtered_orders(start, end, regions, category).to_csv(index=False)


@st.fragment(parallel=True)
def render_trend(start, end, regions, category):
    daily, outlook = get_daily_and_forecast(start, end, regions, category)
    chart = pd.concat(
        [
            daily.rename("revenue").to_frame(),
            outlook.set_index("date")[["forecast"]],
        ]
    )
    st.subheader("Daily revenue and 30-day forecast")
    st.line_chart(chart, alt="Daily revenue with the 30-day revenue forecast")


@st.fragment(parallel=True)
def render_customers(start, end, regions, category):
    segments = get_segments(start, end, regions, category)
    st.subheader("Customer segments")
    st.bar_chart(
        segments["segment"].value_counts(),
        alt="Number of customers in each customer segment",
    )
    st.subheader("Top customers")
    st.dataframe(
        segments.head(25),
        hide_index=True,
        alt="Top 25 customers ranked by revenue",
    )


@st.fragment
def render_notes():
    st.subheader("Notes for the weekly meeting")
    st.text_area("Notes", height=150, key="weekly_notes")


st.title("Weekly sales report")

orders = load_orders()

with st.sidebar:
    st.header("Filters")
    first, last = orders["date"].min().date(), orders["date"].max().date()
    period = st.date_input("Period", (first, last), min_value=first, max_value=last)
    regions = st.multiselect("Regions", sorted(orders["region"].unique()), default=None)
    category = st.selectbox("Category", ["All"] + sorted(orders["category"].unique()))

if isinstance(period, tuple) and len(period) == 2:
    start, end = period
else:
    start = end = None
regions_key = tuple(regions)
view = filtered_orders(start, end, regions_key, category)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Revenue", f"${view['revenue'].sum():,.0f}")
col2.metric("Orders", f"{len(view):,}")
col3.metric("Customers", f"{view['customer'].nunique():,}")
col4.metric("Average order", f"${view['revenue'].mean():,.0f}" if len(view) else "-")

trend_tab, customers_tab, products_tab = st.tabs(["Trend", "Customers", "Products"])

with trend_tab:
    render_trend(start, end, regions_key, category)

with customers_tab:
    render_customers(start, end, regions_key, category)

with products_tab:
    st.subheader("Revenue by product and month")
    pivot = view.pivot_table(
        index="product", columns=view["date"].dt.strftime("%Y-%m"), values="revenue", aggfunc="sum"
    )
    st.dataframe(pivot)

with st.expander("All orders"):
    st.dataframe(view, hide_index=True)

st.download_button(
    "Download these orders",
    get_orders_csv(start, end, regions_key, category),
    "orders.csv",
)

render_notes()
