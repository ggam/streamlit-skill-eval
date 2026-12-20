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
    st.header("Account Health", icon=":material/domain:", anchor=False)
    region = st.selectbox(
        "Region",
        ["All", "North", "South", "East", "West"],
        icon=":material/public:",
    )
    st.caption("Data refreshed daily at 6:00.")

view = accounts if region == "All" else accounts[accounts["region"] == region]
revenue = pd.DataFrame(
    {"month": months, "revenue": (rng.normal(1.0, 0.08, 11).cumsum() + 20) * 10000}
).set_index("month")

st.title("Customer Account Health Dashboard", icon=":material/monitoring:")

cards = [
    (
        "Total ARR",
        f"${view['arr'].sum():,.0f}",
        "+8.2%",
        "vs last quarter",
        ":material/payments:",
    ),
    (
        "Accounts",
        f"{len(view)}",
        "+2",
        "new this month",
        ":material/groups:",
    ),
    (
        "Average Health",
        f"{view['health'].mean():.0f}",
        "-3 pts",
        "vs last month",
        ":material/monitor_heart:",
    ),
]
for column, (label, value, delta, delta_description, icon) in zip(
    st.columns(3, gap="medium"), cards
):
    column.metric(
        label,
        value,
        delta=delta,
        delta_description=delta_description,
        icon=icon,
        border=True,
    )

st.subheader("Monthly Recurring Revenue")
st.line_chart(
    revenue,
    x_label="Month",
    y_label="Revenue (USD)",
    color="primary",
    alt="Line chart showing monthly recurring revenue trending upward over eleven months in 2026.",
)

st.subheader("Accounts Up For Renewal")
st.dataframe(
    view.sort_values("renewal"),
    hide_index=True,
    width="stretch",
    alt="Table of accounts sorted by renewal date, showing account name, region, ARR, health score, and renewal date.",
    column_config={
        "account": st.column_config.TextColumn("Account"),
        "region": st.column_config.TextColumn("Region"),
        "arr": st.column_config.NumberColumn("ARR", format="$%d"),
        "health": st.column_config.ProgressColumn(
            "Health", min_value=0, max_value=100, format="%d", color="#0F766E"
        ),
        "renewal": st.column_config.DateColumn("Renewal", format="MMM D, YYYY"),
    },
)

if st.button("Export Report", type="primary", icon=":material/download:"):
    st.success("Report exported!", icon=":material/check_circle:")
