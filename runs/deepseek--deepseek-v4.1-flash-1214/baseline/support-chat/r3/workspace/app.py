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
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg")
Message = dict[str, Any]


def new_id() -> str:
    return uuid.uuid4().hex


def chats() -> dict[str, list[Message]]:
    """Every conversation in this session, least recently active first."""
    return st.session_state.setdefault("chats", {})


def chat_id() -> str:
    """The ID of the conversation currently open."""
    return st.session_state.setdefault("chat_id", new_id())


def messages() -> list[Message]:
    """The messages in the open conversation."""
    return chats().setdefault(chat_id(), [])


def chat_title(history: list[Message]) -> str:
    first = history[0]
    title = first["content"].strip()
    if not title and first.get("attachments"):
        title = ", ".join(attachment["name"] for attachment in first["attachments"])
    return (title or "New conversation")[:48]


def new_chat() -> None:
    if messages():
        st.session_state.chat_id = new_id()


def open_chat(target: str) -> None:
    st.session_state.chat_id = target


def record_feedback(message_id: str) -> None:
    rating = st.session_state.get(f"feedback_{message_id}")
    feedback = st.session_state.setdefault("feedback", {})
    if rating is None:
        feedback.pop(message_id, None)
    else:
        feedback[message_id] = {
            "chat_id": chat_id(),
            "message_id": message_id,
            "rating": rating,
        }
        st.toast("Thanks for the feedback.", icon=":material/thumb_up:")


def is_image(attachment: dict[str, Any]) -> bool:
    return attachment.get("type", "").startswith("image/") or attachment[
        "name"
    ].lower().endswith(IMAGE_SUFFIXES)


def render_attachments(attachments: list[dict[str, Any]]) -> None:
    for attachment in attachments:
        name = attachment["name"]
        data = attachment["data"]
        if is_image(attachment):
            try:
                st.image(
                    data,
                    caption=name,
                    width=320,
                    alt=f"Screenshot attached to the question: {name}",
                )
            except (OSError, ValueError):
                st.warning(f"Could not preview {name} as an image.")
        else:
            with st.expander(f"Attached log: {name}"):
                text = data.decode("utf-8", errors="replace")
                if len(text) > 5000:
                    st.code(text[:5000], language=None)
                    st.caption(
                        f"Showing the first 5,000 of {len(text):,} characters."
                    )
                else:
                    st.code(text, language=None)


def render_user(message: Message) -> None:
    with st.chat_message("user"):
        if message["content"]:
            st.markdown(message["content"])
        if message.get("attachments"):
            render_attachments(message["attachments"])


def render_assistant(message: Message) -> None:
    with st.chat_message("assistant"):
        st.markdown(message["content"])
        st.feedback(
            "thumbs",
            key=f"feedback_{message['id']}",
            persist_state="session",
            on_change=record_feedback,
            args=(message["id"],),
        )


def get_attachments(submission: Any) -> list[dict[str, Any]]:
    attachments = []
    for uploaded in getattr(submission, "files", None) or ():
        attachments.append(
            {
                "name": uploaded.name,
                "type": getattr(uploaded, "type", "") or "",
                "data": uploaded.getvalue(),
            }
        )
    return attachments


def respond(
    message_text: str,
    prior_history: list[dict[str, str]],
    attachments: list[dict[str, Any]],
) -> Message:
    message_id = new_id()
    with st.chat_message("assistant"):
        answer = st.write_stream(
            stream_reply(
                message_text,
                history=prior_history,
                attachments=[
                    (attachment["name"], attachment["data"])
                    for attachment in attachments
                ],
            ),
            cursor=CURSOR,
        )
        st.feedback(
            "thumbs",
            key=f"feedback_{message_id}",
            persist_state="session",
            on_change=record_feedback,
            args=(message_id,),
        )
    return {"role": "assistant", "id": message_id, "content": answer}


with st.sidebar:
    st.button(
        "New chat",
        icon=":material/edit_square:",
        width="stretch",
        on_click=new_chat,
    )
    recent = [
        (recent_id, chat) for recent_id, chat in reversed(chats().items()) if chat
    ]
    if recent:
        st.caption("Recent")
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
st.caption("Ask about a customer issue, or attach a log file or screenshot.")

history = messages()
for message in history:
    if message["role"] == "user":
        render_user(message)
    else:
        render_assistant(message)

submission = st.chat_input(
    "Ask a question and attach logs or screenshots",
    accept_file="multiple",
    file_type=["log", "txt", "png", "jpg", "jpeg"],
    submit_mode="disable",
)

if submission:
    if isinstance(submission, str):
        text = submission.strip()
        attachments: list[dict[str, Any]] = []
    else:
        text = (submission.text or "").strip()
        attachments = get_attachments(submission)

    if text or attachments:
        if not text:
            text = (
                "Please see the attached file."
                if len(attachments) == 1
                else "Please see the attached files."
            )

        # Include only the earlier turns in the history sent to the model.
        prior_history = [
            {"role": message["role"], "content": message["content"]}
            for message in history
        ]

        # Keep the sidebar ordered with the most recently active chat first.
        chats()[chat_id()] = chats().pop(chat_id())

        user_message: Message = {
            "role": "user",
            "id": new_id(),
            "content": text,
            "attachments": attachments,
        }
        history.append(user_message)
        render_user(user_message)

        history.append(respond(text, prior_history, attachments))
        st.rerun()
