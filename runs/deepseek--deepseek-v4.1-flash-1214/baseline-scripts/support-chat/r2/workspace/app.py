import uuid
from typing import TypedDict

import streamlit as st
from assistant import stream_reply

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp")


class Attachment(TypedDict):
    id: str
    name: str
    type: str
    data: bytes

st.set_page_config(page_title="Support assistant")

# Keep each conversation's messages in Session State, keyed by a stable chat ID.
if "chats" not in st.session_state:
    st.session_state.chats = {}
if "chat_id" not in st.session_state:
    st.session_state.chat_id = uuid.uuid4().hex
if "feedback" not in st.session_state:
    st.session_state.feedback = {}


def open_chat(chat_id: str) -> None:
    st.session_state.chat_id = chat_id


def new_chat() -> None:
    if st.session_state.chats.get(st.session_state.chat_id):
        st.session_state.chat_id = uuid.uuid4().hex


def save_feedback(message_id: str) -> None:
    rating = st.session_state.get(f"feedback_{message_id}")
    if rating is None:
        st.session_state.feedback.pop(message_id, None)
    else:
        st.session_state.feedback[message_id] = rating

    for chat in st.session_state.chats.values():
        for message in chat:
            if message.get("id") == message_id:
                message["rating"] = rating
                return


def render_attachments(attachments: list[Attachment]) -> None:
    for attachment in attachments:
        name = attachment["name"]
        data = attachment["data"]
        content_type = attachment.get("type", "")
        is_image = content_type.startswith("image/") or name.lower().endswith(
            IMAGE_EXTENSIONS
        )
        if is_image:
            st.image(
                data,
                caption=name,
                width="content",
                alt=f"Attached screenshot: {name}",
            )
        else:
            with st.expander(f"Attached file: {name}"):
                st.code(
                    data.decode("utf-8", errors="replace"),
                    language="text",
                    wrap_lines=True,
                )


chats = st.session_state.chats
open_id = st.session_state.chat_id
messages = chats.setdefault(open_id, [])

with st.sidebar:
    st.button(
        "New chat",
        icon=":material/edit_square:",
        width="stretch",
        on_click=new_chat,
    )
    st.caption("Recent")
    with st.container(gap=None):
        for chat_id, chat in reversed(list(chats.items())):
            if not chat:
                continue
            first = chat[0]
            label = first.get("content", "").strip()
            if not label and first.get("attachments"):
                label = first["attachments"][0]["name"]
            label = label or "Untitled conversation"
            label = label[:48] + ("…" if len(label) > 48 else "")
            st.button(
                f"**{label}**" if chat_id == open_id else label,
                type="tertiary",
                wrap=False,
                key=f"chat_{chat_id}",
                on_click=open_chat,
                args=(chat_id,),
            )

st.title("Support assistant")
st.caption("Ask about a customer issue, or attach a log file or screenshot.")

for message in messages:
    with st.chat_message(message["role"]):
        if message.get("content"):
            st.markdown(message["content"])
        render_attachments(message.get("attachments", []))
        if message["role"] == "assistant":
            message_id = message["id"]
            st.feedback(
                "thumbs",
                key=f"feedback_{message_id}",
                default=st.session_state.feedback.get(
                    message_id, message.get("rating")
                ),
                on_change=save_feedback,
                args=(message_id,),
                persist_state="session",
            )

submission = st.chat_input(
    "Ask a question or attach a log file or screenshot",
    accept_file="multiple",
    file_type=["log", "txt", "png", "jpg", "jpeg"],
)

if submission:
    text = (submission.text or "").strip()
    attachments: list[Attachment] = [
        {
            "id": uuid.uuid4().hex,
            "name": file.name,
            "type": getattr(file, "type", "") or "",
            "data": file.getvalue(),
        }
        for file in (submission.files or [])
    ]

    if text or attachments:
        if not text:
            text = "Please review the attached file(s)."

        # Pass only the earlier messages in this conversation to the model.
        history = [
            {"role": message["role"], "content": message["content"]}
            for message in messages
        ]

        messages.append(
            {
                "id": uuid.uuid4().hex,
                "role": "user",
                "content": text,
                "attachments": attachments,
            }
        )
        # Move the active chat to the end so it is listed first in Recent.
        chats[open_id] = chats.pop(open_id)

        with st.chat_message("user"):
            st.markdown(text)
            render_attachments(attachments)

        reply_attachments: list[tuple[str, bytes]] = [
            (attachment["name"], attachment["data"]) for attachment in attachments
        ]

        with st.chat_message("assistant"):
            response = st.write_stream(
                stream_reply(
                    text,
                    history=history,
                    attachments=reply_attachments,
                )
            )

        messages.append(
            {
                "id": uuid.uuid4().hex,
                "role": "assistant",
                "content": response,
            }
        )
        chats[open_id] = chats.pop(open_id)
        st.rerun()
