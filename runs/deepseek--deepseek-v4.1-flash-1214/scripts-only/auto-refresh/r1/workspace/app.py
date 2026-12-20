import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")

region = st.radio("Region", ["All", "North", "South", "East", "West"], horizontal=True)


@st.fragment(run_every=30)
def show_dashboard(selected_region):
    df = pd.read_csv("sales.csv", parse_dates=["date"])
    if selected_region != "All":
        df = df[df["region"] == selected_region]

    col1, col2, col3 = st.columns(3)
    col1.metric("Total Revenue", f"${df['revenue'].sum():,.0f}")
    col2.metric("Units Sold", f"{df['units'].sum():,}")
    col3.metric("Orders", f"{len(df):,}")

    st.subheader("📈 Daily revenue")
    daily = df.groupby("date", as_index=False)["revenue"].sum()
    st.line_chart(
        daily,
        x="date",
        y="revenue",
        width="stretch",
        alt="Daily revenue over time",
    )

    if st.button("Show Raw Data", width="stretch"):
        st.dataframe(df, width="stretch", alt="Filtered sales records")


show_dashboard(region)
