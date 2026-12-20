import streamlit as st
from assistant import stream_reply

st.title("🤖 Support Assistant")
st.write("Ask the assistant about a customer issue.")

question = st.text_input("Your question")

if st.button("Ask") and question:
    placeholder = st.empty()
    answer = ""
    for chunk in stream_reply(question):
        answer += chunk
        placeholder.markdown(answer)
