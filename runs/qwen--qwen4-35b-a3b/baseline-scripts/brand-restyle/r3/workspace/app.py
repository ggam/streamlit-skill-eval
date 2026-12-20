import numpy as np
import pandas as pd

import streamlit as st

st.set_page_config(
    page_title="Account Health", page_icon=":material/analytics:", layout="wide"
)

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
    st.title("Account Health", icon=":material/business:")
    region = st.selectbox(
        "Region", ["All", "North", "South", "East", "West"], icon=":material/place:"
    )
    st.caption("Data refreshed daily at 6:00.")

view = accounts if region == "All" else accounts[accounts["region"] == region]
revenue = pd.DataFrame(
    {"month": months, "revenue": (rng.normal(1.0, 0.08, 11).cumsum() + 20) * 10000}
).set_index("month")

st.title("Customer account health dashboard", icon=":material/analytics:")

cards = [
    ("Total ARR", f"${view['arr'].sum():,.0f}", "+8.2% vs last quarter"),
    ("Accounts", f"{len(view)}", "+2 new this month"),
    ("Average health", f"{view['health'].mean():.0f}", "-3 pts vs last month"),
]
for column, (label, value, delta) in zip(st.columns(3), cards):
    column.metric(label, value, delta, border=True)

st.subheader("Monthly recurring revenue", icon=":material/show_chart:")
st.line_chart(revenue, alt="Monthly recurring revenue trending upward over 11 months")

st.subheader("Accounts up for renewal", icon=":material/event_repeat:")
st.dataframe(
    view.sort_values("renewal"),
    hide_index=True,
    alt="Accounts due for renewal, soonest first",
)

if st.button("Export report", icon=":material/download:", type="primary"):
    st.success("Report exported!")