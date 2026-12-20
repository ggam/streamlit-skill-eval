import uuid

import streamlit as st
from assistant import stream_reply

st.set_page_config(page_title="Support assistant", page_icon=":material/support_agent:")

chats = st.session_state.setdefault("chats", {})  # Chat ID -> messages
open_id = st.session_state.setdefault("chat_id", uuid.uuid4().hex)
messages = chats.setdefault(open_id, [])


def open_chat(chat_id: str) -> None:
    st.session_state.chat_id = chat_id


def new_chat() -> None:
    if chats[st.session_state.chat_id]:  # An empty chat stays open
        st.session_state.chat_id = uuid.uuid4().hex


with st.sidebar:
    st.button("New conversation", icon=":material/edit_square:", width="stretch", on_click=new_chat)
    st.caption("Recent")
    with st.container(gap=None):
        for chat_id, chat in reversed(chats.items()):
            if not chat:
                continue
            label = chat[0]["content"][:48]
            st.button(
                f"**{label}**" if chat_id == open_id else label,
                type="tertiary",
                wrap=False,
                key=f"chat_{chat_id}",
                on_click=open_chat,
                args=(chat_id,),
            )

st.title("Support assistant")

for msg in messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        for name in msg.get("files", []):
            st.caption(f":material/attach_file: {name}")
        if msg["role"] == "assistant":
            st.feedback("thumbs", key=f"feedback_{msg['id']}", persist_state="session")

prompt = st.chat_input(
    "Describe the customer's issue",
    accept_file="multiple",
    file_type=["log", "txt", "png", "jpg", "jpeg"],
    submit_mode="disable",
)

if prompt:
    files = list(prompt.files or [])
    history = [{"role": m["role"], "content": m["content"]} for m in messages]
    messages.append(
        {
            "id": uuid.uuid4().hex,
            "role": "user",
            "content": prompt.text,
            "files": [f.name for f in files],
        }
    )
    with st.chat_message("user"):
        st.markdown(prompt.text)
        for f in files:
            st.caption(f":material/attach_file: {f.name}")
    with st.chat_message("assistant"):
        reply = st.write_stream(
            stream_reply(prompt.text, history, [(f.name, f.getvalue()) for f in files])
        )
    messages.append({"id": uuid.uuid4().hex, "role": "assistant", "content": str(reply)})
    chats[open_id] = chats.pop(open_id)  # Most recent first in the sidebar
    st.rerun()
