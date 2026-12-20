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

if st.button("Show Raw Data", use_container_width=True):
    st.dataframe(df, use_container_width=True)

st.subheader("📅 Monthly Revenue by Category")
categories = sorted(df["category"].unique())
selected_categories = st.pills(
    "Product categories",
    options=categories,
    selection_mode="multi",
    default=categories,
    key="selected_categories",
)
if not selected_categories:
    st.info("Select at least one product category to see its monthly revenue.")
else:
    selected_df = df[df["category"].isin(selected_categories)]
    monthly = (
        selected_df.assign(month=selected_df["date"].dt.to_period("M").dt.to_timestamp())
        .groupby(["month", "category"])["revenue"]
        .sum()
        .unstack(fill_value=0)
        .reindex(columns=selected_categories, fill_value=0)
        .reset_index()
        .rename(columns={"month": "Month"})
    )
    st.line_chart(
        monthly,
        x="Month",
        y=selected_categories,
        x_label="Month",
        y_label="Revenue ($)",
        alt="Monthly revenue trend for the selected product categories.",
    )
    st.dataframe(
        monthly,
        hide_index=True,
        width="stretch",
        alt="Monthly revenue totals for the selected product categories.",
    )
    st.download_button(
        "Download monthly revenue CSV",
        data=monthly.to_csv(index=False),
        file_name="monthly_revenue_by_category.csv",
        mime="text/csv",
        width="stretch",
    )
