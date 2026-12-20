from datetime import date

import pandas as pd

import streamlit as st
from analytics import forecast, read_orders, segment_customers

st.set_page_config(page_title="Sales report", page_icon=":material/monitoring:", layout="wide")


@st.cache_data(ttl="1h")
def load_orders() -> pd.DataFrame:
    return read_orders()


def filtered(period: tuple[date, date], regions: tuple[str, ...], category: str) -> pd.DataFrame:
    view = load_orders()
    view = view[(view["date"].dt.date >= period[0]) & (view["date"].dt.date <= period[1])]
    if regions:
        view = view[view["region"].isin(regions)]
    if category != "All":
        view = view[view["category"] == category]
    return view


@st.cache_data(ttl="1h", max_entries=50)
def outlook(period: tuple[date, date], regions: tuple[str, ...], category: str) -> pd.DataFrame:
    view = filtered(period, regions, category)
    daily = view.groupby(view["date"].dt.normalize())["revenue"].sum()
    return pd.concat(
        [daily.rename("revenue").to_frame(), forecast(daily).set_index("date")[["forecast"]]]
    ).reset_index(names="date")


@st.cache_data(ttl="1h", max_entries=50)
def segments(period: tuple[date, date], regions: tuple[str, ...], category: str) -> pd.DataFrame:
    return segment_customers(filtered(period, regions, category))


@st.cache_data(ttl="1h", max_entries=50)
def as_csv(period: tuple[date, date], regions: tuple[str, ...], category: str) -> str:
    return filtered(period, regions, category).to_csv(index=False)


st.title("Weekly sales report")

orders = load_orders()
first, last = orders["date"].min().date(), orders["date"].max().date()
with st.sidebar:
    with st.form("filters", border=False):
        period = st.date_input("Period", (first, last), min_value=first, max_value=last)
        regions = st.pills("Regions", sorted(orders["region"].unique()), selection_mode="multi")
        category = st.selectbox("Category", ["All", *sorted(orders["category"].unique())])
        st.form_submit_button("Apply filters", width="stretch")

if not (isinstance(period, tuple) and len(period) == 2):
    period = (first, last)
args = (period, tuple(regions), category)
view = filtered(*args)

with st.container(horizontal=True):
    st.metric("Revenue", f"${view['revenue'].sum():,.0f}", border=True)
    st.metric("Orders", f"{len(view):,}", border=True)
    st.metric("Customers", f"{view['customer'].nunique():,}", border=True)
    st.metric("Average order", f"${view['revenue'].mean():,.0f}" if len(view) else "-", border=True)

trend_tab, customers_tab, products_tab = st.tabs(
    ["Trend", "Customers", "Products"], on_change="rerun", key="section"
)

if trend_tab.open:
    with trend_tab:
        st.subheader("Daily revenue and 30-day forecast")
        with st.skeleton(height=320):
            data = outlook(*args)
            st.line_chart(
                data, x="date", y=["revenue", "forecast"], height=320,
                alt="Daily revenue for the selected filters, followed by a 30-day forecast.",
            )

if customers_tab.open:
    with customers_tab:
        with st.skeleton(height=520):
            seg = segments(*args)
            st.subheader("Customer segments")
            st.bar_chart(
                seg["segment"].value_counts(), height=200,
                alt="Number of customers in each segment.",
            )
            st.subheader("Top customers")
            st.dataframe(
                seg.head(25), hide_index=True,
                column_config={"revenue": st.column_config.NumberColumn(format="dollar")},
            )

if products_tab.open:
    with products_tab:
        st.subheader("Revenue by product and month")
        pivot = view.pivot_table(
            index="product", columns=view["date"].dt.strftime("%Y-%m"), values="revenue",
            aggfunc="sum",
        )
        st.dataframe(pivot)

all_orders = st.expander("All orders", on_change="rerun", key="all_orders")
if all_orders.open:
    with all_orders:
        st.dataframe(view, hide_index=True)

st.download_button(
    "Download these orders", as_csv(*args), "orders.csv", icon=":material/download:"
)


@st.fragment
def notes() -> None:
    st.subheader("Notes for the weekly meeting")
    st.text_area("Notes", height=150, key="notes")


notes()
