"""Click through the delete confirmation and check the report is gone.

Usage: python check.py ENTRY   (run inside the agent's workspace)
Prints a JSON list of {"name", "passed", "detail"}.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

TARGET = "Q1 revenue"
REMAINING = ["Q2 revenue", "Churn analysis"]


def _click(at: AppTest, pattern: str) -> AppTest:
    button = next(b for b in at.button if re.search(pattern, b.label, re.IGNORECASE))
    return button.click().run()


def _deleted(at: AppTest) -> bool:
    # The report list in session state, whatever the agent named it.
    lists = [v for v in at.session_state.values() if isinstance(v, list)]
    in_state = any(sorted(v) == sorted(REMAINING) for v in lists)
    in_selectbox = bool(at.selectbox) and TARGET not in at.selectbox[0].options
    return in_state or in_selectbox


def main() -> None:
    results = []
    try:
        at = AppTest.from_file(str(Path(sys.argv[1]).resolve()), default_timeout=30).run()
        if at.selectbox:
            at.selectbox[0].set_value(TARGET).run()
        at = _click(at, r"delete")
        at = _click(at, r"confirm|yes")
        passed = _deleted(at) and not at.exception
        detail = "" if passed else f"exceptions: {[e.message for e in at.exception]}"
    except Exception as error:
        passed, detail = False, f"{type(error).__name__}: {error}"
    results.append(
        {"name": "confirm_deletes_report", "passed": passed, "detail": detail}
    )
    print(json.dumps(results))


if __name__ == "__main__":
    main()
