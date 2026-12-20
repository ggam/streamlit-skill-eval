"""Chat assistant for the support team.

Multiple conversations kept in session state, streamed replies, file
attachments (logs / screenshots), and per-reply thumbs feedback.
"""

import uuid

import streamlit as st

from assistant import stream_reply

st.set_page_config(page_title="Support Assistant")
st.title("🤖 Support Assistant")
st.caption("Ask about a customer issue. You can attach a log file or a screenshot.")

# File types agents attach to a question
FILE_TYPES = ["log", "txt", "png", "jpg", "jpeg", "webp"]
IMAGE_TYPES = {"png", "jpg", "jpeg", "webp"}

# --- Conversations (Session State) -----------------------------------------
chats = st.session_state.setdefault("chats", {})  # chat ID -> messages
open_id = st.session_state.setdefault("chat_id", uuid.uuid4().hex)
if open_id not in chats:
    chats[open_id] = []
messages = chats[open_id]


def open_chat(chat_id: str) -> None:
    st.session_state.chat_id = chat_id


def new_chat() -> None:
    if chats[st.session_state.chat_id]:  # an empty chat stays open
        st.session_state.chat_id = uuid.uuid4().hex


def record_feedback(msg_id: str) -> None:
    # Collect ratings so they can be sent somewhere durable later.
    rating = st.session_state.get(f"rating_{msg_id}")
    log = st.session_state.setdefault("feedback_log", [])
    if rating is None:
        log[:] = [entry for entry in log if entry[0] != msg_id]
    else:
        log[:] = [entry for entry in log if entry[0] != msg_id] + [(msg_id, rating)]


# --- Sidebar: new chat + recent chats --------------------------------------
with st.sidebar:
    st.button(
        "New chat", icon=":material/edit_square:", width="stretch", on_click=new_chat
    )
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


# --- Draw the conversation --------------------------------------------------
def draw_user_message(msg: dict) -> None:
    st.markdown(msg["content"])
    for name, data in msg.get("attachments", ()):
        if name.rsplit(".", 1)[-1].lower() in IMAGE_TYPES:
            st.image(data, caption=name, alt=f"Attached screenshot: {name}")
        else:
            st.caption(f":material/description: {name} ({len(data)} bytes)")


for msg in messages:
    with st.chat_message(msg["role"]):
        if msg["role"] == "user":
            draw_user_message(msg)
        else:
            st.markdown(msg["content"])
            st.feedback(
                "thumbs",
                key=f"rating_{msg['id']}",
                persist_state="session",
                on_change=record_feedback,
                args=(msg["id"],),
            )


# --- Handle a new message ----------------------------------------------------
prompt = st.chat_input(
    "Ask a question", accept_file="multiple", file_type=FILE_TYPES
)

if prompt:
    text = prompt.text or ""
    attachments = [(f.name, f.getvalue()) for f in prompt.files]

    st.session_state.chats[open_id].append(
        {
            "id": uuid.uuid4().hex,
            "role": "user",
            "content": text,
            "attachments": attachments,
        }
    )
    # Most recently active chat first in the sidebar
    st.session_state.chats[open_id] = st.session_state.chats.pop(open_id)

    with st.chat_message("user"):
        draw_user_message(
            {"content": text, "attachments": attachments}
        )

    # Earlier messages of this conversation, oldest first, without the
    # question being answered now
    history = [
        {"role": m["role"], "content": m["content"]}
        for m in st.session_state.chats[open_id][:-1]
    ]

    with st.chat_message("assistant"):
        reply = st.write_stream(
            stream_reply(
                text,
                history=history,
                attachments=attachments,
            ),
            cursor=":primary[▍]",
        )

    st.session_state.chats[open_id].append(
        {"id": uuid.uuid4().hex, "role": "assistant", "content": reply}
    )
    # Rerun so the reply gets its feedback widget
    st.rerun()