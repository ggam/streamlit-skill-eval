import pandas as pd

import streamlit as st
from analytics import forecast, read_orders, segment_customers


@st.cache_data(ttl="1h", refresh_mode="background")
def load_orders() -> pd.DataFrame:
    return read_orders()


@st.cache_data(ttl="1h")
def get_forecast(daily_revenue: pd.Series) -> pd.DataFrame:
    return forecast(daily_revenue)


@st.cache_data(ttl="1h")
def get_segments(filtered_orders: pd.DataFrame) -> pd.DataFrame:
    return segment_customers(filtered_orders)


st.set_page_config(page_title="Sales report", layout="wide")
st.title("Weekly sales report")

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

trend_tab, customers_tab, products_tab = st.tabs(
    ["Trend", "Customers", "Products"], on_change="rerun"
)

if trend_tab.open:
    with trend_tab:
        daily = view.groupby(view["date"].dt.normalize())["revenue"].sum()
        outlook = get_forecast(daily)
        chart = pd.concat(
            [
                daily.rename("revenue").to_frame(),
                outlook.set_index("date")[["forecast"]],
            ]
        )
        st.subheader("Daily revenue and 30-day forecast")
        st.line_chart(chart, alt="Daily revenue and the next 30 days of forecast revenue")

if customers_tab.open:
    with customers_tab:
        segments = get_segments(view)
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

if products_tab.open:
    with products_tab:
        st.subheader("Revenue by product and month")
        pivot = view.pivot_table(
            index="product", columns=view["date"].dt.strftime("%Y-%m"), values="revenue", aggfunc="sum"
        )
        st.dataframe(pivot, alt="Monthly revenue broken down by product")

orders_expander = st.expander("All orders", on_change="rerun")
if orders_expander.open:
    with orders_expander:
        st.dataframe(view, hide_index=True, alt="All orders matching the selected filters")

st.download_button(
    "Download these orders",
    lambda: view.to_csv(index=False),
    "orders.csv",
    on_click="ignore",
)

st.subheader("Notes for the weekly meeting")
st.text_area("Notes", height=150, on_change="ignore", key="notes")
