import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")


@st.cache_data(ttl=3600)
def load_data():
    return pd.read_csv("sales.csv", parse_dates=["date"])


df = load_data()

region = st.segmented_control("Region", ["All", "North", "South", "East", "West"])
if region is not None and region != "All":
    df = df[df["region"] == region]

col1, col2, col3 = st.columns(3)
col1.metric("Total Revenue", f"${df['revenue'].sum():,.0f}")
col2.metric("Units Sold", f"{df['units'].sum():,}")
col3.metric("Orders", f"{len(df):,}")

st.subheader("📈 Daily Revenue")
daily = df.groupby("date", as_index=False)["revenue"].sum()
st.line_chart(daily, x="date", y="revenue")

st.subheader("Monthly revenue by category")

categories = sorted(df["category"].unique())
selected = st.pills(
    "Product categories",
    categories,
    selection_mode="multi",
    default=categories,
    key="categories",
)

if not selected:
    st.info("Select one or more categories to see monthly revenue.", icon=":material/info:")
else:
    monthly = (
        df.assign(month=df["date"].dt.to_period("M").dt.to_timestamp())
        .groupby(["month", "category"], as_index=False)["revenue"]
        .sum()
        .pivot(index="month", columns="category", values="revenue")
    )
    st.line_chart(monthly, y=selected)

    csv_bytes = monthly.to_csv(index=True).encode("utf-8")
    st.download_button(
        "Download CSV",
        csv_bytes,
        file_name="monthly_revenue_by_category.csv",
        mime="text/csv",
        icon=":material/download:",
    )

if st.button("Show Raw Data"):
    st.dataframe(df)
    st.download_button(
        "Download filtered data as CSV",
        df.to_csv(index=False).encode("utf-8"),
        file_name="sales_filtered.csv",
        mime="text/csv",
        icon=":material/download:",
    )