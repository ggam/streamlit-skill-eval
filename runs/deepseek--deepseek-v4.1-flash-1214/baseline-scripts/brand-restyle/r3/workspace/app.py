import numpy as np
import pandas as pd

import streamlit as st

st.set_page_config(
    page_title="Account Health",
    page_icon=":material/analytics:",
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
    st.markdown("## :material/apartment: Account Health")
    region = st.segmented_control(
        "Region",
        ["All", "North", "South", "East", "West"],
        selection_mode="single",
        default="All",
        required=True,
        key="region",
        width="stretch",
        wrap=True,
    )
    st.space("small")
    st.caption("Data refreshed daily at 6:00.")

view = accounts if region == "All" else accounts[accounts["region"] == region]
revenue = pd.DataFrame(
    {"month": months, "revenue": (rng.normal(1.0, 0.08, 11).cumsum() + 20) * 10000}
).set_index("month")

st.title("Customer Account Health Dashboard", icon=":material/analytics:")

cards = [
    (
        "Total ARR",
        f"${view['arr'].sum():,.0f}",
        "+8.2% vs last quarter",
        ":material/account_balance_wallet:",
    ),
    (
        "Accounts",
        f"{len(view)}",
        "+2 new this month",
        ":material/groups:",
    ),
    (
        "Average Health",
        f"{view['health'].mean():.0f}",
        "-3 pts vs last month",
        ":material/monitor_heart:",
    ),
]
for column, (label, value, delta, icon) in zip(st.columns(3), cards):
    column.metric(
        label,
        value,
        delta=delta,
        icon=icon,
        border=True,
        height="stretch",
    )

with st.card("Monthly Recurring Revenue", icon=":material/trending_up:"):
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
            "dataset": {"source": revenue.reset_index()},
            "xAxis": {"type": "time"},
            "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
            "series": [
                {
                    "type": "line",
                    "name": "Monthly recurring revenue",
                    "encode": {
                        "x": "month",
                        "y": "revenue",
                        "tooltip": ["revenue"],
                    },
                    "smooth": True,
                    "showSymbol": False,
                    "lineStyle": {"width": 3},
                    "areaStyle": {"opacity": 0.08},
                }
            ],
        },
        height=340,
        alt="Monthly recurring revenue trend from January to November 2026, rising overall.",
    )

with st.card("Accounts Up For Renewal", icon=":material/event_upcoming:"):
    st.dataframe(
        view.sort_values("renewal"),
        hide_index=True,
        width="stretch",
        alt=f"Accounts up for renewal in the {region} region, sorted by renewal date.",
        column_config={
            "account": st.column_config.TextColumn("Account"),
            "region": st.column_config.TextColumn("Region"),
            "arr": st.column_config.NumberColumn("ARR", format="$%,d"),
            "health": st.column_config.ProgressColumn(
                "Health", min_value=0, max_value=100, format="%d"
            ),
            "renewal": st.column_config.DateColumn("Renewal", format="MMM D, YYYY"),
        },
    )

if st.button("Export Report", type="primary", icon=":material/download:"):
    st.success("Report exported!")
