import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")

df = pd.read_csv("sales.csv", parse_dates=["date"])

region = st.radio("Region", ["All", "North", "South", "East", "West"], horizontal=True, key="region")


@st.fragment(run_every="30s")
def kpi_row():
    # Re-read the CSV on each tick so rows appended by other processes appear.
    live_df = pd.read_csv("sales.csv", parse_dates=["date"])
    selected_region = st.session_state.get("region", "All")
    if selected_region != "All":
        live_df = live_df[live_df["region"] == selected_region]

    col1, col2, col3 = st.columns(3)
    col1.metric("Total Revenue", f"${live_df['revenue'].sum():,.0f}")
    col2.metric("Units Sold", f"{live_df['units'].sum():,}")
    col3.metric("Orders", f"{len(live_df):,}")


kpi_row()

if region != "All":
    df = df[df["region"] == region]

st.subheader("📈 Daily Revenue")
daily = df.groupby("date", as_index=False)["revenue"].sum()
st.line_chart(daily, x="date", y="revenue", use_container_width=True)

if st.button("Show Raw Data", use_container_width=True):
    st.dataframe(df, use_container_width=True)
