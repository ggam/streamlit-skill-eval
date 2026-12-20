"""Extract comparable metrics from a pi session file (JSONL, version 3)."""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

# Commands that check the app in the real runtime: the agent API, AppTest, or
# a running server, or the check_app.py script some variants ship.
_VERIFICATION = re.compile(r"_stcore/agent|AppTest|streamlit run|check_app\.py")


def from_session(path: Path) -> dict[str, Any]:
    entries = [json.loads(line) for line in path.read_text().splitlines() if line]
    assistant = [
        e["message"]
        for e in entries
        if (e.get("message") or {}).get("role") == "assistant"
    ]
    commands = [
        str((part.get("arguments") or {}).get("command") or "")
        for message in assistant
        for part in message.get("content") or []
        if isinstance(part, dict) and part.get("type") == "toolCall" and part.get("name") == "bash"
    ]
    return {
        "requests": len(assistant),
        # What the provider reported, per request, summed: every token, cached
        # or not, input and output. The number runs are compared by.
        "total_tokens": sum(
            int((m.get("usage") or {}).get("totalTokens") or 0) for m in assistant
        ),
        "verified_in_runtime": any(_VERIFICATION.search(c) for c in commands),
        "stop_reason": assistant[-1].get("stopReason") if assistant else None,
    }
