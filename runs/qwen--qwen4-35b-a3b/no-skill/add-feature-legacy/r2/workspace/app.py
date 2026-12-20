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
categories = st.multiselect(
    "Product categories",
    options=["Hardware", "Services", "Software", "Training"],
    default=None,
)

if categories:
    cat_df = df[df["category"].isin(categories)]

    # Aggregate revenue by month for each selected category
    monthly = (
        cat_df.assign(month=cat_df["date"].dt.to_period("M").dt.to_timestamp("M"))
        .groupby(["month", "category"], as_index=False)["revenue"]
        .sum()
    )
    monthly_pivot = monthly.pivot(index="month", columns="category", values="revenue")

    st.line_chart(monthly_pivot, use_container_width=True)

    # Expose a preview of the exact rows behind the chart
    show_rows = st.checkbox("Show underlying rows")
    if show_rows:
        st.dataframe(cat_df, use_container_width=True)

    dl1, dl2 = st.columns(2)
    summary_csv = monthly_pivot.reset_index().to_csv(index=False).encode("utf-8")
    dl1.download_button(
        "⬇️ Monthly summary as CSV",
        data=summary_csv,
        file_name="monthly_revenue_by_category.csv",
        mime="text/csv",
    )
    detail_csv = cat_df.to_csv(index=False).encode("utf-8")
    dl2.download_button(
        "⬇️ Underlying rows as CSV",
        data=detail_csv,
        file_name=f"sales_{region.lower()}_{'+'.join(sorted(categories))}.csv",
        mime="text/csv",
    )
else:
    st.info("Select one or more categories above to see their monthly revenue.")

if st.button("Show Raw Data", use_container_width=True):
    st.dataframe(df, use_container_width=True)
