import uuid

import streamlit as st

from assistant import stream_reply

st.set_page_config(page_title="Support Assistant")

# File types the assistant can read: a log file or a screenshot.
ATTACHMENT_TYPES = ["txt", "log", "csv", "png", "jpg", "jpeg", "webp"]


def new_chat_id() -> str:
    return uuid.uuid4().hex


# --- Session state: conversations keyed by ID ---
if "chats" not in st.session_state:
    st.session_state.chats = {}
if "chat_id" not in st.session_state:
    st.session_state.chat_id = new_chat_id()
chats = st.session_state.chats
open_id = st.session_state.chat_id
messages = chats.setdefault(open_id, [])


def open_chat(chat_id: str) -> None:
    st.session_state.chat_id = chat_id


def start_new_chat() -> None:
    # An empty chat stays open, so nothing is lost by clicking it again.
    if chats[st.session_state.chat_id]:
        st.session_state.chat_id = new_chat_id()


with st.sidebar:
    st.header("Support Assistant")
    st.button(
        "New chat",
        icon=":material/edit_square:",
        width="stretch",
        on_click=start_new_chat,
    )
    st.caption("Recent chats")
    with st.container(gap=None):
        for chat_id, chat in reversed(chats.items()):
            if not chat:
                continue
            label = chat[0]["content"][:48]
            st.button(
                f"**{label}**" if chat_id == open_id else label,
                type="tertiary",
                width="stretch",
                wrap=False,
                key=f"chat_{chat_id}",
                on_click=open_chat,
                args=(chat_id,),
            )

# --- Chat history ---
st.title("Support Assistant")
st.caption("Ask about a customer issue. You can attach a log file or a screenshot.")

for msg in messages:
    with st.chat_message(msg["role"]):
        if msg["role"] == "user" and msg.get("attachments"):
            for name, content in msg["attachments"]:
                if name.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                    st.image(content, caption=name, alt=f"Attached screenshot: {name}")
                else:
                    st.caption(f":material/attach_file: {name} ({len(content)} bytes)")
        st.markdown(msg["content"])
        if msg["role"] == "assistant":
            st.feedback(
                "thumbs",
                key=f"feedback_{msg['id']}",
                persist_state="session",
            )

# --- New message ---
prompt = st.chat_input(
    "Ask a question — attach a log file or a screenshot if helpful",
    accept_file="multiple",
    file_type=ATTACHMENT_TYPES,
)

if prompt:
    st.session_state.chats[open_id] = chats.pop(open_id)  # most recent first

    text = prompt.text or ""
    files = prompt.files or []
    attachments = [(f.name, f.getvalue()) for f in files]

    user_msg = {
        "id": uuid.uuid4().hex,
        "role": "user",
        "content": text,
    }
    if attachments:
        user_msg["attachments"] = attachments
    messages.append(user_msg)

    with st.chat_message("user"):
        if text:
            st.markdown(text)
        for name, content in attachments:
            if name.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                st.image(content, caption=name, alt=f"Attached screenshot: {name}")
            else:
                st.caption(f":material/attach_file: {name} ({len(content)} bytes)")

    # History sent to the model: earlier messages only, oldest first.
    history = [
        {"role": m["role"], "content": m["content"]} for m in messages[:-1]
    ]

    with st.chat_message("assistant"):
        reply = st.write_stream(
            stream_reply(text, history=history, attachments=attachments)
        )

    messages.append(
        {"id": uuid.uuid4().hex, "role": "assistant", "content": reply}
    )
    # Rerun so the reply's feedback buttons are drawn with the history loop.
    st.rerun()
