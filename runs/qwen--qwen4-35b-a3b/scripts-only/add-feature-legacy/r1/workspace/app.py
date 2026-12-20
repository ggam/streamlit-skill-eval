import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")

df = pd.read_csv("sales.csv", parse_dates=["date"])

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

st.subheader("🗂️ Monthly Revenue by Category")
categories = sorted(df["category"].unique())
selected = st.multiselect(
    "Pick one or more categories", categories, default=categories, key="category_filter"
)

if selected:
    cat_df = df[df["category"].isin(selected)].copy()
    cat_df["month"] = cat_df["date"].dt.to_period("M").dt.to_timestamp()
    monthly = (
        cat_df.groupby(["month", "category"], as_index=False)["revenue"]
        .sum()
        .sort_values(["category", "month"])
    )

    st.line_chart(
        monthly,
        x="month",
        y="revenue",
        color="category",
        height=320,
        alt="Monthly revenue over time for the selected categories",
    )
    st.dataframe(
        monthly,
        width="stretch",
        hide_index=True,
        alt="Table of monthly revenue totals per category",
    )

    st.download_button(
        "⬇️ Download CSV",
        monthly.to_csv(index=False).encode("utf-8"),
        file_name="monthly_revenue_by_category.csv",
        mime="text/csv",
    )
else:
    st.info("Select at least one category to see monthly revenue.")

if st.button("Show Raw Data", use_container_width=True):
    st.dataframe(df, use_container_width=True)
