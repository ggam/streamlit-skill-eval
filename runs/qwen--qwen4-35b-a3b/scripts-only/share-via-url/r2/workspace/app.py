import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")

df = pd.read_csv("sales.csv", parse_dates=["date"])

REGIONS = ["All", "North", "South", "East", "West"]

# Restore the region from the URL (?region=...) so links are shareable
def _on_region_change():
    if st.session_state.region == "All":
        if "region" in st.query_params:
            del st.query_params["region"]
    else:
        st.query_params["region"] = st.session_state.region

initial_region = st.query_params.get("region", "All")
if initial_region not in REGIONS:
    initial_region = "All"

region = st.radio(
    "Region",
    REGIONS,
    horizontal=True,
    index=REGIONS.index(initial_region),
    key="region",
    on_change=_on_region_change,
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
