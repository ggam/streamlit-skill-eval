import numpy as np
import pandas as pd

import streamlit as st

st.set_page_config(
    page_title="Account Health",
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
    st.header("Account health", icon=":material/business:")
    region = st.segmented_control(
        "Region",
        ["All", "North", "South", "East", "West"],
        default="All",
        width="stretch",
        wrap=True,
    )
    st.caption("Data refreshed daily at 6:00.")

if region is None:  # Defensive: the control has a default, but stay safe.
    region = "All"

view = accounts if region == "All" else accounts[accounts["region"] == region]
revenue = pd.DataFrame(
    {"month": months, "revenue": (rng.normal(1.0, 0.08, 11).cumsum() + 20) * 10000}
).set_index("month")

st.title("Customer account health dashboard")

for column, (label, value, delta, description) in zip(
    st.columns(3),
    [
        ("Total ARR", f"${view['arr'].sum():,.0f}", "+8.2%", "vs last quarter"),
        ("Accounts", f"{len(view)}", "+2", "new this month"),
        ("Average health", f"{view['health'].mean():.0f}", "-3 pts", "vs last month"),
    ],
):
    column.metric(
        label,
        value,
        delta=delta,
        delta_description=description,
        border=True,
    )

st.header("Monthly recurring revenue", icon=":material/show_chart:")
st.line_chart(
    revenue,
    alt="Cumulative monthly recurring revenue trending upward over eleven months",
)

st.header("Accounts up for renewal", icon=":material/calendar_month:")
st.dataframe(
    view.sort_values("renewal"),
    hide_index=True,
    column_config={
        "account": "Account",
        "region": "Region",
        "arr": st.column_config.NumberColumn("ARR", format="dollar"),
        "health": st.column_config.ProgressColumn(
            "Health", min_value=0, max_value=100, format="%d"
        ),
        "renewal": st.column_config.DatetimeColumn(
            "Renewal date", format="MMM D, YYYY"
        ),
    },
    alt="Accounts with their ARR, health score, and upcoming renewal dates",
)

if st.button("Export report", type="primary", icon=":material/download:"):
    st.success("Report exported!")