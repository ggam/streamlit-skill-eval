"""Verify that every saved run is a valid execution, from its own evidence.

Usage: python3 harness/verify_runs.py [runs/<model> ...]

The checks can be rerun on saved runs at no cost (harness/rescore.py); the
executions can't. This script looks for anything that would make an execution
itself invalid, so that it would have to be run again:

- the run: finished (exit 0), with metrics and checks;
- the session: one file, the expected model and thinking level throughout,
  the task's exact prompt, a normal stop, no provider errors, no compaction;
- the skill: listed in the system prompt with the variant's description, and
  absent in no-skill; every skill file the agent read is byte for byte the
  variant's file in the repository, or the lines of it a partial read asked
  for (so the right variant was in the sandbox and hasn't changed since);
  reads of the wheel's meta-skill, which the sandbox leaves in place, are
  listed as notes;
- check_app.py: available in the variants that ship it and only there;
- the saved files: a workspace and its diff;
- uniqueness: no session appears in two runs.

Prints one line per problem and a summary. Exit code 1 if any run has a problem.
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SKILL_PATH = "/opt/venv/lib/python3.12/site-packages/streamlit/.agents/skills/developing-with-streamlit/"
# The wheel also ships a bootstrap skill that the sandbox leaves in place in
# every variant: it points to the bundled skill and teaches no guidance.
META_PATH = "/opt/venv/lib/python3.12/site-packages/streamlit/.agents/meta-skill/developing-with-streamlit/"
META_LOCAL = ROOT / "envs/checks/lib/python3.12/site-packages/streamlit/.agents/meta-skill/developing-with-streamlit"
# pi ends a partial read with this note.
_MORE = re.compile(r"\n\n\[\d+ more lines in file\. Use offset=\d+ to continue\.\]$")
THINKING = "high"


def _ships_script(variant: str) -> bool:
    return (ROOT / "variants" / variant / "assets/scripts/check_app.py").exists()


def _description(variant: str) -> str | None:
    skill = ROOT / "variants" / variant / "SKILL.md"
    if not skill.exists():
        return None
    match = re.search(r'^description: "(.*)"$', skill.read_text(), re.MULTILINE)
    return match.group(1) if match else None


def _text(message: dict[str, Any]) -> str:
    return "".join(
        part.get("text", "") for part in message.get("content") or [] if isinstance(part, dict)
    )


def _as_read(content: str, arguments: dict[str, Any]) -> str:
    """The text pi's read tool returns for content with these arguments."""
    lines = content.splitlines(keepends=True)
    start = max(int(arguments.get("offset") or 1), 1) - 1
    limit = arguments.get("limit")
    return "".join(lines[start : start + int(limit)] if limit else lines[start:])


def _matches(output: str, content: str, arguments: dict[str, Any]) -> bool:
    shown = _MORE.sub("", output)
    return shown.rstrip("\n") == _as_read(content, arguments).rstrip("\n")


def verify(run_dir: Path, seen_sessions: Counter[str], notes: list[str]) -> list[str]:
    problems: list[str] = []
    result = json.loads((run_dir / "result.json").read_text())
    variant, task = result["variant"], result["task"]
    if result.get("exit_code") != 0:
        problems.append(f"exit code {result.get('exit_code')!r}")
    if not result.get("metrics"):
        problems.append("no metrics")
    if not result.get("checks"):
        problems.append("no checks")

    if not (run_dir / "workspace").is_dir() or not any((run_dir / "workspace").iterdir()):
        problems.append("workspace missing or empty")
    if not (run_dir / "workspace.diff").exists():
        problems.append("workspace.diff missing")

    sessions = list((run_dir / "session").glob("*.jsonl"))
    if len(sessions) != 1:
        return [*problems, f"{len(sessions)} session files"]
    entries = [json.loads(line) for line in sessions[0].read_text().splitlines() if line]

    header = next((e for e in entries if e.get("type") == "session"), {})
    seen_sessions[header.get("id", "?")] += 1
    model = next((e.get("modelId") for e in entries if e.get("type") == "model_change"), None)
    if model != result["model"]:
        problems.append(f"model {model!r}, expected {result['model']!r}")
    thinking = next(
        (e.get("thinkingLevel") for e in entries if e.get("type") == "thinking_level_change"), None
    )
    if thinking != THINKING:
        problems.append(f"thinking level {thinking!r}")
    if any(e.get("type") not in ("session", "model_change", "thinking_level_change", "message") for e in entries):
        problems.append("unexpected session entries (compaction?)")

    messages = [e["message"] for e in entries if e.get("type") == "message"]
    system = next((m for m in messages if m.get("role") == "system"), {})
    user = next((m for m in messages if m.get("role") == "user"), {})
    assistant = [m for m in messages if m.get("role") == "assistant"]

    spec = tomllib.loads((ROOT / "tasks" / task / "task.toml").read_text())
    if _text(user).strip() != spec["prompt"].strip():
        problems.append("prompt differs from the task's")

    for message in assistant:
        if message.get("model") != result["model"]:
            problems.append(f"a response came from {message.get('model')!r}")
            break
    for message in assistant:
        if message.get("thinkingLevel") != THINKING:
            problems.append(f"a response used thinking {message.get('thinkingLevel')!r}")
            break
    if any(m.get("errorMessage") for m in assistant):
        problems.append("provider error in the session")
    if not assistant or assistant[-1].get("stopReason") != "stop":
        problems.append(f"ends with {assistant[-1].get('stopReason') if assistant else 'nothing'!r}")

    skills = json.dumps((system.get("sections") or {}).get("skills", ""))
    description = _description(variant)
    if description is None:
        if "developing-with-streamlit" in json.dumps(system):
            problems.append("no-skill run has the skill in its system prompt")
    elif json.dumps(description)[1:-1] not in skills:
        problems.append("system prompt lacks the variant's skill description")

    results = {m.get("toolCallId"): m for m in messages if m.get("role") == "toolResult"}
    reads = mismatched = 0
    for message in assistant:
        for part in message.get("content") or []:
            if not (isinstance(part, dict) and part.get("type") == "toolCall"):
                continue
            arguments = part.get("arguments") or {}
            outcome = results.get(part.get("id")) or {}
            output = _text(outcome)
            path = str(arguments.get("path", ""))
            if part.get("name") == "read" and path.startswith(META_PATH):
                relative = path[len(META_PATH) :]
                local = META_LOCAL / relative
                if not outcome.get("isError"):
                    notes.append(f"{run_dir.relative_to(ROOT)}: read the wheel's meta-skill {relative}")
                    if not (local.is_file() and _matches(output, local.read_text(), arguments)):
                        problems.append(f"meta-skill {relative} as read differs from the wheel's")
            if part.get("name") == "read" and path.startswith(SKILL_PATH):
                relative = path[len(SKILL_PATH) :]
                local = ROOT / "variants" / variant / relative
                if outcome.get("isError"):
                    # Asking for a page past the end of a file that exists is
                    # the agent's mistake, not a missing file.
                    past_end = re.search(r"Offset \d+ is beyond end of file", output)
                    if local.is_file() and not past_end:
                        problems.append(f"read of {relative} failed but the variant has it")
                    continue
                if description is None:
                    problems.append(f"no-skill run read {relative}")
                    continue
                reads += 1
                if not (local.is_file() and _matches(output, local.read_text(), arguments)):
                    mismatched += 1
                    problems.append(f"{relative} as read differs from the variant's file")
            command = str(arguments.get("command", ""))
            if part.get("name") == "bash" and "check_app.py" in command:
                ran = bool(re.search(r"^(OK|FAILED) \(", output, re.MULTILINE))
                missing = "No such file" in output or "can't open file" in output
                if _ships_script(variant) and missing:
                    problems.append("check_app.py missing in a variant that ships it")
                if not _ships_script(variant) and ran:
                    problems.append("check_app.py ran in a variant that doesn't ship it")
    return problems


def main() -> int:
    bases = [Path(p).resolve() for p in sys.argv[1:]] or sorted((ROOT / "runs").iterdir())
    run_dirs = sorted(
        p.parent
        for base in bases
        for p in base.glob("*/*/r*/result.json")
        # Runs of tasks since removed from tasks/ are left as they are.
        if (ROOT / "tasks" / p.parent.parent.name / "task.toml").exists()
    )
    seen: Counter[str] = Counter()
    notes: list[str] = []
    bad = 0
    for run_dir in run_dirs:
        problems = verify(run_dir, seen, notes)
        if problems:
            bad += 1
            for problem in problems:
                print(f"{run_dir.relative_to(ROOT)}: {problem}")
    for note in notes:
        print(f"note: {note}")
    duplicates = [s for s, n in seen.items() if n > 1]
    for session in duplicates:
        print(f"session {session} appears in more than one run")
    expected: Counter[str] = Counter(str(d.relative_to(ROOT)).split("/")[1] for d in run_dirs)
    print(f"\n{len(run_dirs)} runs ({dict(expected)}): {bad} with problems, {len(duplicates)} duplicate sessions")
    return 1 if bad or duplicates else 0


if __name__ == "__main__":
    sys.exit(main())
