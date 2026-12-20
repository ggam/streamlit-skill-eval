"""Write tasks/README.md: what each task evaluates, its prompt, files and checks.

The functional checks are listed as the harness recorded them in a saved run
(result.json), so the list is what was actually scored.

Usage: python3 harness/tasks_index.py
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GROUPS = {
    "simple": (
        "Simple tasks",
        "Tasks where the skill costs more than it adds. Run with `no-skill`, `baseline`"
        " and `scripts-only`.",
    ),
    "complex": (
        "Complex tasks",
        "Tasks where the skill is needed. Run with `baseline` and `baseline-scripts`.",
    ),
}


def _functional(task: str) -> list[str]:
    for path in sorted(ROOT.glob(f"runs/*/*/{task}/r*/result.json")):
        checks = json.loads(path.read_text())["checks"]
        return [c["name"] for c in checks if c.get("kind") == "functional"]
    return []


def _link(path: Path) -> str:
    rel = path.relative_to(ROOT / "tasks").as_posix()
    return f"[`{rel.split('/', 1)[-1]}`]({rel})"


def main() -> None:
    tasks = []
    for path in sorted((ROOT / "tasks").glob("*/task.toml")):
        spec = tomllib.loads(path.read_text())
        tasks.append((path.parent, spec))

    out = [
        "<!-- Generated from tasks/*/task.toml by harness/tasks_index.py; don't edit by hand. -->",
        "",
        "# Tasks",
        "",
        "Each task gives the agent a prompt and a fixture (the project it starts",
        "from, committed to git before the agent starts). After the run, the",
        "harness scores the final workspace with two kinds of checks:",
        "",
        "- **Functional**: the user got what they asked for, and it works. Every",
        "  task checks that the app runs without an exception (`app_runs`); most",
        "  also have a `check.py` that drives the app with AppTest (or Chromium)",
        "  the way a user would. These checks don't care how the agent did it.",
        "- **Guidance**: does the code follow specific recommendations from the",
        "  skill? Regexes or call checks over the final code, plus `ty` passing",
        "  (`ty_check`, the skill's own type-checking step). They detect whether a",
        "  pattern is present, not whether it was the right choice or used well.",
        "  A guidance check is **codified** when a rule in `lint_app.py` also",
        "  enforces it, and **held out** otherwise.",
        "",
        "`check.py` and `reference/` live outside the fixture, so the agent never",
        "sees them. The six complex tasks also have a `reference/` solution,",
        "and each passes every check of its task.",
        "",
        "## What each task evaluates",
    ]
    for group, (title, intro) in GROUPS.items():
        out += [
            "",
            f"**{title}.** {intro}",
            "",
            "| Task | What it evaluates | Functional checks | Guidance checks (codified + held out) |",
            "|---|---|---|---|",
        ]
        for task_dir, spec in tasks:
            if spec["group"] != group:
                continue
            guidance = spec.get("checks", [])
            codified = sum(1 for c in guidance if c.get("codified"))
            out.append(
                f"| [{task_dir.name}](#{task_dir.name}) | {spec['description'].strip()} |"
                f" {len(_functional(task_dir.name))} |"
                f" {codified} + {len(guidance) - codified}, and `ty_check` |"
            )
    for group, (title, intro) in GROUPS.items():
        out += ["", f"## {title}"]
        for task_dir, spec in tasks:
            if spec["group"] != group:
                continue
            name = task_dir.name
            files = [_link(task_dir / "fixture") + " (what the agent starts from)"]
            if (task_dir / "check.py").exists():
                files.append(_link(task_dir / "check.py") + " (functional checks)")
            if (task_dir / "reference").exists():
                files.append(_link(task_dir / "reference") + " (a solution that passes every check)")
            if (task_dir / "make_data.py").exists():
                files.append(_link(task_dir / "make_data.py") + " (generates the fixture's data)")
            out += [
                "",
                f"### {name}",
                "",
                "**Prompt:**",
                "",
                *[f"> {line}" if line else ">" for line in spec["prompt"].strip().splitlines()],
                "",
                "**Files:** " + "; ".join(files) + f"; [`task.toml`]({name}/task.toml).",
                "",
                "**Functional checks:** "
                + ", ".join(f"`{n}`" for n in _functional(name))
                + ("." if _functional(name) else "none recorded yet."),
            ]
            guidance = spec.get("checks", [])
            if guidance:
                out += ["", "**Guidance checks:**", "", "| Check | Lint rule | Why |", "|---|---|---|"]
                for check in guidance:
                    why = check.get("why", "").replace("|", "\\|")
                    out.append(
                        f"| `{check['name']}` | {'codified' if check.get('codified') else 'held out'} | {why} |"
                    )
            else:
                out += ["", "**Guidance checks:** none besides `ty_check`."]
    (ROOT / "tasks" / "README.md").write_text("\n".join(out) + "\n")
    print(f"tasks/README.md: {len(tasks)} tasks")


if __name__ == "__main__":
    main()
