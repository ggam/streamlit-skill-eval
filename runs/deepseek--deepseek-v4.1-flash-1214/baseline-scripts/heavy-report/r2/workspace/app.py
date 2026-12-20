from concurrent.futures import ThreadPoolExecutor

import pandas as pd

import streamlit as st
from analytics import forecast, read_orders, segment_customers

st.set_page_config(page_title="Sales report", layout="wide")
st.title("Weekly sales report")


@st.cache_data(ttl="10m")
def load_orders() -> pd.DataFrame:
    return read_orders()


@st.cache_data(ttl="10m")
def get_models(daily: pd.Series, view: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    # The forecast and segmentation models are independent, so run them together.
    with ThreadPoolExecutor(max_workers=2) as pool:
        outlook_future = pool.submit(forecast, daily)
        segments_future = pool.submit(segment_customers, view)
        return outlook_future.result(), segments_future.result()


@st.cache_data(ttl="10m")
def orders_to_csv(orders: pd.DataFrame) -> str:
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

daily = view.groupby(view["date"].dt.normalize())["revenue"].sum()
outlook, segments = get_models(daily, view)

trend_tab, customers_tab, products_tab = st.tabs(["Trend", "Customers", "Products"])

with trend_tab:
    chart = pd.concat(
        [
            daily.rename("revenue").to_frame(),
            outlook.set_index("date")[["forecast"]],
        ]
    )
    st.subheader("Daily revenue and 30-day forecast")
    st.line_chart(chart)

with customers_tab:
    st.subheader("Customer segments")
    st.bar_chart(segments["segment"].value_counts())
    st.subheader("Top customers")
    st.dataframe(segments.head(25), hide_index=True)

with products_tab:
    st.subheader("Revenue by product and month")
    pivot = view.pivot_table(
        index="product", columns=view["date"].dt.strftime("%Y-%m"), values="revenue", aggfunc="sum"
    )
    st.dataframe(pivot)

with st.expander("All orders"):
    st.dataframe(view, hide_index=True)

st.download_button("Download these orders", orders_to_csv(view), "orders.csv")

st.subheader("Notes for the weekly meeting")
st.text_area("Notes", height=150, key="meeting_notes", on_change="ignore")
