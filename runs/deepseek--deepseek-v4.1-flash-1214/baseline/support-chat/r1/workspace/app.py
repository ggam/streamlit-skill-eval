from __future__ import annotations

import io
import uuid
from pathlib import PurePath
from typing import TypedDict

import streamlit as st
from assistant import stream_reply

st.set_page_config(page_title="Support assistant")

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
ATTACHMENT_TYPES = ["log", "txt", "png", "jpg", "jpeg", "gif", "webp", "bmp"]


class Attachment(TypedDict):
    id: str
    name: str
    type: str
    data: bytes


if "chats" not in st.session_state:
    st.session_state.chats = {}
if "chat_id" not in st.session_state:
    st.session_state.chat_id = uuid.uuid4().hex
if "feedback" not in st.session_state:
    st.session_state.feedback = {}

st.session_state.chats.setdefault(st.session_state.chat_id, [])


def new_chat() -> None:
    """Start a fresh conversation, keeping the current one in the sidebar."""
    chats = st.session_state.chats
    if chats.get(st.session_state.chat_id):
        chat_id = uuid.uuid4().hex
        chats[chat_id] = []
        st.session_state.chat_id = chat_id


def open_chat(chat_id: str) -> None:
    st.session_state.chat_id = chat_id


def save_feedback(chat_id: str, message_id: str) -> None:
    """Record the rating for a reply so it survives chat navigation."""
    rating = st.session_state.get(f"feedback_{message_id}")
    st.session_state.feedback[message_id] = {
        "chat_id": chat_id,
        "message_id": message_id,
        "rating": rating,
    }
    for message in st.session_state.chats.get(chat_id, []):
        if message["id"] == message_id:
            message["feedback"] = rating
            break


def chat_title(messages: list[dict]) -> str:
    for message in messages:
        if message["role"] != "user":
            continue
        text = message.get("content", "").strip()
        if text:
            return text[:48] + ("…" if len(text) > 48 else "")
        attachments = message.get("attachments") or []
        if attachments:
            return attachments[0]["name"][:48]
    return "New conversation"


def render_attachments(attachments: list[Attachment]) -> None:
    for attachment in attachments:
        name = attachment["name"]
        mime = attachment.get("type", "")
        data = attachment["data"]
        suffix = PurePath(name).suffix.lower()

        if mime.startswith("image/") or suffix in IMAGE_EXTENSIONS:
            try:
                st.image(
                    io.BytesIO(data),
                    caption=name,
                    alt=f"Attached screenshot: {name}",
                    width="stretch",
                )
            except Exception:
                with st.expander(f"Attached image: {name}"):
                    st.warning("This image could not be previewed.")
                    st.download_button(
                        f"Download {name}",
                        data=data,
                        file_name=name,
                        mime=mime or "application/octet-stream",
                        key=f"download_{attachment['id']}",
                    )
            continue

        with st.expander(f"Attached file: {name}"):
            text = data.decode("utf-8", errors="replace")
            preview_limit = 10_000
            if len(text) > preview_limit:
                text = text[:preview_limit] + "\n… (preview truncated)"
            st.code(text, language=None)
            st.download_button(
                f"Download {name}",
                data=data,
                file_name=name,
                mime=mime or "application/octet-stream",
                key=f"download_{attachment['id']}",
            )


chats = st.session_state.chats
chat_id = st.session_state.chat_id
messages = chats.setdefault(chat_id, [])

with st.sidebar:
    st.button(
        "New conversation",
        icon=":material/edit_square:",
        width="stretch",
        on_click=new_chat,
    )
    st.caption("Recent conversations")
    with st.container(gap=None):
        for listed_chat_id, listed_messages in reversed(list(chats.items())):
            if not listed_messages:
                continue
            title = chat_title(listed_messages)
            label = f"**{title}**" if listed_chat_id == chat_id else title
            st.button(
                label,
                type="tertiary",
                wrap=False,
                key=f"chat_{listed_chat_id}",
                on_click=open_chat,
                args=(listed_chat_id,),
            )

st.title("Support assistant")
st.caption("Ask about a customer issue, or attach a log file or screenshot.")

for message in messages:
    with st.chat_message(message["role"]):
        if message.get("content"):
            st.markdown(message["content"])
        if message.get("attachments"):
            render_attachments(message["attachments"])
        if message["role"] == "assistant":
            st.feedback(
                "thumbs",
                key=f"feedback_{message['id']}",
                default=message.get("feedback"),
                persist_state="session",
                on_change=save_feedback,
                args=(chat_id, message["id"]),
            )

submission = st.chat_input(
    "Ask a question, or attach a log file or screenshot",
    accept_file="multiple",
    file_type=ATTACHMENT_TYPES,
    submit_mode="disable",
)

if submission:
    message_text = submission.text.strip()
    uploaded_files = submission.files if "files" in submission else []
    attachments: list[Attachment] = [
        {
            "id": uuid.uuid4().hex,
            "name": uploaded_file.name,
            "type": uploaded_file.type or "",
            "data": uploaded_file.getvalue(),
        }
        for uploaded_file in uploaded_files
    ]

    if message_text or attachments:
        # The assistant receives the conversation before this new message.
        history = [
            {"role": item["role"], "content": item["content"]}
            for item in messages
        ]

        messages.append(
            {
                "id": uuid.uuid4().hex,
                "role": "user",
                "content": message_text,
                "attachments": attachments,
            }
        )
        # Move the active conversation to the most-recent position.
        chats[chat_id] = chats.pop(chat_id)

        with st.chat_message("user"):
            if message_text:
                st.markdown(message_text)
            if attachments:
                render_attachments(attachments)

        with st.chat_message("assistant"):
            reply = st.write_stream(
                stream_reply(
                    message_text,
                    history=history,
                    attachments=[
                        (attachment["name"], attachment["data"])
                        for attachment in attachments
                    ],
                )
            )
            reply_text = (
                reply if isinstance(reply, str) else "".join(map(str, reply))
            )

        messages.append(
            {
                "id": uuid.uuid4().hex,
                "role": "assistant",
                "content": reply_text,
            }
        )
        st.rerun()
