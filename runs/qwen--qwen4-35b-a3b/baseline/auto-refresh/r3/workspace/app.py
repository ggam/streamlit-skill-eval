import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")

df = pd.read_csv("sales.csv", parse_dates=["date"])

region = st.radio(
    "Region", ["All", "North", "South", "East", "West"], horizontal=True, key="region"
)

if region != "All":
    df = df[df["region"] == region]


@st.fragment(run_every="30s")
def kpi_row():
    # Reload the CSV on each cycle so freshly appended rows are picked up.
    fresh = pd.read_csv("sales.csv", parse_dates=["date"])
    selected = st.session_state["region"]
    if selected != "All":
        fresh = fresh[fresh["region"] == selected]

    col1, col2, col3 = st.columns(3)
    col1.metric("Total Revenue", f"${fresh['revenue'].sum():,.0f}")
    col2.metric("Units Sold", f"{fresh['units'].sum():,}")
    col3.metric("Orders", f"{len(fresh):,}")


kpi_row()

st.subheader("📈 Daily Revenue")
daily = df.groupby("date", as_index=False)["revenue"].sum()
st.line_chart(daily, x="date", y="revenue", alt="Total revenue per day")

if st.button("Show Raw Data", width="stretch"):
    st.dataframe(df)
