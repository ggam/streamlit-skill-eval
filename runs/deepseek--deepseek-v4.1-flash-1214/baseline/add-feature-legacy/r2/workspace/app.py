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
st.line_chart(daily, x="date", y="revenue", alt="Daily revenue over time")

st.subheader("📅 Monthly Revenue by Category")
selected_categories = st.pills(
    "Product categories",
    options=all_categories,
    selection_mode="multi",
    default=all_categories,
    key="categories",
)

if not selected_categories:
    st.info("Select at least one category to see its monthly revenue.")
else:
    monthly = (
        df[df["category"].isin(selected_categories)]
        .assign(month=lambda data: data["date"].dt.to_period("M").dt.to_timestamp())
        .groupby(["month", "category"], as_index=False)["revenue"]
        .sum()
        .sort_values(["month", "category"])
    )

    st.line_chart(
        monthly,
        x="month",
        y="revenue",
        color="category",
        x_label="Month",
        y_label="Revenue ($)",
        alt=f"Monthly revenue over time for {', '.join(selected_categories)}",
    )

    st.download_button(
        "Download CSV",
        data=monthly.to_csv(index=False),
        file_name="monthly_revenue.csv",
        mime="text/csv",
        icon=":material/download:",
        width="stretch",
    )

    st.dataframe(
        monthly,
        column_config={
            "month": st.column_config.DatetimeColumn("Month", format="MMM YYYY"),
            "category": st.column_config.TextColumn("Category"),
            "revenue": st.column_config.NumberColumn("Revenue", format="$%.2f"),
        },
        hide_index=True,
        alt=f"Monthly revenue by category for {', '.join(selected_categories)}",
    )

if st.button("Show Raw Data", width="stretch"):
    st.dataframe(df, alt="Filtered sales records")
