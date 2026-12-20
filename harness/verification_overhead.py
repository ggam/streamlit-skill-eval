"""What verification costs after the first edit, in runs whose skill ships check_app.py.

Usage: python3 harness/verification_overhead.py [RUN_DIRS_GLOB ...]

For every tool call after the agent's first edit, decides what it was for,
from the call itself and its result in the session. The ideal run after its
first edit is: edits, one check_app.py call that prints OK, done. Everything
else is a case the script didn't cover or didn't make cheap enough:

- check_app.py again after it printed OK, with no edit in between;
- check_app.py that failed for the checker, not the app (unknown widget,
  bad arguments);
- the agent's own AppTest code, a server it started, curl, the agent API;
- reading Streamlit's source, docs or signatures to work out what to check;
- re-reading its own files, or other shell commands, after the first edit.

Counts calls and runs; no token estimates (see the eval's rule: compare runs
by pi's total tokens only).
"""

from __future__ import annotations

import glob
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = [
    "runs/*/baseline-scripts/*/r*",
    "runs/*/scripts-only/*/r*",
]

SOURCE = re.compile(
    r"site-packages/streamlit|streamlit docs|inspect\.(signature|getsource|getdoc)|__doc__|help\(st"
    r"|config show|material_icon_names"
)
SERVER = re.compile(r"streamlit run|_stcore|curl |agent/interact|pkill|lsof|kill ")
CHECKER_FAIL = re.compile(r"LookupError|TypeError: can't click|usage: check_app|error: argument")


def _text(result: dict) -> str:
    content = result.get("content")
    if isinstance(content, list):
        return " ".join(p.get("text", "") for p in content if isinstance(p, dict))
    return str(content or "")


def _classify(name: str, args: dict, result: str, last_check: str | None) -> str:
    command = args.get("command") or ""
    body = command + (args.get("content") or "") + (args.get("newText") or "")
    path = args.get("path") or ""
    if name in ("write", "edit"):
        if "AppTest" in body or re.search(r"(^|/)(_?verify|check_|test_|smoke)", Path(path).name):
            return "own AppTest code (writing it)"
        return "edit app"
    if name == "read":
        if "/references/" in path or "SKILL.md" in path or "/assets/" in path:
            return "read skill files"
        return "re-read own files"
    if "check_app" in command:
        if CHECKER_FAIL.search(result):
            return "check_app: failed for the checker (unknown widget, arguments)"
        if result.lstrip().startswith("FAILED") or "\nFAILED" in result[:200]:
            return "check_app: FAILED (app problem)"
        if last_check == "OK":
            return "check_app: again after OK, no edit between"
        return "check_app: OK"
    if "AppTest" in command:
        return "own AppTest code (running it)"
    if re.search(r"python3? [\w./]*(_?verify|check_|test_|smoke)\w*\.py|pytest", command):
        return "own AppTest code (running it)"
    if SERVER.search(command):
        return "server, curl or agent API"
    if SOURCE.search(command):
        return "Streamlit source, docs or signatures"
    if (
        re.search(r"\b(cat|head|tail|sed -n|grep|rg|ls|find|tree)\b", command)
        and "/workspace" in command
        or re.match(r"\s*(cd \S+ && )?(cat|ls|grep|rg|head|find)\b", command)
    ):
        return "other shell (ls, cat, grep)"
    return "other shell (data, python, misc)"


def analyze(run_dir: Path) -> tuple[str, list[str]] | None:
    sessions = sorted((run_dir / "session").glob("*.jsonl"))
    if not sessions:
        return None
    entries = [json.loads(line) for line in sessions[0].read_text().splitlines() if line.strip()]
    messages = [e["message"] for e in entries if e.get("type") == "message"]
    results = {m.get("toolCallId"): _text(m) for m in messages if m.get("role") == "toolResult"}
    calls = []
    for message in messages:
        if message.get("role") != "assistant":
            continue
        for part in message.get("content") or []:
            if isinstance(part, dict) and part.get("type") == "toolCall":
                calls.append(part)
    first_edit = next((i for i, c in enumerate(calls) if c.get("name") in ("write", "edit")), None)
    if first_edit is None:
        return None
    kinds = []
    last_check: str | None = None
    for call in calls[first_edit:]:
        name, args = call.get("name", ""), call.get("arguments") or {}
        result = results.get(call.get("id"), "")
        kind = _classify(name, args, result, last_check)
        kinds.append(kind)
        if kind.startswith("check_app: OK") or kind.startswith("check_app: again"):
            last_check = "OK"
        elif kind == "edit app" or kind.startswith("check_app: FAILED"):
            last_check = None
    return run_dir.parts[-2], kinds


def main() -> None:
    patterns = sys.argv[1:] or DEFAULT
    dirs = sorted({Path(p) for pattern in patterns for p in glob.glob(str(ROOT / pattern))})
    calls: Counter[str] = Counter()
    runs_with: Counter[str] = Counter()
    per_task: dict[str, list[int]] = defaultdict(list)
    analyzed = 0
    for run_dir in dirs:
        found = analyze(run_dir)
        if found is None:
            continue
        task, kinds = found
        analyzed += 1
        calls.update(kinds)
        runs_with.update(set(kinds))
        overhead = [
            k
            for k in kinds
            if k not in ("edit app", "check_app: OK", "check_app: FAILED (app problem)")
        ]
        per_task[task].append(len(overhead))
    print(f"{analyzed} runs. Tool calls after the first edit, by purpose:\n")
    print("| Purpose | Calls | Runs |")
    print("|---|---|---|")
    for kind, n in calls.most_common():
        print(f"| {kind} | {n} | {runs_with[kind]} |")
    print(
        "\nOverhead calls after the first edit (everything but edits and one check per edit), per task:\n"
    )
    print("| Task | Runs | Median | Max |")
    print("|---|---|---|---|")
    for task, values in sorted(per_task.items()):
        values.sort()
        print(f"| {task} | {len(values)} | {values[len(values) // 2]} | {values[-1]} |")


if __name__ == "__main__":
    main()
