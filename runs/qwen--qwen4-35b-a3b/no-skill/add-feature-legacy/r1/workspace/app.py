import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")

df = pd.read_csv("sales.csv", parse_dates=["date"])

region = st.radio("Region", ["All", "North", "South", "East", "West"], horizontal=True)
if region != "All":
    df = df[df["region"] == region]

categories = st.multiselect(
    "Product Categories",
    options=sorted(df["category"].unique()),
    default=sorted(df["category"].unique()),
)
if categories:
    df = df[df["category"].isin(categories)]
else:
    st.info("Select at least one category to see results.")

col1, col2, col3 = st.columns(3)
col1.metric("Total Revenue", f"${df['revenue'].sum():,.0f}")
col2.metric("Units Sold", f"{df['units'].sum():,}")
col3.metric("Orders", f"{len(df):,}")

st.subheader("📈 Daily Revenue")
daily = df.groupby("date", as_index=False)["revenue"].sum()
st.line_chart(daily, x="date", y="revenue", use_container_width=True)

st.subheader("🗂️ Monthly Revenue by Category")
monthly_df = df.assign(month=df["date"].dt.to_period("M").dt.to_timestamp())
monthly = monthly_df.groupby(["month", "category"], as_index=False)["revenue"].sum()
pivot = monthly.pivot(index="month", columns="category", values="revenue")
st.line_chart(pivot, use_container_width=True)

st.download_button(
    label="⬇️ Download Current Rows as CSV",
    data=df.to_csv(index=False).encode("utf-8"),
    file_name="sales_filtered.csv",
    mime="text/csv",
    use_container_width=True,
)

if st.button("Show Raw Data", use_container_width=True):
    st.dataframe(df, use_container_width=True)
