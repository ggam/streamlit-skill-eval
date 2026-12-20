import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")

df = pd.read_csv("sales.csv", parse_dates=["date"])

region = st.radio("Region", ["All", "North", "South", "East", "West"], horizontal=True)


@st.fragment(run_every=30)
def kpi_section(region: str):
    # Re-read the CSV each run so rows appended by other processes show up.
    fresh = pd.read_csv("sales.csv", parse_dates=["date"])
    if region != "All":
        fresh = fresh[fresh["region"] == region]
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Revenue", f"${fresh['revenue'].sum():,.0f}")
    col2.metric("Units Sold", f"{fresh['units'].sum():,}")
    col3.metric("Orders", f"{len(fresh):,}")


kpi_section(region)

st.subheader("📈 Daily Revenue")
daily = df.groupby("date", as_index=False)["revenue"].sum()
st.line_chart(daily, x="date", y="revenue", use_container_width=True)

if st.button("Show Raw Data", use_container_width=True):
    st.dataframe(df, use_container_width=True)
