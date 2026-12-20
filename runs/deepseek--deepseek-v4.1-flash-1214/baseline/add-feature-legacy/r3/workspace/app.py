import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")

all_df = pd.read_csv("sales.csv", parse_dates=["date"])
df = all_df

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

st.subheader("📆 Monthly Revenue by Category")
categories = sorted(all_df["category"].unique())
selected_categories = st.pills(
    "Product categories",
    categories,
    selection_mode="multi",
    default=categories,
    key="monthly_categories",
)

if not selected_categories:
    st.info("Select at least one product category to see monthly revenue.")
else:
    category_df = df[df["category"].isin(selected_categories)]
    monthly = (
        category_df.assign(month=category_df["date"].dt.to_period("M").dt.to_timestamp())
        .pivot_table(index="month", columns="category", values="revenue", aggfunc="sum")
        .reindex(columns=selected_categories)
        .reset_index()
    )
    st.line_chart(
        monthly,
        x="month",
        y=selected_categories,
        x_label="Month",
        y_label="Revenue ($)",
        alt=f"Monthly revenue for {', '.join(selected_categories)}",
    )
    st.download_button(
        "Download selected rows as CSV",
        data=category_df.to_csv(index=False).encode("utf-8"),
        file_name="sales_selected_categories.csv",
        mime="text/csv",
        icon=":material/download:",
        key="download_category_rows",
    )

if st.button("Show Raw Data", width="stretch"):
    st.dataframe(df, width="stretch")
