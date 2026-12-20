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

st.subheader("📅 Monthly Revenue by Category")
all_categories = sorted(df["category"].unique())
selected_categories = st.multiselect(
    "Product Categories",
    options=all_categories,
    default=all_categories,
)

if selected_categories:
    monthly_df = df[df["category"].isin(selected_categories)].copy()
    monthly_df["month"] = monthly_df["date"].dt.to_period("M").dt.to_timestamp()
    monthly = (
        monthly_df.groupby(["month", "category"], as_index=False)["revenue"]
        .sum()
        .sort_values(["month", "category"])
    )
    monthly_chart = monthly.pivot(index="month", columns="category", values="revenue")
    st.line_chart(monthly_chart, use_container_width=True)
    st.dataframe(monthly, use_container_width=True)
    st.download_button(
        "Download Monthly Revenue CSV",
        data=monthly.to_csv(index=False),
        file_name="monthly_revenue_by_category.csv",
        mime="text/csv",
        use_container_width=True,
    )
else:
    st.info("Select at least one category to see monthly revenue.")

if st.button("Show Raw Data", use_container_width=True):
    st.dataframe(df, use_container_width=True)
