import pandas as pd

import streamlit as st
from analytics import forecast, read_orders, segment_customers

st.set_page_config(page_title="Sales report", layout="wide")
st.title("Weekly sales report")


@st.cache_data(ttl="1h")
def load_orders() -> pd.DataFrame:
    """Full order history; cached so we don't hit the lake on every rerun."""
    return read_orders()


def apply_filters(period, regions, category, orders):
    view = orders
    if isinstance(period, tuple) and len(period) == 2:
        view = view[(view["date"].dt.date >= period[0]) & (view["date"].dt.date <= period[1])]
    if regions:
        view = view[view["region"].isin(regions)]
    if category != "All":
        view = view[view["category"] == category]
    return view


@st.cache_data(max_entries=50)
def trend_chart(period, regions, category):
    view = apply_filters(period, regions, category, load_orders())
    daily = view.groupby(view["date"].dt.normalize())["revenue"].sum()
    outlook = forecast(daily)
    chart = pd.concat(
        [
            daily.rename("revenue").to_frame(),
            outlook.set_index("date")[["forecast"]],
        ]
    )
    return chart


@st.cache_data(max_entries=50)
def customer_segments(period, regions, category):
    view = apply_filters(period, regions, category, load_orders())
    return segment_customers(view)


@st.cache_data(max_entries=50)
def product_pivot(period, regions, category):
    view = apply_filters(period, regions, category, load_orders())
    return view.pivot_table(
        index="product", columns=view["date"].dt.strftime("%Y-%m"), values="revenue", aggfunc="sum"
    )


@st.cache_data(max_entries=50)
def orders_csv(period, regions, category):
    view = apply_filters(period, regions, category, load_orders())
    return view.to_csv(index=False)


orders = load_orders()

with st.sidebar:
    st.header("Filters")
    first, last = orders["date"].min().date(), orders["date"].max().date()
    period = st.date_input("Period", (first, last), min_value=first, max_value=last)
    regions = st.multiselect("Regions", sorted(orders["region"].unique()), default=None)
    category = st.selectbox("Category", ["All"] + sorted(orders["category"].unique()))

# Keep cache keys hashable.
regions = tuple(regions) if regions else ()

view = apply_filters(period, regions, category, orders)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Revenue", f"${view['revenue'].sum():,.0f}")
col2.metric("Orders", f"{len(view):,}")
col3.metric("Customers", f"{view['customer'].nunique():,}")
col4.metric("Average order", f"${view['revenue'].mean():,.0f}" if len(view) else "-")

# Dynamic tabs: only the selected tab's content runs on each rerun.
trend_tab, customers_tab, products_tab = st.tabs(
    ["Trend", "Customers", "Products"], on_change="rerun"
)

if trend_tab.open:
    with trend_tab:
        st.subheader("Daily revenue and 30-day forecast")
        st.line_chart(trend_chart(period, regions, category), alt="Daily revenue with 30-day forecast")

if customers_tab.open:
    with customers_tab:
        segments = customer_segments(period, regions, category)
        st.subheader("Customer segments")
        st.bar_chart(segments["segment"].value_counts(), alt="Number of customers per segment")
        st.subheader("Top customers")
        st.dataframe(
            segments.head(25), hide_index=True, alt="Top 25 customers by revenue and segment"
        )

if products_tab.open:
    with products_tab:
        st.subheader("Revenue by product and month")
        st.dataframe(
            product_pivot(period, regions, category), alt="Revenue by product for each month"
        )

# Only render the full order list when the expander is open.
orders_exp = st.expander("All orders", on_change="rerun")
if orders_exp.open:
    st.dataframe(view, hide_index=True, alt="Every filtered order")

st.download_button(
    "Download these orders", orders_csv(period, regions, category), "orders.csv"
)


@st.fragment
def notes_section():
    st.subheader("Notes for the weekly meeting")
    st.text_area("Notes", height=150)


notes_section()