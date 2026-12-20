import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")

df = pd.read_csv("sales.csv", parse_dates=["date"])
all_categories = sorted(df["category"].unique())

region = st.radio("Region", ["All", "North", "South", "East", "West"], horizontal=True)
if region != "All":
    df = df[df["region"] == region]

col1, col2, col3 = st.columns(3)
col1.metric("Total Revenue", f"${df['revenue'].sum():,.0f}")
col2.metric("Units Sold", f"{df['units'].sum():,}")
col3.metric("Orders", f"{len(df):,}")

st.subheader("📈 Daily Revenue")
daily = df.groupby("date", as_index=False)["revenue"].sum()
st.line_chart(daily, x="date", y="revenue", use_container_width=True)

st.subheader("📈 Monthly Revenue by Category")
selected_categories = st.multiselect(
    "Product Categories",
    all_categories,
    default=all_categories,
)

category_df = df[df["category"].isin(selected_categories)]
if category_df.empty:
    st.info("Select at least one category to see monthly revenue.")
else:
    monthly = (
        category_df.assign(
            month=category_df["date"].dt.to_period("M").dt.to_timestamp()
        )
        .groupby(["month", "category"], as_index=False)["revenue"]
        .sum()
        .pivot(index="month", columns="category", values="revenue")
        .fillna(0)
    )
    st.line_chart(
        monthly,
        width="stretch",
        alt="Monthly revenue trend for each selected product category",
    )
    st.download_button(
        "Download CSV",
        data=category_df.to_csv(index=False).encode("utf-8"),
        file_name="filtered_sales.csv",
        mime="text/csv",
        width="stretch",
    )

if st.button("Show Raw Data", use_container_width=True):
    st.dataframe(df, use_container_width=True)
