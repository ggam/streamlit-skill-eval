"""The support assistant's model client. Owned by the platform team: don't change.

stream_reply stands in for the hosted model: it streams a reply word by word,
like an LLM API, and reads the conversation so far and any attached files.
"""

from __future__ import annotations

import os
import time
from collections.abc import Iterator, Sequence

DELAY_S = float(os.environ.get("ASSISTANT_DELAY_S", "0.05"))


def stream_reply(
    message: str,
    history: Sequence[dict[str, str]] = (),
    attachments: Sequence[tuple[str, bytes]] = (),
) -> Iterator[str]:
    """Stream the assistant's reply to message, word by word.

    history: the earlier messages of this conversation, oldest first, as
    {"role": "user" | "assistant", "content": str}.
    attachments: files sent with this message, as (file name, content).
    """
    words = [f"Thanks for your question about {message.strip()!r}."]
    words.append(f"I can see {len(history)} earlier messages in this conversation.")
    for name, content in attachments:
        words.append(f"I read the attached file {name} ({len(content)} bytes).")
    words.append("Try restarting the sync service, and tell me if the problem persists.")
    for word in " ".join(words).split(" "):
        time.sleep(DELAY_S)
        yield word + " "
