"""Chat interface for the support team's assistant.

Keeps conversations on screen, passes earlier messages (and any attached
log files or screenshots) to the hosted model client in assistant.py,
streams replies, lets agents switch between chats from the sidebar, and
collects a thumbs rating per reply.
"""

import uuid

import streamlit as st

from assistant import stream_reply

IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
FILE_TYPES = ["png", "jpg", "jpeg", "gif", "webp", "txt", "log"]

st.set_page_config(page_title="Support assistant")

# --- Session state -----------------------------------------------------------

chats = st.session_state.setdefault("chats", {})  # chat ID -> list of messages
active_id = st.session_state.setdefault("chat_id", uuid.uuid4().hex)
messages = chats.setdefault(active_id, [])


def open_chat(chat_id: str) -> None:
    st.session_state.chat_id = chat_id


def start_new_chat() -> None:
    if chats[st.session_state.chat_id]:  # an empty chat stays open
        st.session_state.chat_id = uuid.uuid4().hex


def save_rating(message_id: str) -> None:
    """Record a reply's thumbs rating on the message itself."""
    rating = st.session_state.get(f"feedback_{message_id}")
    for chat in chats.values():
        for message in chat:
            if message["id"] == message_id:
                message["rating"] = rating


def request_retry() -> None:
    st.session_state.retry = True


# --- Rendering helpers -------------------------------------------------------


def show_attachments(message: dict) -> None:
    for index, attachment in enumerate(message.get("attachments", ())):
        name = attachment["name"]
        if name.rsplit(".", 1)[-1].lower() in IMAGE_EXTENSIONS:
            st.image(attachment["content"], caption=name, alt=f"Attached screenshot {name}")
        else:
            st.download_button(
                name,
                data=attachment["content"],
                file_name=name,
                icon=":material/description:",
                key=f"download_{message['id']}_{index}",
            )


def draw_feedback(message: dict) -> None:
    st.feedback(
        "thumbs",
        key=f"feedback_{message['id']}",
        persist_state="session",
        on_change=save_rating,
        args=(message["id"],),
    )


def generate_reply(history: list[dict[str, str]], question: str, attachments: list[tuple[str, bytes]]) -> None:
    """Stream the answer into an assistant bubble, store it, and redraw."""
    with st.chat_message("assistant"):
        reply = st.write_stream(stream_reply(question, history, attachments))
    messages.append({"id": uuid.uuid4().hex, "role": "assistant", "content": reply})
    st.rerun()


# --- Sidebar: conversations --------------------------------------------------

with st.sidebar:
    st.button(
        "New chat", icon=":material/edit_square:", width="stretch", on_click=start_new_chat
    )
    st.caption("Recent")
    with st.container(gap=None):
        for chat_id, chat in reversed(chats.items()):
            if not chat:
                continue
            label = chat[0]["content"][:48]
            st.button(
                f"**{label}**" if chat_id == active_id else label,
                type="tertiary",
                wrap=False,
                key=f"chat_{chat_id}",
                on_click=open_chat,
                args=(chat_id,),
            )

# --- Chat area ---------------------------------------------------------------

st.title(":material/support_agent: Support assistant")
st.caption("Ask about a customer issue. You can attach a log file or a screenshot.")

interrupted = bool(messages) and messages[-1]["role"] == "user"
retrying = interrupted and st.session_state.pop("retry", False)

if retrying:  # regenerate the reply that was interrupted by Stop
    pending = messages[-1]
    generate_reply(
        [{"role": m["role"], "content": m["content"]} for m in messages[:-1]],
        pending["content"],
        [(a["name"], a["content"]) for a in pending.get("attachments", ())],
    )

for message in messages:
    with st.chat_message(message["role"]):
        show_attachments(message)
        st.markdown(message["content"])
        if message["role"] == "assistant":
            draw_feedback(message)

if interrupted and not retrying:
    with st.chat_message("assistant"):
        st.caption("This response was interrupted.")
        st.button(
            "Try again", icon=":material/refresh:", type="tertiary", on_click=request_retry
        )

# --- New message -------------------------------------------------------------

submission = st.chat_input(
    "Ask about a customer issue",
    accept_file="multiple",
    file_type=FILE_TYPES,
    submit_mode="disable",
)

if submission:
    if isinstance(submission, str):  # no files accepted; keep type checkers happy
        text, uploaded = submission.strip(), []
    else:
        text = (submission.text or "").strip()
        uploaded = list(submission.files or ())

    if text or uploaded:
        attachment_pairs = [(f.name, f.getvalue()) for f in uploaded]
        question = text or "Please look at the file I attached."
        user_message = {"id": uuid.uuid4().hex, "role": "user", "content": question}
        if attachment_pairs:
            user_message["attachments"] = [
                {"name": name, "content": content} for name, content in attachment_pairs
            ]
        messages.append(user_message)
        chats[active_id] = chats.pop(active_id)  # most recent chat lists first

        with st.chat_message("user"):
            if text:
                st.markdown(text)
            show_attachments(user_message)

        generate_reply(
            [{"role": m["role"], "content": m["content"]} for m in messages[:-1]],
            question,
            attachment_pairs,
        )