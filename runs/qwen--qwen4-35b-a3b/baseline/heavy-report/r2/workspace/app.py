"""Weekly sales report.

Streamlit reruns this whole script on every interaction, and three calls in
analytics.py are each about a second of wall time (read_orders ~1.5 s,
forecast ~1 s, segment_customers ~1 s). analytics.py is owned by the data
team and stays untouched, so the speed comes from calling it less:

- Each expensive call is wrapped in st.cache_data, so it runs at most once
  per distinct input: the order history once per server lifetime, forecasts
  and segments once per set of filters.
- Tabs and the orders expander use on_change="rerun" + .open guards, so
  hidden sections are never computed or sent to the browser.
- Interactions that don't affect the report -- downloading the CSV, typing
  in the notes box -- live in @st.fragment functions so they don't rebuild
  the rest of the page.

Everything the report showed before is still here; it just stops redoing
expensive work on every click.
"""

import pandas as pd
import streamlit as st

from analytics import forecast, read_orders, segment_customers

st.set_page_config(page_title="Sales report", layout="wide")
st.title("Weekly sales report")


# --- Cached wrappers around the slow analytics.py calls --------------------
# The functions themselves are unchanged; caching keeps them from running
# again for inputs we've already seen. The order history is a static file,
# so no TTL: it reloads when the server restarts.

@st.cache_data(show_spinner="Loading order history…")
def load_orders() -> pd.DataFrame:
    return read_orders()


@st.cache_data(show_spinner="Forecasting next 30 days…")
def get_forecast(daily_revenue: pd.Series) -> pd.DataFrame:
    return forecast(daily_revenue)


@st.cache_data(show_spinner="Segmenting customers…")
def get_segments(orders_view: pd.DataFrame) -> pd.DataFrame:
    return segment_customers(orders_view)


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

# Dynamic tabs: on_change="rerun" makes each tab's .open True only while it
# is selected, so inactive tabs skip their work entirely.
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
        st.line_chart(chart, alt="Daily revenue history and 30-day forecast")

if customers_tab.open:
    with customers_tab:
        segments = get_segments(view)
        st.subheader("Customer segments")
        st.bar_chart(segments["segment"].value_counts(), alt="Number of customers per segment")
        st.subheader("Top customers")
        st.dataframe(segments.head(25), hide_index=True, alt="Top 25 customers by revenue")

if products_tab.open:
    with products_tab:
        st.subheader("Revenue by product and month")
        pivot = view.pivot_table(
            index="product", columns=view["date"].dt.strftime("%Y-%m"), values="revenue", aggfunc="sum"
        )
        st.dataframe(pivot, alt="Monthly revenue by product")

# Same guard for the expander: the full order list only goes to the browser
# while it's actually expanded.
all_orders = st.expander("All orders", on_change="rerun")
if all_orders.open:
    with all_orders:
        st.dataframe(view, hide_index=True, alt="Every order in the filtered selection")


@st.fragment
def download_orders():
    # Isolated fragment: clicking doesn't rerun the page, and the callable
    # builds the CSV only when the button is clicked -- not on every rerun.
    st.download_button(
        "Download these orders", lambda: view.to_csv(index=False), "orders.csv"
    )


@st.fragment
def meeting_notes():
    # Isolated fragment: editing notes never reruns the report itself.
    st.subheader("Notes for the weekly meeting")
    st.text_area("Notes", height=150)


download_orders()
meeting_notes()