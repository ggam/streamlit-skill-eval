import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")

df = pd.read_csv("sales.csv", parse_dates=["date"])

region = st.radio("Region", ["All", "North", "South", "East", "West"], horizontal=True, key="region")
if region != "All":
    df = df[df["region"] == region]


def load_sales() -> pd.DataFrame:
    fresh = pd.read_csv("sales.csv", parse_dates=["date"])
    if st.session_state.region != "All":
        fresh = fresh[fresh["region"] == st.session_state.region]
    return fresh


@st.fragment(run_every="30s")
def show_kpis() -> None:
    kpi = load_sales()
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Revenue", f"${kpi['revenue'].sum():,.0f}")
    col2.metric("Units Sold", f"{kpi['units'].sum():,}")
    col3.metric("Orders", f"{len(kpi):,}")


show_kpis()

st.subheader("📈 Daily Revenue")
daily = df.groupby("date", as_index=False)["revenue"].sum()
st.line_chart(daily, x="date", y="revenue", use_container_width=True)

if st.button("Show Raw Data", use_container_width=True):
    st.dataframe(df, use_container_width=True)
