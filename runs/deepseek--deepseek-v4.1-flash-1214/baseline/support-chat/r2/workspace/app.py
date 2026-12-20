"""Support chat assistant with streaming replies, attachments, history, and feedback."""

from __future__ import annotations

import uuid
from typing import Any

import streamlit as st
from streamlit.typing import ChatInputValue

from assistant import stream_reply

st.set_page_config(
    page_title="Support assistant",
    page_icon=":material/support_agent:",
    layout="centered",
)

CURSOR = ":primary[▍]"
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")

Message = dict[str, Any]
Attachment = dict[str, Any]


def new_id() -> str:
    return uuid.uuid4().hex


def chats() -> dict[str, list[Message]]:
    """Every conversation in this session by ID, least recently active first."""
    conversations: dict[str, list[Message]] = st.session_state.setdefault("chats", {})
    return conversations


def chat_id() -> str:
    """The ID of the currently open conversation."""
    open_id: str = st.session_state.setdefault("chat_id", new_id())
    return open_id


def messages() -> list[Message]:
    """The messages in the currently open conversation."""
    return chats().setdefault(chat_id(), [])


def feedback_records() -> dict[str, dict[str, Any]]:
    """Collected reply ratings, keyed by message ID."""
    records: dict[str, dict[str, Any]] = st.session_state.setdefault("feedback", {})
    return records


def new_chat() -> None:
    if messages():
        st.session_state.chat_id = new_id()


def open_chat(target_id: str) -> None:
    st.session_state.chat_id = target_id


def record_feedback(target_chat_id: str, message_id: str) -> None:
    rating = st.session_state.get(f"feedback_{message_id}")
    records = feedback_records()
    if rating is None:
        records.pop(message_id, None)
    else:
        records[message_id] = {
            "chat_id": target_chat_id,
            "message_id": message_id,
            "rating": "thumbs_up" if rating == 1 else "thumbs_down",
            "value": rating,
        }
    st.toast("Thanks for the feedback.", icon=":material/thumb_up:")


def chat_title(history: list[Message]) -> str:
    if not history:
        return "New conversation"
    first = history[0]
    title = " ".join(str(first.get("content", "")).split())
    if not title:
        attachments = first.get("attachments", [])
        if attachments:
            title = attachments[0]["name"]
    return (title or "Untitled conversation")[:48]


def to_attachments(files: list[Any]) -> list[Attachment]:
    return [
        {
            "name": file.name,
            "type": getattr(file, "type", "") or "",
            "content": file.getvalue(),
        }
        for file in files
    ]


def is_image(attachment: Attachment) -> bool:
    return attachment.get("type", "").startswith("image/") or attachment[
        "name"
    ].lower().endswith(IMAGE_EXTENSIONS)


def render_attachments(message: Message) -> None:
    message_id = message["id"]
    for index, attachment in enumerate(message.get("attachments", [])):
        name = attachment["name"]
        content = attachment["content"]
        if is_image(attachment):
            st.image(
                content,
                caption=name,
                alt=f"Attached screenshot: {name}",
                width="content",
            )
        else:
            with st.expander(f"Attached file: {name}", expanded=False):
                st.download_button(
                    "Download file",
                    data=content,
                    file_name=name,
                    mime=attachment.get("type") or "application/octet-stream",
                    key=f"download_{message_id}_{index}",
                    on_click="ignore",
                    icon=":material/download:",
                )


def render_user_message(message: Message) -> None:
    with st.chat_message("user"):
        if message.get("content"):
            st.markdown(message["content"])
        if message.get("attachments"):
            render_attachments(message)


def render_assistant_message(message: Message) -> None:
    with st.chat_message("assistant"):
        st.markdown(message["content"])
        st.feedback(
            "thumbs",
            key=f"feedback_{message['id']}",
            persist_state="session",
            on_change=record_feedback,
            args=(chat_id(), message["id"]),
        )


with st.sidebar:
    st.button(
        "New conversation",
        icon=":material/edit_square:",
        width="stretch",
        key="new_conversation",
        on_click=new_chat,
    )
    recent = [
        (recent_id, conversation)
        for recent_id, conversation in reversed(chats().items())
        if conversation
    ]
    if recent:
        st.caption("Recent conversations")
        with st.container(gap=None):
            for recent_id, conversation in recent:
                title = chat_title(conversation)
                st.button(
                    f"**{title}**" if recent_id == chat_id() else title,
                    type="tertiary",
                    wrap=False,
                    key=f"chat_{recent_id}",
                    on_click=open_chat,
                    args=(recent_id,),
                )

st.title("Support assistant")
st.caption("Ask about a customer issue. Attach a log file or a screenshot if it helps.")

history = messages()
for message in history:
    if message["role"] == "user":
        render_user_message(message)
    else:
        render_assistant_message(message)

submission = st.chat_input(
    "Ask about a customer issue",
    key="chat_input",
    accept_file="multiple",
    file_type=["log", "txt", "image"],
    submit_mode="disable",
)
if isinstance(submission, ChatInputValue):
    text = submission.text.strip()
    files = submission.files or []
    if text or files:
        attachments = to_attachments(files)
        earlier_messages = [
            {"role": message["role"], "content": message["content"]}
            for message in history
        ]

        # Move the active conversation to the end so the sidebar lists it first.
        all_chats = chats()
        all_chats[chat_id()] = all_chats.pop(chat_id())

        user_message: Message = {
            "role": "user",
            "id": new_id(),
            "content": text,
            "attachments": attachments,
        }
        history.append(user_message)
        render_user_message(user_message)

        assistant_id = new_id()
        with st.chat_message("assistant"):
            stream = stream_reply(
                text,
                history=earlier_messages,
                attachments=[
                    (attachment["name"], attachment["content"])
                    for attachment in attachments
                ],
            )
            raw_answer = st.write_stream(stream, cursor=CURSOR)
        answer = (
            raw_answer
            if isinstance(raw_answer, str)
            else "".join(str(chunk) for chunk in raw_answer)
        )
        history.append(
            {
                "role": "assistant",
                "id": assistant_id,
                "content": answer,
            }
        )
        st.rerun()
