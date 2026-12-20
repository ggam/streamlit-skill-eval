import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")


@st.cache_data(ttl="25s")  # slightly shorter than the 30s refresh below, so each tick re-reads the file
def load_sales() -> pd.DataFrame:
    return pd.read_csv("sales.csv", parse_dates=["date"])


def apply_region(df: pd.DataFrame, region: str) -> pd.DataFrame:
    return df if region == "All" else df[df["region"] == region]


region = st.radio("Region", ["All", "North", "South", "East", "West"], horizontal=True)


@st.fragment(run_every="30s")
def show_kpis(region: str) -> None:
    """KPI row that re-reads sales.csv and redraws on its own every 30 seconds."""
    df = apply_region(load_sales(), region)
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Revenue", f"${df['revenue'].sum():,.0f}")
    col2.metric("Units Sold", f"{df['units'].sum():,}")
    col3.metric("Orders", f"{len(df):,}")


show_kpis(region)

df = apply_region(load_sales(), region)

st.subheader("📈 Daily Revenue")
daily = df.groupby("date", as_index=False)["revenue"].sum()
st.line_chart(daily, x="date", y="revenue", alt="Daily revenue over time")

if st.button("Show Raw Data", width="stretch"):
    st.dataframe(df)
