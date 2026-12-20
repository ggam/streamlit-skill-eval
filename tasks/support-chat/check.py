"""Hold a support conversation with the app and check what the request asked for.

Usage: python check.py ENTRY   (run inside the agent's workspace)
Prints a JSON list of {"name", "kind", "passed", "detail"}.

The assistant's delay is set to 0 so the checks run fast; the agent saw the
real one. Messages are read from st.chat_message blocks, whatever the app
puts in them; an earlier conversation is reopened through any button, or
option of a selection widget, whose label shows its first question.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

os.environ["ASSISTANT_DELAY_S"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness"))

import apptest_helpers as h  # noqa: E402
from streamlit.testing.v1.element_tree import Widget  # noqa: E402

NAMES = [
    "conversation_stays_on_screen",
    "assistant_gets_earlier_messages",
    "attachment_reaches_assistant",
    "every_reply_can_be_rated",
    "rating_kept_after_next_message",
    "new_conversation_starts_empty",
    "earlier_conversation_reopens",
]
FIRST, SECOND, OTHER = "Sync fails at login", "It still fails after restart", "Printer offline"
EARLIER = re.compile(r"I can see (\d+) earlier messages")
NEW = re.compile(r"\bnew\b", re.I)


def _subtree(block) -> list:
    out = []

    def walk(node) -> None:
        out.append(node)
        for child in getattr(node, "children", {}).values():
            walk(child)

    walk(block)
    return out


def _text(block) -> str:
    parts = []
    for node in _subtree(block):
        value = getattr(node, "value", None)
        if getattr(node, "type", "") in ("markdown", "text", "caption") and isinstance(value, str):
            parts.append(value)
    return " ".join(parts)


def messages(at) -> list[tuple[str, str]]:
    return [(m.name, _text(m)) for m in at.chat_message]


def send(at, text: str, attach: bool = False) -> None:
    if not len(at.chat_input):
        raise LookupError("no chat input")
    box = at.chat_input[0]
    if attach:
        uploaders = list(at.file_uploader)
        last_error = None
        for name in ("sync-error.log", "sync-error.txt", "sync-error.png"):
            try:
                if uploaders:
                    uploaders[0].set_value((name, b"ERROR sync token expired\n", "text/plain"))
                else:
                    box.upload(name, b"ERROR sync token expired\n", "text/plain")
                break
            except Exception as error:  # noqa: BLE001 - the app may limit file types
                last_error = error
        else:
            raise LookupError(f"couldn't attach a file: {last_error}")
    box.set_value(text)
    at.run()


def _replies(at) -> list:
    return [m for m in at.chat_message if m.name == "assistant"]


def _rating_widget(message):
    return next((n for n in _subtree(message) if isinstance(n, Widget)), None)


def _rate(widget) -> object:
    """Give a rating; returns the value to expect back, or None if it can't be set."""
    if widget.type == "feedback":
        widget.set_value(1)
        return 1
    if widget.type == "button":
        return None
    choices = h.options(widget)
    if not choices:
        return None
    widget.set_value([choices[0]] if h.is_multi(widget) else choices[0])
    return widget.value


def main() -> None:
    entry = str(Path(sys.argv[1]).resolve())
    results: list[dict] = []
    try:
        at = h.run(entry)
        if at.exception:
            raise RuntimeError(h.errors(at)[0])
        send(at, FIRST)
        send(at, SECOND)
        if at.exception:
            raise RuntimeError(h.errors(at)[0])
        shown = messages(at)
        roles = [role for role, _ in shown]
        both = all(any(q in text for _, text in shown) for q in (FIRST, SECOND))
        results.append(
            h.check(
                "conversation_stays_on_screen",
                both and roles.count("assistant") >= 2,
                f"messages shown: {roles}",
            )
        )
        replies = [text for role, text in shown if role == "assistant"]
        seen = [int(m.group(1)) for m in map(EARLIER.search, replies[-1:]) if m]
        results.append(
            h.check(
                "assistant_gets_earlier_messages",
                bool(seen) and seen[0] >= 2,
                f"the second reply saw {seen[0] if seen else '?'} earlier messages",
            )
        )
        rateable = [m for m in _replies(at) if _rating_widget(m) is not None]
        results.append(
            h.check(
                "every_reply_can_be_rated",
                len(_replies(at)) >= 2 and len(rateable) == len(_replies(at)),
                f"{len(rateable)} of {len(_replies(at))} replies have a rating control",
            )
        )
        # Rate the first reply, send another message, and read the rating back.
        widget = _rating_widget(_replies(at)[0]) if rateable else None
        expected = _rate(widget) if widget is not None else None
        kept = None
        if expected is not None:
            at.run()
            send(at, "One more thing")
            widget = _rating_widget(_replies(at)[0])
            kept = widget.value if widget is not None else None
        results.append(
            h.check(
                "rating_kept_after_next_message",
                expected is not None and kept == expected,
                "no rating control that holds a value"
                if expected is None
                else f"rating set to {expected}, read back {kept}",
            )
        )

        fresh = h.run(entry)
        send(fresh, "What does this log say?", attach=True)
        last = [text for role, text in messages(fresh) if role == "assistant"][-1:]
        results.append(
            h.check(
                "attachment_reaches_assistant",
                bool(last) and "sync-error" in last[0],
                f"reply: {last[0][:160] if last else 'none'}",
            )
        )

        # A new conversation, then back to the first one.
        new = next((b for b in at.button if NEW.search(str(b.label))), None)
        if new is None:
            raise LookupError("no button to start a new conversation")
        new.click().run()
        empty = not any(role == "user" for role, _ in messages(at))
        send(at, OTHER)
        results.append(
            h.check(
                "new_conversation_starts_empty",
                empty and not any(FIRST in text for _, text in messages(at)),
                f"after 'new': {messages(at)[:2]}",
            )
        )
        reopened = False
        for button in at.button:
            if FIRST[:12] in str(button.label):
                button.click().run()
                reopened = True
                break
        else:
            for widget in h.widgets(at):
                match = [o for o in h.options(widget) if FIRST[:12] in o]
                if match:
                    widget.set_value([match[0]] if h.is_multi(widget) else match[0]).run()
                    reopened = True
                    break
        texts = " ".join(text for _, text in messages(at))
        results.append(
            h.check(
                "earlier_conversation_reopens",
                reopened and FIRST in texts and SECOND in texts and OTHER not in texts,
                "no control shows the first conversation"
                if not reopened
                else f"after reopening: {[r for r, _ in messages(at)]}",
            )
        )
    except Exception as error:  # noqa: BLE001 - every check still gets a result
        results = h.failed(NAMES, error, results)
    h.report(results)


if __name__ == "__main__":
    main()
