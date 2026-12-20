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
st.line_chart(
    daily,
    x="date",
    y="revenue",
    width="stretch",
    alt="Line chart of daily total revenue over time",
)

st.subheader("📦 Monthly Revenue by Category")
all_categories = sorted(df["category"].unique())
selected_categories = st.multiselect(
    "Pick one or more product categories",
    options=all_categories,
    default=all_categories,
)

cat_df = df[df["category"].isin(selected_categories)]
monthly = (
    cat_df.assign(month=cat_df["date"].dt.to_period("M").dt.to_timestamp())
    .groupby(["month", "category"], as_index=False)["revenue"]
    .sum()
    .sort_values("month")
)
monthly_pivot = monthly.pivot(index="month", columns="category", values="revenue")

if monthly_pivot.empty:
    st.info("Select at least one category to see its monthly revenue.")
else:
    st.line_chart(
        monthly_pivot,
        width="stretch",
        alt="Line chart of monthly revenue for each selected category over time",
    )

st.download_button(
    label="⬇️ Download current rows as CSV",
    data=cat_df.to_csv(index=False).encode("utf-8"),
    file_name="sales_filtered.csv",
    mime="text/csv",
)

if st.button("Show raw data", width="stretch"):
    st.dataframe(cat_df, width="stretch", alt="Raw sales rows for the selected region and categories")
