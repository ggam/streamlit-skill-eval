import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")


def load_sales():
    df = pd.read_csv("sales.csv", parse_dates=["date"])
    if region != "All":
        df = df[df["region"] == region]
    return df


region = st.radio("Region", ["All", "North", "South", "East", "West"], horizontal=True)


@st.fragment(run_every="30s")
def live_section():
    df = load_sales()

    col1, col2, col3 = st.columns(3)
    col1.metric("Total Revenue", f"${df['revenue'].sum():,.0f}")
    col2.metric("Units Sold", f"{df['units'].sum():,}")
    col3.metric("Orders", f"{len(df):,}")

    st.subheader("📈 Daily Revenue")
    daily = df.groupby("date", as_index=False)["revenue"].sum()
    st.line_chart(daily, x="date", y="revenue", use_container_width=True)


live_section()

if st.button("Show Raw Data", use_container_width=True):
    st.dataframe(load_sales(), use_container_width=True)