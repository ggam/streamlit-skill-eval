import pandas as pd
import streamlit as st

st.set_page_config(page_title="Sales Explorer", page_icon="📈", layout="wide")


@st.cache_data
def load_data() -> pd.DataFrame:
    df = pd.read_csv("sales.csv", parse_dates=["date"])
    return df.sort_values("date")


df = load_data()

# ---------------- Sidebar filters ----------------
st.sidebar.header("Filters")

date_min, date_max = df["date"].min().date(), df["date"].max().date()
date_range = st.sidebar.date_input(
    "Date range",
    value=(date_min, date_max),
    min_value=date_min,
    max_value=date_max,
)

regions = st.sidebar.multiselect("Regions", options=sorted(df["region"].unique()), default=sorted(df["region"].unique()))
categories = st.sidebar.multiselect("Categories", options=sorted(df["category"].unique()), default=sorted(df["category"].unique()))

if isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
else:  # only one date picked
    start = end = pd.Timestamp(date_range[0])

mask = df["date"].between(start, end) & df["region"].isin(regions) & df["category"].isin(categories)
view = df.loc[mask]

st.title("📈 Sales Explorer")
st.caption(f"{start.date()} → {end.date()} · {len(view):,} transactions")

if view.empty:
    st.warning("No data for the selected filters.")
    st.stop()

# ---------------- Headline KPIs ----------------
total_revenue = view["revenue"].sum()
total_units = view["units"].sum()
n_orders = len(view)
avg_order = total_revenue / n_orders
active_days = view["date"].nunique()

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Total revenue", f"${total_revenue:,.0f}")
c2.metric("Units sold", f"{total_units:,}")
c3.metric("Transactions", f"{n_orders:,}")
c4.metric("Avg revenue / txn", f"${avg_order:,.0f}")
c5.metric("Active days", f"{active_days:,}")

st.divider()

# ---------------- Revenue over time ----------------
st.subheader("Revenue over time")

granularity = st.radio("Group by", ["Daily", "Weekly", "Monthly"], horizontal=True, index=2)
freq = {"Daily": "D", "Weekly": "W", "Monthly": "MS"}[granularity]

timeline = view.groupby("date")["revenue"].sum().resample(freq).sum()

cumulative = st.toggle("Show cumulative revenue")
if cumulative:
    timeline = timeline.cumsum()

st.line_chart(timeline, height=320)

with st.expander("Preview the data series"):
    st.dataframe(
        timeline.rename("revenue").reset_index().rename(columns={"date": "period"}),
        use_container_width=True,
        hide_index=True,
    )

st.divider()

# ---------------- Breakdowns ----------------
st.subheader("Breakdown by region and category")

left, right = st.columns(2)

with left:
    st.markdown("**Revenue by region**")
    region_rev = view.groupby("region")["revenue"].sum().sort_values(ascending=False)
    st.bar_chart(region_rev, horizontal=True, height=280)

    region_detail = (
        view.groupby("region")
        .agg(revenue=("revenue", "sum"), units=("units", "sum"), transactions=("revenue", "size"))
        .sort_values("revenue", ascending=False)
    )
    region_detail["share_%"] = (region_detail["revenue"] / total_revenue * 100).round(1)
    st.dataframe(
        region_detail.style.format({"revenue": "${:,.0f}"}),
        use_container_width=True,
    )

with right:
    st.markdown("**Revenue by category**")
    cat_rev = view.groupby("category")["revenue"].sum().sort_values(ascending=False)
    st.bar_chart(cat_rev, horizontal=True, height=280)

    cat_detail = (
        view.groupby("category")
        .agg(revenue=("revenue", "sum"), units=("units", "sum"), transactions=("revenue", "size"))
        .sort_values("revenue", ascending=False)
    )
    cat_detail["share_%"] = (cat_detail["revenue"] / total_revenue * 100).round(1)
    st.dataframe(
        cat_detail.style.format({"revenue": "${:,.0f}"}),
        use_container_width=True,
    )

# Region x category cross-tab
st.markdown("**Revenue: region × category**")
pivot = view.pivot_table(values="revenue", index="region", columns="category", aggfunc="sum", fill_value=0)
st.dataframe(pivot.style.format("${:,.0f}"), use_container_width=True)

st.caption("Data source: sales.csv")