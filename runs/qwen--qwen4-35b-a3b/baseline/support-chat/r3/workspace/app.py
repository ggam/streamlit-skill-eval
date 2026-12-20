import uuid

import streamlit as st

from assistant import stream_reply

st.set_page_config(page_title="Support Assistant")

IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp"}
FILE_TYPES = ["txt", "log", "csv", "png", "jpg", "jpeg"]

# --- Session state: conversations live here, keyed by chat id ---

chats = st.session_state.setdefault("chats", {})
chat_id = st.session_state.setdefault("chat_id", uuid.uuid4().hex)
messages = chats.setdefault(chat_id, [])
feedback = st.session_state.setdefault("feedback", {})


def open_chat(chat_id: str) -> None:
    st.session_state.chat_id = chat_id


def new_chat() -> None:
    if chats[st.session_state.chat_id]:  # An empty chat stays open
        st.session_state.chat_id = uuid.uuid4().hex


def record_feedback(msg_id: str) -> None:
    """Store the rating for an assistant reply so feedback can be collected."""
    feedback[msg_id] = st.session_state[f"feedback_{msg_id}"]


# --- Sidebar: start a new conversation or switch to an earlier one ---

with st.sidebar:
    st.button(
        "New chat",
        icon=":material/edit_square:",
        width="stretch",
        on_click=new_chat,
    )
    st.caption("Recent")
    with st.container(gap=None):
        for cid, chat in reversed(chats.items()):
            if not chat:
                continue
            label = next(m["content"] for m in chat if m["role"] == "user")[:48]
            st.button(
                f"**{label}**" if cid == chat_id else label,
                type="tertiary",
                wrap=False,
                key=f"chat_{cid}",
                on_click=open_chat,
                args=(cid,),
            )


def draw_attachments(attachments) -> None:
    for att in attachments:
        if att["is_image"]:
            st.image(att["content"], alt=f"Attached screenshot: {att['name']}")
        else:
            st.caption(f":material/description: {att['name']}")


# --- Chat history ---

st.title("🤖 Support Assistant")
st.caption("Ask about a customer issue. Attach a log file or a screenshot for context.")

for msg in messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if attachments := msg.get("attachments"):
            draw_attachments(attachments)
        if msg["role"] == "assistant":
            st.feedback(
                "thumbs",
                key=f"feedback_{msg['id']}",
                persist_state="session",
                on_change=record_feedback,
                args=(msg["id"],),
            )

# --- New message ---

submission = st.chat_input(
    "Ask about a customer issue",
    accept_file="multiple",
    file_type=FILE_TYPES,
)

if submission and submission.text.strip():
    prompt = submission.text.strip()
    files = submission.files or []
    attachments = [(f.name, f.getvalue()) for f in files]
    chat = chats[chat_id]
    chat.append(
        {
            "id": uuid.uuid4().hex,
            "role": "user",
            "content": prompt,
            "attachments": [
                {
                    "name": f.name,
                    "content": f.getvalue(),
                    "is_image": f.type in IMAGE_TYPES,
                }
                for f in files
            ],
        }
    )
    history = [
        {"role": m["role"], "content": m["content"]} for m in chat[:-1]
    ]

    with st.chat_message("user"):
        st.markdown(prompt)
        draw_attachments(chat[-1]["attachments"])

    with st.chat_message("assistant"):
        reply = st.write_stream(stream_reply(prompt, history, attachments))

    chat.append({"id": uuid.uuid4().hex, "role": "assistant", "content": reply})
    chats[chat_id] = chats.pop(chat_id)  # Move to the top of Recent
    st.rerun()  # Redraw history with the feedback widget for this reply
elif submission:
    st.warning("Write a question along with the attachment.")