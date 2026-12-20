"""Support chat assistant with streaming replies, attachments, history, and feedback."""

from __future__ import annotations

import uuid
from typing import TypedDict

import streamlit as st

from assistant import stream_reply

st.set_page_config(
    page_title="Support Assistant",
    page_icon=":material/support_agent:",
    layout="centered",
)

CURSOR = ":primary[▍]"
ACCEPTED_FILE_TYPES = ["log", "txt", "png", "jpg", "jpeg"]
IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

class Attachment(TypedDict):
    name: str
    data: bytes
    type: str


class Message(TypedDict, total=False):
    id: str
    role: str
    content: str
    attachments: list[Attachment]
    feedback: int | None


def new_id() -> str:
    return uuid.uuid4().hex


def chats() -> dict[str, list[Message]]:
    """All conversations in this session by ID, oldest first."""
    return st.session_state.setdefault("chats", {})


def current_chat_id() -> str:
    """The ID of the conversation currently open."""
    if "chat_id" not in st.session_state:
        st.session_state.chat_id = new_id()
    return st.session_state.chat_id


def messages() -> list[Message]:
    """The messages in the open conversation."""
    return chats().setdefault(current_chat_id(), [])


def chat_title(history: list[Message]) -> str:
    """A short title from the first user message in a conversation."""
    for message in history:
        if message["role"] == "user":
            if content := message.get("content", "").strip():
                return content[:48]
            attachments = message.get("attachments", [])
            if attachments:
                return attachments[0]["name"][:48]
    return "New conversation"


def start_new_chat() -> None:
    if messages():
        st.session_state.chat_id = new_id()


def open_chat(chat_id: str) -> None:
    st.session_state.chat_id = chat_id


def record_feedback(message_id: str) -> None:
    """Store the rating on the reply and in the session's feedback log."""
    rating: int | None = st.session_state.get(f"feedback_{message_id}")
    st.session_state.setdefault("feedback", {})[message_id] = rating
    for history in chats().values():
        for message in history:
            if message.get("id") == message_id:
                message["feedback"] = rating
    if rating is not None:
        st.toast("Thanks for the feedback.", icon=":material/thumb_up:")


def render_attachments(attachments: list[Attachment]) -> None:
    for attachment in attachments:
        name = attachment["name"]
        data = attachment["data"]
        extension = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        mime_type = attachment.get("type", "")
        if mime_type.startswith("image/") or extension in IMAGE_EXTENSIONS:
            st.image(data, caption=name, alt=f"Attached screenshot: {name}")
        else:
            with st.expander(f"Attached file: {name}"):
                text = data.decode("utf-8", errors="replace")
                st.code(text or "(empty file)", language=None)


def render_user_message(message: Message) -> None:
    with st.chat_message("user"):
        if message.get("content"):
            st.markdown(message["content"])
        if attachments := message.get("attachments"):
            render_attachments(attachments)


def render_assistant_message(message: Message) -> None:
    with st.chat_message("assistant"):
        st.markdown(message["content"])
        st.feedback(
            "thumbs",
            key=f"feedback_{message['id']}",
            persist_state="session",
            on_change=record_feedback,
            args=(message["id"],),
        )


with st.sidebar:
    st.button(
        "New chat",
        icon=":material/edit_square:",
        width="stretch",
        on_click=start_new_chat,
    )
    recent = [
        (chat_id, history)
        for chat_id, history in reversed(chats().items())
        if history
    ]
    if recent:
        st.caption("Recent conversations")
        with st.container(gap=None):
            for chat_id, history in recent:
                title = chat_title(history)
                st.button(
                    f"**{title}**" if chat_id == current_chat_id() else title,
                    type="tertiary",
                    wrap=False,
                    key=f"chat_{chat_id}",
                    on_click=open_chat,
                    args=(chat_id,),
                )

st.title("Support Assistant", anchor=False)

history = messages()

if not history:
    st.caption("Ask the assistant about a customer issue, with a log or screenshot if useful.")
else:
    for message in history:
        if message["role"] == "user":
            render_user_message(message)
        else:
            render_assistant_message(message)

submission = st.chat_input(
    "Ask about a customer issue…",
    accept_file=True,
    file_type=ACCEPTED_FILE_TYPES,
    submit_mode="disable",
)

if submission is not None:
    text = submission.text.strip()
    files = submission.files
    if text or files:
        attachments: list[Attachment] = [
            {
                "name": uploaded_file.name,
                "data": uploaded_file.getvalue(),
                "type": uploaded_file.type or "",
            }
            for uploaded_file in files
        ]

        # The model receives the conversation before this new question.
        earlier_messages = [
            {"role": message["role"], "content": message["content"]}
            for message in history
        ]

        # Move the active conversation to the end so it appears first in Recent.
        active_id = current_chat_id()
        chats()[active_id] = chats().pop(active_id)
        history = chats()[active_id]

        history.append(
            {
                "id": new_id(),
                "role": "user",
                "content": text,
                "attachments": attachments,
            }
        )
        render_user_message(history[-1])

        with st.chat_message("assistant"):
            attachment_payload: list[tuple[str, bytes]] = [
                (attachment["name"], attachment["data"])
                for attachment in attachments
            ]
            reply = st.write_stream(
                stream_reply(
                    text,
                    history=earlier_messages,
                    attachments=attachment_payload,
                ),
                cursor=CURSOR,
            )
        if not isinstance(reply, str):
            reply = "".join(str(part) for part in reply)

        history.append(
            {
                "id": new_id(),
                "role": "assistant",
                "content": reply,
                "feedback": None,
            }
        )
        st.rerun()
