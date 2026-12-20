import pandas as pd
import streamlit as st

st.title("📊 Sales Overview Dashboard")


@st.cache_data(ttl=30)
def load_sales() -> pd.DataFrame:
    return pd.read_csv("sales.csv", parse_dates=["date"])


@st.fragment(run_every="30s")
def render_kpis(region: str) -> None:
    df = load_sales()
    if region != "All":
        df = df[df["region"] == region]

    col1, col2, col3 = st.columns(3)
    col1.metric("Total Revenue", f"${df['revenue'].sum():,.0f}")
    col2.metric("Units Sold", f"{df['units'].sum():,}")
    col3.metric("Orders", f"{len(df):,}")


region = st.radio("Region", ["All", "North", "South", "East", "West"], horizontal=True)
render_kpis(region)

df = load_sales()
if region != "All":
    df = df[df["region"] == region]

st.subheader("📈 Daily Revenue")
daily = df.groupby("date", as_index=False)["revenue"].sum()
st.line_chart(daily, x="date", y="revenue", alt="Daily revenue over time")

if st.button("Show Raw Data", width="stretch"):
    st.dataframe(df)