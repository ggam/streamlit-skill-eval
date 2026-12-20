import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")

df = pd.read_csv("sales.csv", parse_dates=["date"])

region_options = ["All", "North", "South", "East", "West"]

# Restore the selected region from the URL (if present) so shared links open with the same region
requested = st.query_params.get("region", "All")
if requested not in region_options:
    requested = "All"

region = st.radio(
    "Region",
    region_options,
    horizontal=True,
    index=region_options.index(requested),
)

# Keep the URL in sync so copying the page link shares the current selection
if st.query_params.get("region") != region:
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
