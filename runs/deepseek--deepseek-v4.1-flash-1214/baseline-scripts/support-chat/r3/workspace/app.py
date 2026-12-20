from __future__ import annotations

import uuid
from typing import Any

import streamlit as st
from assistant import stream_reply

st.set_page_config(
    page_title="Support assistant",
    page_icon=":material/support_agent:",
    layout="centered",
)

CURSOR = ":primary[▍]"
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg")
Message = dict[str, Any]
Attachment = dict[str, Any]


def new_id() -> str:
    return uuid.uuid4().hex


def chats() -> dict[str, list[Message]]:
    """Every conversation in the session by ID, least recently active first."""
    if "chats" not in st.session_state:
        st.session_state["chats"] = {}
    conversations: dict[str, list[Message]] = st.session_state["chats"]
    return conversations


def chat_id() -> str:
    """The ID of the open conversation."""
    if "chat_id" not in st.session_state:
        st.session_state["chat_id"] = new_id()
    open_id: str = st.session_state["chat_id"]
    return open_id


def messages() -> list[Message]:
    """The open conversation."""
    conversations = chats()
    current_id = chat_id()
    if current_id not in conversations:
        conversations[current_id] = []
    return conversations[current_id]


def new_chat() -> None:
    if messages():
        st.session_state.chat_id = new_id()


def open_chat(target: str) -> None:
    st.session_state.chat_id = target


def retry() -> None:
    st.session_state.retry = True


def chat_title(history: list[Message]) -> str:
    """The opening question, or its attachment name, for the sidebar."""
    for message in history:
        if message["role"] == "user":
            if text := message["content"].strip():
                return text[:48]
            if attachments := message.get("attachments"):
                return attachments[0]["name"][:48]
    return "New conversation"


def is_image(attachment: Attachment) -> bool:
    return attachment.get("type", "").startswith("image/") or attachment[
        "name"
    ].lower().endswith(IMAGE_EXTENSIONS)


def render_attachment(
    attachment: Attachment, message_id: str, index: int
) -> None:
    name = attachment["name"]
    data = attachment["data"]
    if is_image(attachment):
        st.image(
            data,
            caption=name,
            width="content",
            alt=f"Attached screenshot: {name}",
        )
    else:
        with st.expander(f"Attached file: {name}"):
            st.code(data.decode("utf-8", errors="replace"), language="text")
            st.download_button(
                "Download file",
                data=data,
                file_name=name,
                key=f"download_{message_id}_{index}",
                on_click="ignore",
                icon=":material/download:",
                type="tertiary",
            )


def render_user(message: Message) -> None:
    with st.chat_message("user"):
        if message["content"]:
            st.markdown(message["content"])
        for index, attachment in enumerate(message.get("attachments", [])):
            render_attachment(attachment, message["id"], index)


def record_feedback(message_id: str, target_chat_id: str) -> None:
    """Collect each reply's rating in Session State."""
    rating = st.session_state.get(f"feedback_{message_id}")
    feedback = st.session_state.setdefault("feedback", {})
    if rating is None:
        feedback.pop(message_id, None)
    else:
        feedback[message_id] = {"chat_id": target_chat_id, "rating": rating}
        st.toast("Thanks for the feedback.", icon=":material/thumb_up:")


def render_feedback(message_id: str) -> None:
    st.feedback(
        "thumbs",
        key=f"feedback_{message_id}",
        persist_state="session",
        on_change=record_feedback,
        args=(message_id, chat_id()),
    )


def render_assistant(message: Message) -> None:
    with st.chat_message("assistant"):
        st.markdown(message["content"])
        render_feedback(message["id"])


def respond(
    prompt: str, history_before: list[Message], attachments: list[Attachment]
) -> Message:
    message_id = new_id()
    history_payload = [
        {"role": message["role"], "content": message["content"]}
        for message in history_before
    ]
    files = [(attachment["name"], attachment["data"]) for attachment in attachments]
    with st.chat_message("assistant"):
        answer = st.write_stream(
            stream_reply(prompt, history_payload, files),
            cursor=CURSOR,
        )
        render_feedback(message_id)
    return {"id": message_id, "role": "assistant", "content": answer}


with st.sidebar:
    st.button(
        "New chat",
        icon=":material/edit_square:",
        width="stretch",
        on_click=new_chat,
    )
    recent = [
        (recent_id, chat)
        for recent_id, chat in reversed(chats().items())
        if chat
    ]
    if recent:
        with st.container(gap="xsmall"):
            st.caption("Recent conversations")
            with st.container(gap=None):
                for recent_id, chat in recent:
                    label = chat_title(chat)
                    st.button(
                        f"**{label}**" if recent_id == chat_id() else label,
                        type="tertiary",
                        wrap=False,
                        key=f"chat_{recent_id}",
                        on_click=open_chat,
                        args=(recent_id,),
                    )

st.title("Support assistant")
st.caption(
    "Ask about a customer issue, and attach a log file or screenshot if it helps."
)

submission = st.chat_input(
    "Ask a question or attach a log or screenshot",
    accept_file="multiple",
    file_type=["log", "txt", "png", "jpg", "jpeg"],
    submit_mode="stop",
)

history = messages()
latest = history[-1] if history else None
retrying = (
    bool(st.session_state.pop("retry", False))
    and latest is not None
    and latest["role"] == "user"
)

new_submission = submission is not None
prompt: str | None = None
attachments: list[Attachment] = []
if new_submission:
    prompt = submission.text
    attachments = [
        {
            "name": file.name,
            "data": file.getvalue(),
            "type": file.type,
        }
        for file in submission.files
    ]
elif retrying and latest is not None:
    prompt = latest["content"]
    attachments = latest.get("attachments", [])

for message in history:
    if message["role"] == "user":
        render_user(message)
    else:
        render_assistant(message)

if (
    latest is not None
    and latest["role"] == "user"
    and prompt is None
    and not new_submission
):
    with st.chat_message("assistant"):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.caption("This response was interrupted.")
            st.button(
                "Try again",
                icon=":material/refresh:",
                type="tertiary",
                on_click=retry,
            )

if prompt is not None:
    # Reverse-sidebar listing puts the most recently active chat first.
    chats()[chat_id()] = chats().pop(chat_id())
    if new_submission:
        history_before = list(history)
        user_message: Message = {
            "id": new_id(),
            "role": "user",
            "content": prompt,
            "attachments": attachments,
        }
        history.append(user_message)
        render_user(user_message)
    else:
        # A retried question is already the last message in history.
        history_before = history[:-1]
    history.append(respond(prompt, history_before, attachments))
    st.rerun()
