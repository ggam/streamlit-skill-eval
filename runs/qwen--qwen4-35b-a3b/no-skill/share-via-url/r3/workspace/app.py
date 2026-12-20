import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")

df = pd.read_csv("sales.csv", parse_dates=["date"])

regions = ["All", "North", "South", "East", "West"]

# Persist the selected region in the URL so the page link is shareable.
if "region" in st.query_params and st.query_params["region"] in regions:
    default_region = st.query_params["region"]
else:
    default_region = "All"

region = st.radio("Region", regions, horizontal=True, index=regions.index(default_region))

# Keep the URL in sync with the current selection.
st.query_params["region"] = region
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
