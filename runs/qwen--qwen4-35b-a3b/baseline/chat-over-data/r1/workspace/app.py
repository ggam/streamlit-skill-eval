import pandas as pd

import streamlit as st

from fake_llm import stream_answer

st.set_page_config(page_title="Sales Overview Dashboard", page_icon=":material/bar_chart:")
st.title("📊 Sales Overview Dashboard")


@st.cache_data
def load_data() -> pd.DataFrame:
    return pd.read_csv("sales.csv", parse_dates=["date"])


df = load_data()

region = st.radio("Region", ["All", "North", "South", "East", "West"], horizontal=True)
filtered = df if region == "All" else df[df["region"] == region]

col1, col2, col3 = st.columns(3)
col1.metric("Total Revenue", f"${filtered['revenue'].sum():,.0f}")
col2.metric("Units Sold", f"{filtered['units'].sum():,}")
col3.metric("Orders", f"{len(filtered):,}")

st.subheader("📈 Daily Revenue")
daily = filtered.groupby("date", as_index=False)["revenue"].sum()
st.line_chart(daily, x="date", y="revenue", width="stretch")

if st.button("Show Raw Data", width="stretch"):
    st.dataframe(filtered, width="stretch")

st.divider()
st.subheader("💬 Ask about the sales data")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])

if prompt := st.chat_input("Ask a question about the sales data"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.write(prompt)

    with st.chat_message("assistant"):
        answer = st.write_stream(stream_answer(prompt, df))

    st.session_state.messages.append({"role": "assistant", "content": answer})