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

st.subheader("💳 Monthly Revenue by Category")
selected_categories = st.multiselect(
    "Product categories", options=all_categories, default=all_categories
)
category_df = df[df["category"].isin(selected_categories)].copy()

if category_df.empty:
    st.info("Select at least one product category to see monthly revenue.")
else:
    category_df["month"] = category_df["date"].dt.to_period("M").dt.to_timestamp()
    monthly = category_df.groupby(["month", "category"], as_index=False)[
        "revenue"
    ].sum()
    st.line_chart(
        monthly,
        x="month",
        y="revenue",
        color="category",
        width="stretch",
        alt="Monthly revenue trend for the selected product categories",
    )

st.download_button(
    "⬇️ Download filtered rows (CSV)",
    data=category_df.drop(columns="month", errors="ignore")
    .to_csv(index=False)
    .encode("utf-8"),
    file_name="filtered_sales.csv",
    mime="text/csv",
    disabled=category_df.empty,
    width="stretch",
)

if st.button("Show Raw Data", width="stretch"):
    st.dataframe(
        category_df.drop(columns="month", errors="ignore"),
        width="stretch",
        alt="Sales rows matching the selected region and product categories",
    )
