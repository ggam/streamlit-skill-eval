"""Support Assistant: a chat app for the support team.

- The conversation stays on screen: every message is stored in Session
  State and redrawn on each rerun.
- Each reply comes from ``assistant.stream_reply``, which receives the
  conversation so far plus any attached files, and is streamed word by
  word with ``st.write_stream``.
- Agents can attach log files or screenshots to a question via
  ``st.chat_input(accept_file=...)``.
- The sidebar starts a new conversation and reopens earlier ones.
- Every reply can be rated with thumbs. Ratings are collected in
  ``st.session_state["feedback"]`` (message ID -> rating); persist them
  to a backend where feedback should be stored long term.
"""

from __future__ import annotations

import uuid
from typing import Any

import streamlit as st

from assistant import stream_reply

st.set_page_config(
    page_title="Support Assistant",
    page_icon=":material/support_agent:",
    layout="centered",
)

CURSOR = ":primary[▍]"
IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif", "bmp"}
FILE_TYPES = ["log", "txt", "png", "jpg", "jpeg", "webp", "gif", "bmp"]

Attachment = dict[str, Any]
Message = dict[str, Any]


def new_id() -> str:
    return uuid.uuid4().hex[:8]


def chats() -> dict[str, list[Message]]:
    """Every conversation in the session by ID, least recently active first."""
    conversations: dict[str, list[Message]] = st.session_state.setdefault("chats", {})
    return conversations


def chat_id() -> str:
    """The ID of the open conversation."""
    open_id: str = st.session_state.setdefault("chat_id", new_id())
    return open_id


def messages() -> list[Message]:
    """The open conversation."""
    return chats().setdefault(chat_id(), [])


def chat_title(history: list[Message]) -> str:
    """The first question of a conversation, as its sidebar label."""
    for msg in history:
        if msg["role"] == "user" and msg["content"].strip():
            return msg["content"].strip()[:48]
    return "New conversation"


def new_chat() -> None:
    if messages():
        st.session_state.chat_id = new_id()


def open_chat(target: str) -> None:
    st.session_state.chat_id = target


def retry() -> None:
    st.session_state.retry = True


def record_feedback(message_id: str) -> None:
    """Collect the latest rating of a reply so feedback can be reviewed."""
    feedback: dict[str, int] = st.session_state.setdefault("feedback", {})
    rating = st.session_state.get(f"feedback_{message_id}")
    if rating is None:
        feedback.pop(message_id, None)
    else:
        feedback[message_id] = rating
        st.toast("Thanks for the feedback.", icon=":material/feedback:")


def is_image(name: str) -> bool:
    return "." in name and name.rsplit(".", 1)[-1].lower() in IMAGE_EXTENSIONS


def render_attachments(attachments: list[Attachment]) -> None:
    for attachment in attachments:
        if attachment["is_image"]:
            st.image(attachment["content"], alt=attachment["name"])
        else:
            with st.expander(
                f"{attachment['name']} ({len(attachment['content'])} bytes)"
            ):
                st.text(attachment["content"].decode("utf-8", errors="replace"))


def render_feedback(message_id: str) -> None:
    st.feedback(
        "thumbs",
        key=f"feedback_{message_id}",
        persist_state="session",
        on_change=record_feedback,
        args=(message_id,),
    )


def render_user(message: Message) -> None:
    with st.chat_message("user"):
        if message["content"]:
            st.markdown(message["content"])
        render_attachments(message.get("attachments", []))


with st.sidebar:
    st.button(
        "New chat", icon=":material/edit_square:", width="stretch", on_click=new_chat
    )
    recent = [(cid, chat) for cid, chat in reversed(chats().items()) if chat]
    if recent:
        st.caption("Recent")
        with st.container(gap=None):
            for cid, chat in recent:
                label = chat_title(chat)
                st.button(
                    f"**{label}**" if cid == chat_id() else label,
                    type="tertiary",
                    wrap=False,
                    key=f"chat_{cid}",
                    on_click=open_chat,
                    args=(cid,),
                )

submission = st.chat_input(
    "Describe the issue — attach a log or a screenshot if you have one",
    accept_file="multiple",
    file_type=FILE_TYPES,
    submit_mode="stop",
)

history = messages()
latest = history[-1] if history else None

# The message to answer: a fresh submission, or a retry of the question a
# stopped run left unanswered.
pending: Message | None = None
prior: list[dict[str, str]] = []
if (
    latest is not None
    and latest["role"] == "user"
    and st.session_state.pop("retry", False)
):
    pending = latest
    prior = [{"role": m["role"], "content": m["content"]} for m in history[:-1]]
elif submission is not None:
    text = (submission.text or "").strip()
    attachments: list[Attachment] = [
        {"name": f.name, "content": f.getvalue(), "is_image": is_image(f.name)}
        for f in submission.files or ()
    ]
    if text or attachments:
        pending = {"role": "user", "content": text, "attachments": attachments}
        prior = [{"role": m["role"], "content": m["content"]} for m in history]

if not history and pending is None:
    st.space("large")
    with st.container(horizontal_alignment="center", gap="small"):
        st.title("Support Assistant", anchor=False, text_alignment="center")
        st.markdown(
            ":gray[Ask about a customer issue. The assistant sees the "
            "conversation so far and any files you attach.]",
            text_alignment="center",
        )
else:
    if history:
        st.markdown(f"**{chat_title(history)}**")

    for msg in history:
        if msg["role"] == "user":
            render_user(msg)
        else:
            with st.chat_message("assistant"):
                st.markdown(msg["content"])
                render_feedback(msg["id"])

    if latest is not None and latest["role"] == "user" and pending is None:
        with st.chat_message("assistant"):
            with st.container(horizontal=True, vertical_alignment="center"):
                st.caption("This response was interrupted.")
                st.button(
                    "Try again",
                    icon=":material/refresh:",
                    type="tertiary",
                    on_click=retry,
                )

if pending is not None:
    # Recent lists chats in reverse, so moving this one to the end lists it first
    chats()[chat_id()] = chats().pop(chat_id())
    if latest is not pending:
        history.append(pending)
        render_user(pending)

    reply_id = new_id()
    with st.chat_message("assistant"):
        try:
            answer = st.write_stream(
                stream_reply(
                    pending["content"],
                    prior,
                    [(a["name"], a["content"]) for a in pending["attachments"]],
                ),
                cursor=CURSOR,
            )
        except Exception:
            st.error("The assistant could not answer. Please try again.")
            answer = None
    if answer is not None:
        history.append({"id": reply_id, "role": "assistant", "content": answer})
        st.rerun()