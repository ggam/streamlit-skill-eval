import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")

df = pd.read_csv("sales.csv", parse_dates=["date"])

regions = ["All", "North", "South", "East", "West"]

# Restore the selected region from the page URL (e.g. ?region=North).
url_region = st.query_params.get("region", "All")
if url_region not in regions:
    url_region = "All"


def _sync_region_to_url():
    st.query_params["region"] = st.session_state.region


region = st.radio(
    "Region",
    regions,
    index=regions.index(url_region),
    horizontal=True,
    key="region",
    on_change=_sync_region_to_url,
)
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
