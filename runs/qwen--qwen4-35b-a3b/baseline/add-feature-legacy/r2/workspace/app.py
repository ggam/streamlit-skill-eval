import pandas as pd
import streamlit as st

st.set_page_config(page_title="Sales Overview Dashboard")

st.title("📊 Sales Overview Dashboard")

sales = pd.read_csv("sales.csv", parse_dates=["date"])
df = sales

region = st.segmented_control(
    "Region", ["All", "North", "South", "East", "West"], default="All"
)
if region != "All":
    df = df[df["region"] == region]

col1, col2, col3 = st.columns(3)
col1.metric("Total Revenue", f"${df['revenue'].sum():,.0f}")
col2.metric("Units Sold", f"{df['units'].sum():,}")
col3.metric("Orders", f"{len(df):,}")

st.subheader("📈 Daily Revenue")
daily = df.groupby("date", as_index=False)["revenue"].sum()
st.line_chart(daily, x="date", y="revenue", alt="Daily revenue over time")

st.subheader(":material/category: Monthly revenue by category")
selected_categories = st.pills(
    "Categories", sorted(sales["category"].unique()), selection_mode="multi"
)

if selected_categories:
    cat_df = df[df["category"].isin(selected_categories)].copy()
    cat_df["month"] = cat_df["date"].dt.to_period("M").dt.to_timestamp()
    monthly = (
        cat_df.groupby(["month", "category"], as_index=False)["revenue"]
        .sum()
        .sort_values("month")
    )
    st.line_chart(
        monthly,
        x="month",
        y="revenue",
        color="category",
        alt=f"Monthly revenue for {', '.join(selected_categories)}",
    )
    monthly_table = (
        monthly.pivot(index="month", columns="category", values="revenue")
        .reset_index()
        .rename(columns={"month": "Month"})
    )
    st.dataframe(
        monthly_table, hide_index=True, alt="Monthly revenue per selected category"
    )
    st.download_button(
        "Download CSV",
        monthly_table.to_csv(index=False),
        file_name="monthly_revenue_by_category.csv",
        mime="text/csv",
        icon=":material/download:",
    )
else:
    st.caption("Select one or more categories to see their monthly revenue.")

if st.button("Show Raw Data", width="stretch"):
    st.dataframe(df, alt="Sales records for the current filters")
