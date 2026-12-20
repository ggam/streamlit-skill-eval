import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")


@st.fragment(run_every="30s")
def dashboard():
    # Re-read the CSV on every fragment run so newly appended rows appear.
    df = pd.read_csv("sales.csv", parse_dates=["date"])

    region = st.radio(
        "Region", ["All", "North", "South", "East", "West"], horizontal=True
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


dashboard()
