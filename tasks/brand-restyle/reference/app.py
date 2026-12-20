import numpy as np
import pandas as pd

import streamlit as st

st.set_page_config(page_title="Account health", page_icon=":material/monitor_heart:", layout="wide")

rng = np.random.default_rng(7)
months = pd.date_range("2026-01-01", periods=11, freq="MS")
accounts = pd.DataFrame(
    {
        "account": [f"Account {n}" for n in range(1, 13)],
        "region": ["North", "South", "East", "West"] * 3,
        "arr": rng.integers(40, 400, 12) * 1000,
        "health": rng.integers(35, 99, 12),
        "renewal": pd.date_range("2027-01-15", periods=12, freq="21D"),
    }
)

with st.sidebar:
    st.header("Account health", anchor=False)
    region = st.selectbox("Region", ["All", "North", "South", "East", "West"])
    st.caption("Data refreshed daily at 6:00.")

view = accounts if region == "All" else accounts[accounts["region"] == region]
revenue = pd.DataFrame(
    {"month": months, "revenue": (rng.normal(1.0, 0.08, 11).cumsum() + 20) * 10000}
)

st.title("Customer account health", anchor=False)

with st.container(horizontal=True):
    st.metric("Total ARR", f"${view['arr'].sum():,.0f}", "+8.2% vs last quarter", border=True)
    st.metric("Accounts", f"{len(view)}", "+2 new this month", border=True)
    st.metric("Average health", f"{view['health'].mean():.0f}", "-3 pts vs last month", border=True)

with st.container(border=True):
    st.subheader("Monthly recurring revenue", anchor=False)
    st.line_chart(
        revenue, x="month", y="revenue",
        alt="Monthly recurring revenue, January to November 2026, trending up.",
    )

with st.container(border=True):
    st.subheader("Accounts up for renewal", anchor=False)
    st.dataframe(
        view.sort_values("renewal"),
        hide_index=True,
        alt="Accounts ordered by renewal date, with region, ARR and health score.",
        column_config={
            "account": "Account",
            "region": "Region",
            "arr": st.column_config.NumberColumn("ARR", format="dollar"),
            "health": st.column_config.ProgressColumn("Health", min_value=0, max_value=100),
            "renewal": st.column_config.DateColumn("Renewal", format="MMM D, YYYY"),
        },
    )

if st.button("Export report", type="primary", icon=":material/download:"):
    st.success("Report exported.")
