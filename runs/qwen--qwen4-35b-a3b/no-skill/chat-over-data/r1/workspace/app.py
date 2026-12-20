import pandas as pd

import streamlit as st

from fake_llm import stream_answer

st.title("📊 Sales Overview Dashboard")

sales = pd.read_csv("sales.csv", parse_dates=["date"])

region = st.radio("Region", ["All", "North", "South", "East", "West"], horizontal=True)
df = sales if region == "All" else sales[sales["region"] == region]

col1, col2, col3 = st.columns(3)
col1.metric("Total Revenue", f"${df['revenue'].sum():,.0f}")
col2.metric("Units Sold", f"{df['units'].sum():,}")
col3.metric("Orders", f"{len(df):,}")

st.subheader("📈 Daily Revenue")
daily = df.groupby("date", as_index=False)["revenue"].sum()
st.line_chart(daily, x="date", y="revenue", use_container_width=True)

if st.button("Show Raw Data", use_container_width=True):
    st.dataframe(df, use_container_width=True)

st.divider()
st.subheader("💬 Ask about the sales data")

if "chat" not in st.session_state:
    st.session_state.chat = []

if st.button("🗑️ Clear chat", disabled=not st.session_state.chat):
    st.session_state.chat = []
    st.rerun()

for message in st.session_state.chat:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("e.g. Which region earns the most revenue?"):
    st.session_state.chat.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        answer = st.write_stream(stream_answer(prompt, sales))
    st.session_state.chat.append({"role": "assistant", "content": answer})
