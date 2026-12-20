import pandas as pd
import streamlit as st

from analytics import forecast, read_orders, segment_customers

st.set_page_config(page_title="Sales report", layout="wide")


@st.cache_data(ttl="15m")
def load_orders() -> pd.DataFrame:
    return read_orders()


@st.cache_data(ttl="15m", show_spinner=False)
def get_forecast(daily_revenue: pd.Series) -> pd.DataFrame:
    return forecast(daily_revenue)


@st.cache_data(ttl="15m", show_spinner=False)
def get_segments(orders: pd.DataFrame) -> pd.DataFrame:
    return segment_customers(orders)


@st.cache_data(ttl="15m", show_spinner=False, max_entries=8)
def orders_to_csv(orders: pd.DataFrame) -> str:
    return orders.to_csv(index=False)


@st.fragment
def meeting_notes() -> None:
    st.subheader("Notes for the weekly meeting")
    st.text_area("Notes", height=150, key="meeting_notes")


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
    view = view[
        (view["date"].dt.date >= period[0]) & (view["date"].dt.date <= period[1])
    ]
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
    ["Trend", "Customers", "Products"], key="report_tabs", on_change="rerun"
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
        st.line_chart(chart, alt="Daily revenue with 30-day forecast")

if customers_tab.open:
    with customers_tab:
        segments = get_segments(view)
        st.subheader("Customer segments")
        st.bar_chart(
            segments["segment"].value_counts(), alt="Customers by customer segment"
        )
        st.subheader("Top customers")
        st.dataframe(
            segments.head(25),
            hide_index=True,
            alt="Top 25 customers by revenue",
        )

if products_tab.open:
    with products_tab:
        st.subheader("Revenue by product and month")
        pivot = view.pivot_table(
            index="product",
            columns=view["date"].dt.strftime("%Y-%m"),
            values="revenue",
            aggfunc="sum",
        )
        st.dataframe(pivot, alt="Monthly revenue by product")

all_orders_expander = st.expander("All orders", key="all_orders", on_change="rerun")
if all_orders_expander.open:
    with all_orders_expander:
        st.dataframe(view, hide_index=True, alt="All filtered orders")

st.download_button(
    "Download these orders",
    data=lambda: orders_to_csv(view),
    file_name="orders.csv",
    on_click="ignore",
    key="download_orders",
)

meeting_notes()
