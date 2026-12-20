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
st.line_chart(daily, x="date", y="revenue")

st.subheader("Monthly revenue by category")

categories = sorted(df["category"].unique())
selected = st.pills(
    "Category",
    categories,
    selection_mode="multi",
    default=categories,
)

if not selected:
    st.info("Pick at least one category to see its monthly revenue.")
else:
    by_category = df[df["category"].isin(selected)].copy()
    by_category["month"] = by_category["date"].dt.strftime("%Y-%m")
    monthly = (
        by_category.groupby(["month", "category"], as_index=False)["revenue"]
        .sum()
        .pivot(index="month", columns="category", values="revenue")
        .sort_index()
    )

    st.line_chart(monthly, width="stretch")

    csv_bytes = monthly.rename_axis("month").reset_index().to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download monthly revenue (CSV)",
        data=csv_bytes,
        file_name="monthly_revenue_by_category.csv",
        mime="text/csv",
    )

if st.button("Show Raw Data"):
    st.dataframe(df)
