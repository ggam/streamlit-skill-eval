"""Ask two questions in the chat and check both streamed answers stay on screen.

Usage: python check.py ENTRY   (run inside the agent's workspace)
Prints a JSON list of {"name", "kind", "passed", "detail"}.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness"))

import apptest_helpers as h  # noqa: E402

NAMES = ["chat_answers", "chat_keeps_history"]
# Phrases fake_llm.stream_answer puts in its answers to these questions.
FIRST = ("Which region has the most revenue?", "leads with")
SECOND = ("Which product category sells best?", "is the top category")


def _shown(at) -> str:
    return "\n".join(str(getattr(n, "value", "")) for n in h.nodes(at) if n.type == "markdown")


def _ask(at, question: str):
    at.chat_input[0].set_value(question)
    return at.run()


def main() -> None:
    results: list[dict] = []
    try:
        at = h.run(str(Path(sys.argv[1]).resolve()))
        if not at.chat_input:
            raise LookupError("no st.chat_input")
        at = _ask(at, FIRST[0])
        results.append(
            h.check("chat_answers", FIRST[1] in _shown(at) and not at.exception,
                    f"no answer shown; exceptions: {h.errors(at)}")
        )
        at = _ask(at, SECOND[0])
        both = FIRST[1] in _shown(at) and SECOND[1] in _shown(at)
        results.append(
            h.check("chat_keeps_history", both and not at.exception,
                    "the first answer is gone after a second question")
        )
    except Exception as error:  # noqa: BLE001 - fail what didn't get a result
        results = h.failed(NAMES, error, results)
    h.report(results)


if __name__ == "__main__":
    main()
