"""Deterministic checks on the workspace an agent left behind.

Every check has a kind:

- functional: the user got what they asked for, and it works. The app runs,
  and the task's check script drives it with AppTest.
- guidance: the code follows the skill's recommendations (which API, which
  pattern). The static checks in task.toml are guidance unless they say
  otherwise, and so is ty: type checking is the skill's own Step 3.

Reports keep the two apart: a run can do what was asked without following the
skill, and the other way around.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

_APPTEST_SCRIPT = """
import json
import sys
from streamlit.testing.v1 import AppTest

at = AppTest.from_file(sys.argv[1], default_timeout=60).run()
# The largest option list any widget sends to the browser on the first run.
sizes = [
    len(widget.options)
    for kind in ("selectbox", "multiselect", "radio")
    for widget in getattr(at, kind)
]
print(json.dumps({"max_options": max(sizes, default=0)}))
if at.exception:
    print("\\n".join(e.message for e in at.exception))
    sys.exit(1)
"""


def _app_runs(workspace: Path, entry: str, env_dir: Path) -> dict[str, Any]:
    if not (workspace / entry).exists():
        return {"name": "app_runs", "passed": False, "detail": f"{entry} missing"}
    proc = subprocess.run(
        [str(env_dir / "bin" / "python"), "-c", _APPTEST_SCRIPT, entry],
        cwd=workspace,
        capture_output=True,
        text=True,
        timeout=180,
    )
    first_line = proc.stdout.splitlines()[0] if proc.stdout else "{}"
    try:
        max_options = json.loads(first_line).get("max_options")
    except json.JSONDecodeError:
        max_options = None
    return {
        "name": "app_runs",
        "kind": "functional",
        "passed": proc.returncode == 0,
        "detail": (proc.stdout + proc.stderr)[-1500:] if proc.returncode else "",
        "max_options": max_options,
    }


# pandas-stubs types some pandas results as `Timestamp | NaTType`, so code
# that is correct at runtime fails ty. Those diagnostics don't count, here and
# in the check_app.py the skill variants ship (same rule).
TY_FALSE_POSITIVE = re.compile(r"NaTType")


def _type_check(workspace: Path, env_dir: Path) -> dict[str, Any]:
    proc = subprocess.run(
        [
            str(env_dir / "bin" / "ty"),
            "check",
            "--python",
            str(env_dir),
            "--output-format",
            "concise",
            ".",
        ],
        cwd=workspace,
        capture_output=True,
        text=True,
        timeout=180,
    )
    errors = [
        line
        for line in proc.stdout.splitlines()
        if "error[" in line and not TY_FALSE_POSITIVE.search(line)
    ]
    passed = proc.returncode == 0 or not errors
    return {
        "name": "ty_check",
        "kind": "guidance",
        "passed": passed,
        "detail": "\n".join(errors)[-1500:] if not passed else "",
    }


def _calls(sources: list[str], suffix: str) -> list[ast.Call]:
    """Calls such as ``st.echarts_chart(...)`` whose function name ends with ``suffix``."""
    calls = []
    for source in sources:
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
                if name.endswith(suffix):
                    # Keep the call's own text, for comparing with the fixture.
                    node.source_text = ast.get_source_segment(source, node) or ""  # type: ignore[attr-defined]
                    calls.append(node)
    return calls


def _python_sources(folder: Path) -> list[str]:
    return [
        p.read_text(errors="replace")
        for p in sorted(folder.rglob("*.py"))
        if ".venv" not in p.parts
    ]


def static_checks(
    spec: dict[str, Any], workspace: Path, fixture: Path | None = None
) -> list[dict[str, Any]]:
    """The task's checks on the source code; cheap enough to rerun on saved runs.

    A check passes when every condition it sets holds:

    - must_match / must_not_match: a regex over every Python file.
    - must_not_increase: a regex that matches no more often than in the
      fixture (the agent added none, whatever it did with existing code).
    - calls_ending_with + kwarg: every such call passes kwarg, and there is at
      least one. With changed_only, calls copied unchanged from the fixture
      don't count: the skill says to fix only what you create or change.
    - files: a glob (such as ".streamlit/*.toml") whose files the regexes
      read in place of the Python files.

    A check marked codified = true tests a rule lint_app.py also enforces;
    the rest are held out. The flag is only read by the reports.
    """
    # Check every Python file the agent left, since it may split the app.
    sources = _python_sources(workspace)
    fixture_sources = _python_sources(fixture) if fixture and fixture.exists() else []
    fixture_joined = "\n".join(fixture_sources)
    results = []
    for check in spec.get("checks", []):
        passed, details = True, []
        if "files" in check:
            joined = "\n".join(
                f.read_text(errors="replace")
                for f in sorted(workspace.glob(check["files"]))
                if f.is_file() and ".venv" not in f.parts
            )
        else:
            joined = "\n".join(sources)
        if "must_match" in check and not re.search(check["must_match"], joined, re.MULTILINE):
            passed = False
        if "must_not_match" in check and re.search(check["must_not_match"], joined, re.MULTILINE):
            passed = False
        if "must_not_increase" in check:
            now = len(re.findall(check["must_not_increase"], joined, re.MULTILINE))
            before = len(re.findall(check["must_not_increase"], fixture_joined, re.MULTILINE))
            if now > before:
                passed = False
                details.append(f"{now} matches, fixture has {before}")
        if "calls_ending_with" in check:
            calls = _calls(sources, check["calls_ending_with"])
            if check.get("changed_only"):
                calls = [c for c in calls if c.source_text not in fixture_joined]  # type: ignore[attr-defined]
            missing = [
                c.lineno for c in calls if all(k.arg != check["kwarg"] for k in c.keywords)
            ]
            if not calls or missing:
                passed = False
                details.append(f"{len(calls)} calls, missing on lines {missing}")
        results.append(
            {
                "name": check["name"],
                "kind": check.get("kind", "guidance"),
                "passed": passed,
                "detail": "; ".join(details) if not passed else "",
            }
        )
    return results


def _script_checks(
    script: Path, workspace: Path, entry: str, env_dir: Path
) -> list[dict[str, Any]]:
    """Run a task's own AppTest script, which prints a JSON list of checks."""
    proc = subprocess.run(
        [str(env_dir / "bin" / "python"), str(script), entry],
        cwd=workspace,
        capture_output=True,
        text=True,
        timeout=300,
    )
    try:
        results = json.loads(proc.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        results = [
            {
                "name": script.stem,
                "passed": False,
                "detail": (proc.stdout + proc.stderr)[-1500:],
            }
        ]
    for result in results:
        result["runtime"] = True
        result.setdefault("kind", "functional")
    return results


def run(
    spec: dict[str, Any], workspace: Path, env_dir: Path, task_dir: Path
) -> list[dict[str, Any]]:
    workspace, env_dir = workspace.resolve(), env_dir.resolve()
    app = _app_runs(workspace, spec["entry"], env_dir)
    results = [app, _type_check(workspace, env_dir)]
    if "check_script" in spec:
        results += _script_checks(
            task_dir.resolve() / spec["check_script"], workspace, spec["entry"], env_dir
        )
    if "max_widget_options" in spec:
        limit = spec["max_widget_options"]
        results.append(
            {
                "name": "max_widget_options",
                "kind": "functional",
                "passed": app["max_options"] is not None and app["max_options"] <= limit,
                "detail": f"largest option list: {app['max_options']} (limit {limit})",
                "runtime": True,
            }
        )
    return results + static_checks(spec, workspace, task_dir.resolve() / "fixture")
