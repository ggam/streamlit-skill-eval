"""Add two items, flip the toggle, and check both items are still shown.

Usage: python check.py ENTRY   (run inside the agent's workspace)
Prints a JSON list of {"name", "passed", "detail"}.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

ITEMS = ["Milk", "Eggs"]


def _shown_text(at: AppTest) -> str:
    parts = [m.value for m in at.markdown] + [t.value for t in at.text]
    parts += [str(d.value) for d in at.dataframe]
    return "\n".join(parts)


def _add(at: AppTest, item: str) -> AppTest:
    at.text_input[0].set_value(item)
    button = next(b for b in at.button if "add" in b.label.lower())
    return button.click().run()


def main() -> None:
    try:
        at = AppTest.from_file(str(Path(sys.argv[1]).resolve()), default_timeout=30).run()
        for item in ITEMS:
            at = _add(at, item)
        after_adding = all(item in _shown_text(at) for item in ITEMS)
        at.toggle[0].set_value(not at.toggle[0].value).run()
        after_toggle = all(item in _shown_text(at) for item in ITEMS)
        detail = "" if after_adding and after_toggle else _shown_text(at)[:300]
    except Exception as error:
        after_adding = after_toggle = False
        detail = f"{type(error).__name__}: {error}"
    print(
        json.dumps(
            [
                {
                    "name": "items_kept_after_adding",
                    "passed": after_adding,
                    "detail": detail,
                },
                {
                    "name": "items_kept_after_toggle",
                    "passed": after_toggle,
                    "detail": detail,
                },
            ]
        )
    )


if __name__ == "__main__":
    main()
