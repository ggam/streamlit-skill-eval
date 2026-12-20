import pandas as pd

import streamlit as st
from analytics import forecast, read_orders, segment_customers

st.set_page_config(page_title="Sales report", layout="wide")
st.title("Weekly sales report")


# The analytics functions are slow by design (data-lake reads and model runs),
# so cache their results instead of recomputing on every rerun. The underlying
# module is owned by the data team and stays untouched.
@st.cache_data(ttl="1h", refresh_mode="background")
def load_orders():
    return read_orders()


@st.cache_data(max_entries=64)
def run_forecast(daily_revenue):
    return forecast(daily_revenue)


@st.cache_data(max_entries=64)
def run_segment_customers(orders):
    return segment_customers(orders)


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

# Dynamic tabs: with on_change="rerun", only the selected tab's body runs, so
# the slow segmentation model and the product pivot stay idle while hidden.
trend_tab, customers_tab, products_tab = st.tabs(
    ["Trend", "Customers", "Products"], on_change="rerun"
)

if trend_tab.open:
    with trend_tab:
        daily = view.groupby(view["date"].dt.normalize())["revenue"].sum()
        outlook = run_forecast(daily)
        chart = pd.concat(
            [
                daily.rename("revenue").to_frame(),
                outlook.set_index("date")[["forecast"]],
            ]
        )
        st.subheader("Daily revenue and 30-day forecast")
        st.line_chart(chart, alt="Daily revenue trend with 30-day forecast")

if customers_tab.open:
    with customers_tab:
        segments = run_segment_customers(view)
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
        st.dataframe(pivot, alt="Monthly revenue by product")

# Dynamic expander: the 60k-row order list is only serialized while it's open.
orders_expander = st.expander("All orders", on_change="rerun")
if orders_expander.open:
    with orders_expander:
        st.dataframe(view, hide_index=True, alt="All orders matching the filters")

st.download_button("Download these orders", view.to_csv(index=False), "orders.csv")


# Typing in the notes box only reruns this fragment, not the whole report.
@st.fragment
def notes_section():
    st.subheader("Notes for the weekly meeting")
    st.text_area("Notes", height=150)


notes_section()