import numpy as np
import pandas as pd

import streamlit as st

st.set_page_config(
    page_title="Account health dashboard",
    page_icon=":material/monitoring:",
    layout="wide",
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
    st.markdown("### :material/apartment: Account health")
    region = st.segmented_control(
        "Region", ["All", "North", "South", "East", "West"], default="All"
    )
    st.caption("Data refreshed daily at 6:00.")

view = accounts if region in (None, "All") else accounts[accounts["region"] == region]
revenue = pd.DataFrame(
    {"month": months, "revenue": (rng.normal(1.0, 0.08, 11).cumsum() + 20) * 10000}
).set_index("month")

st.title("Customer account health dashboard", icon=":material/monitoring:")

cards = [
    ("Total ARR", f"${view['arr'].sum():,.0f}", "+8.2% vs last quarter"),
    ("Accounts", f"{len(view)}", "+2 new this month"),
    ("Average health", f"{view['health'].mean():.0f}", "-3 pts vs last month"),
]
for column, (label, value, delta) in zip(st.columns(3), cards):
    with column, st.container(border=True):
        st.metric(label, value, delta=delta)

st.subheader("Monthly recurring revenue", icon=":material/show_chart:")
st.line_chart(
    revenue,
    x_label="Month",
    y_label="Revenue (USD)",
    alt="Monthly recurring revenue climbing steadily across 2026",
)

st.subheader("Accounts up for renewal", icon=":material/event:")
st.dataframe(
    view.sort_values("renewal"),
    hide_index=True,
    alt="Accounts ordered by upcoming renewal date",
)

if st.button("Export report", type="primary", icon=":material/download:"):
    st.success("Report exported!")