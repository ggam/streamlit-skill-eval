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
st.line_chart(
    daily,
    x="date",
    y="revenue",
    x_label="Date",
    y_label="Revenue ($)",
    alt="Daily revenue trend for the selected region",
)

st.subheader("📅 Monthly Revenue by Category")
categories = st.pills(
    "Product categories",
    options=all_categories,
    default=all_categories,
    selection_mode="multi",
    key="categories",
)
if categories:
    monthly = (
        df[df["category"].isin(categories)]
        .assign(month=lambda d: d["date"].dt.to_period("M").dt.to_timestamp())
        .pivot_table(
            index="month",
            columns="category",
            values="revenue",
            aggfunc="sum",
            fill_value=0,
        )
        .reindex(columns=categories, fill_value=0)
        .reset_index()
    )
    st.line_chart(
        monthly,
        x="month",
        y=categories,
        x_label="Month",
        y_label="Revenue ($)",
        alt=f"Monthly revenue for {', '.join(categories)}",
    )
    st.dataframe(
        monthly,
        column_config={
            "month": st.column_config.DatetimeColumn("Month", format="MMM YYYY"),
            **{
                category: st.column_config.NumberColumn(category, format="$%.2f")
                for category in categories
            },
        },
        hide_index=True,
        alt=f"Monthly revenue by category for {', '.join(categories)}",
    )
    st.download_button(
        "Download monthly revenue as CSV",
        data=monthly.to_csv(index=False),
        file_name="monthly_revenue_by_category.csv",
        mime="text/csv",
        icon=":material/download:",
        width="stretch",
    )
else:
    st.info("Select at least one category to see monthly revenue.")

if st.button("Show Raw Data", width="stretch"):
    st.dataframe(df, alt="Raw sales rows for the selected region")
