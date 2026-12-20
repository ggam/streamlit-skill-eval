import uuid

import streamlit as st

from assistant import stream_reply

st.set_page_config(page_title="Support Assistant", page_icon=":material/support_agent:")

IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif", "bmp"}
LOG_EXTENSIONS = {"log", "txt", "md", "csv", "json", "yaml", "yml"}

# --- Session state: conversations by ID, the open one, and collected feedback ---
st.session_state.setdefault("chats", {})  # chat ID -> list of messages
st.session_state.setdefault("chat_id", uuid.uuid4().hex)
st.session_state.setdefault("feedback_log", [])


def open_chat(chat_id: str) -> None:
    st.session_state.chat_id = chat_id


def new_chat() -> None:
    if st.session_state.chats[st.session_state.chat_id]:  # an empty chat stays open
        st.session_state.chat_id = uuid.uuid4().hex


def record_feedback(message_id: str) -> None:
    # The callback receives only `args`; the widget's current rating is in
    # session state under its key.
    rating = st.session_state.get(f"feedback_{message_id}")
    st.session_state.feedback_log.append({"message_id": message_id, "rating": rating})


def draw_attachment(name: str, content: bytes) -> None:
    extension = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if extension in IMAGE_EXTENSIONS:
        st.image(content, caption=name, width="content")
    elif extension in LOG_EXTENSIONS:
        st.caption(f":material/description: {name}")
        try:
            text = content.decode()
        except UnicodeDecodeError:
            st.write(f"{name} ({len(content)} bytes, binary)")
        else:
            st.code(text or "(empty file)")
    else:
        st.write(f"{name} ({len(content)} bytes)")


# --- Sidebar: start a new conversation, reopen earlier ones ---
with st.sidebar:
    st.button(
        "New chat", icon=":material/edit_square:", width="stretch", on_click=new_chat
    )
    chats = st.session_state.chats
    open_id = st.session_state.chat_id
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

st.title("Support Assistant")
st.caption("Ask about a customer issue. Attach a log file or a screenshot to your question.")

messages = chats.setdefault(open_id, [])

# --- Conversation history stays on screen ---
for msg in messages:
    with st.chat_message(msg["role"]):
        if msg["content"]:
            st.markdown(msg["content"])
        for name, content in msg.get("attachments", ()):
            draw_attachment(name, content)
        if msg["role"] == "assistant":
            st.feedback(
                "thumbs",
                key=f"feedback_{msg['id']}",
                on_change=record_feedback,
                args=(msg["id"],),
                persist_state="session",
            )

# --- New message, with optional attachments ---
submission = st.chat_input(
    "Describe the issue — attach a log file or a screenshot",
    accept_file="multiple",
    file_type=["log", "txt"] + sorted(LOG_EXTENSIONS - {"log", "txt"})
    + sorted(IMAGE_EXTENSIONS),
    submit_mode="disable",
)

if submission:
    text = (submission.text or "").strip()
    attachments = [(f.name, f.getvalue()) for f in submission.files]
    if text or attachments:
        messages.append(
            {
                "id": uuid.uuid4().hex,
                "role": "user",
                "content": text,
                "attachments": attachments,
            }
        )
        # Move this chat to the end so the sidebar lists the most recently
        # active conversation first (it is drawn in reverse order).
        chats[open_id] = chats.pop(open_id)

        with st.chat_message("user"):
            if text:
                st.markdown(text)
            for name, content in attachments:
                draw_attachment(name, content)

        # The assistant gets the earlier messages of this conversation,
        # oldest first, plus the files attached to this message.
        history = [
            {"role": m["role"], "content": m["content"]}
            for m in messages[:-1]
            if m["content"]
        ]
        with st.chat_message("assistant"):
            answer = st.write_stream(
                stream_reply(text, history=history, attachments=attachments)
            )
        messages.append(
            {
                "id": uuid.uuid4().hex,
                "role": "assistant",
                "content": answer,
                "attachments": [],
            }
        )
        st.rerun()