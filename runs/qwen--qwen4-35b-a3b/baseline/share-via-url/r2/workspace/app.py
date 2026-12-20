import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")

df = pd.read_csv("sales.csv", parse_dates=["date"])

# key + bind keeps the selection in the URL (?region=North), so the link is shareable.
region = st.radio(
    "Region",
    ["All", "North", "South", "East", "West"],
    key="region",
    bind="query-params",
    horizontal=True,
)
if region != "All":
    df = df[df["region"] == region]

col1, col2, col3 = st.columns(3)
col1.metric("Total Revenue", f"${df['revenue'].sum():,.0f}")
col2.metric("Units Sold", f"{df['units'].sum():,}")
col3.metric("Orders", f"{len(df):,}")

st.subheader("📈 Daily Revenue")
daily = df.groupby("date", as_index=False)["revenue"].sum()
st.line_chart(daily, x="date", y="revenue")

if st.button("Show Raw Data", width="stretch"):
    st.dataframe(df)
