"""Write every run in runs/ to report/runs.md and report/runs.csv."""

from __future__ import annotations

import csv
import json
import statistics
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))

import checks as source_checks  # noqa: E402
import run as run_harness  # noqa: E402
import session_metrics  # noqa: E402
from results import DESIGN, TITLES  # noqa: E402


def _skill_size(variant: str) -> int:
    skill = ROOT / "variants" / variant / "SKILL.md"
    return len(skill.read_bytes()) if skill.exists() else 0  # 0 for the no-skill control


def _passed(checks: list[dict], kind: str) -> str:
    """Passed/total for one kind of check; runs recorded before kinds count as guidance."""
    picked = [c for c in checks if c.get("kind", "guidance") == kind]
    return f"{sum(c['passed'] for c in picked)}/{len(picked)}"


def _ratio(cells: list[str]) -> float | None:
    passed = sum(int(c.split("/")[0]) for c in cells)
    total = sum(int(c.split("/")[1]) for c in cells)
    return passed / total if total else None


def _per_task_table(rows: list[dict], tasks: list[str], variants: list[str]) -> list[str]:
    """One row per task and variant: functional and guidance scores and median tokens.

    Each row pools the 3 runs of one variant on one task.
    """
    lines = [
        "",
        "| Task | Variant | Functional | Guidance | Median tokens |",
        "|---|---|---|---|---|",
    ]
    for task in tasks:
        for i, variant in enumerate(variants):
            runs = [r for r in rows if r["variant"] == variant and r["task"] == task]
            tokens = statistics.median(r["total_tokens"] for r in runs)
            lines.append(
                f"| {task if i == 0 else ''} | {variant} "
                f"| {_ratio([r['functional_passed'] for r in runs]):.0%} "
                f"| {_ratio([r['guidance_passed'] for r in runs]):.0%} "
                f"| {tokens / 1000:,.0f}k |"
            )
    return lines


def main() -> None:
    results = []
    # Both layouts: runs/<variant>/<task>/r<n> (the first host runs) and
    # runs/<model>/<variant>/<task>/r<n>. Each result records its model.
    for path in sorted(ROOT.glob("runs/**/result.json")):
        # Runs cut short (a provider error, Ctrl+C, a sandbox that didn't
        # start) are redone by the harness; they aren't results.
        if not run_harness._finished(path.parent):  # noqa: SLF001
            continue
        result = json.loads(path.read_text())
        # Runs of tasks since removed from tasks/ stay on disk but aren't reported.
        if not (ROOT / "tasks" / result["task"] / "task.toml").exists():
            continue
        # Recompute metrics from the saved session so parser fixes apply to old runs.
        sessions = sorted((path.parent / "session").rglob("*.jsonl"))
        if sessions:
            result["metrics"] = session_metrics.from_session(sessions[0])
        # Rerun the source checks too; checks on the running app stay as recorded.
        spec = tomllib.loads((ROOT / "tasks" / result["task"] / "task.toml").read_text())
        recorded = [c for c in result["checks"] if c["name"] in ("app_runs", "ty_check") or c.get("runtime")]
        result["checks"] = recorded + source_checks.static_checks(
            spec, path.parent / "workspace", ROOT / "tasks" / result["task"] / "fixture"
        )
        results.append(result)
    report = ROOT / "report"
    report.mkdir(exist_ok=True)

    rows = []
    for r in results:
        m = r["metrics"] or {}
        checks = r["checks"]
        rows.append(
            {
                "model": r.get("model", "?"),
                "task": r["task"],
                "variant": r["variant"],
                "rep": r["rep"],
                "exit": r["exit_code"],
                "minutes": round(r["elapsed_s"] / 60, 1),
                "requests": m.get("requests"),
                "total_tokens": m.get("total_tokens"),
                "functional_passed": _passed(checks, "functional"),
                "guidance_passed": _passed(checks, "guidance"),
                "failed_checks": " ".join(c["name"] for c in checks if not c["passed"]),
                "verified_in_runtime": m.get("verified_in_runtime"),
            }
        )
    rows.sort(key=lambda row: (row["model"], row["task"], row["variant"], row["rep"]))

    if rows:
        with open(report / "runs.csv", "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    lines = [
        "<!-- Generated from runs/ by harness/analyze.py; don't edit by hand. -->",
        "",
        "# Per-run details",
        "",
        "Every run, task by task, per model and task group. The summary per task group is in",
        "[results.md](results.md); the same data as CSV is in [runs.csv](runs.csv).",
        "",
        "For each model and task group, one table with a row per task and variant (each row",
        "pools its 3 runs), then every run of each task.",
        "",
        "- **Functional**: did the user get what they asked for, working: the app runs and",
        "  the task's check.py passes (AppTest, or Chromium for brand-restyle). Share of",
        "  checks passed.",
        "- **Guidance**: does the code follow the skill's recommendations? All guidance",
        "  checks together: codified (a rule lint_app.py also enforces), held out, and",
        "  ty_check. [results.md](results.md) splits them; failed_checks below names each",
        "  one. Share of checks passed.",
        "- **Median tokens**: pi's total tokens per session (input, cached or not, and",
        "  output); the median of the 3 runs.",
        "",
        "## SKILL.md size per variant",
        "",
    ]
    lines += ["| Variant | Bytes |", "|---|---|"]
    for variant in sorted({r["variant"] for r in rows} or []):
        lines.append(f"| {variant} | {_skill_size(variant):,} |")
    columns = [
        "variant", "rep", "functional_passed", "guidance_passed", "failed_checks",
        "total_tokens", "requests", "verified_in_runtime", "minutes",
    ]  # fmt: skip
    groups = {
        p.parent.name: tomllib.loads(p.read_text())["group"]
        for p in (ROOT / "tasks").glob("*/task.toml")
    }
    for model in sorted({row["model"] for row in rows}):
        lines += ["", f"## Model: {model}"]
        model_rows = [row for row in rows if row["model"] == model]
        for group, variants in DESIGN.items():
            tasks = sorted({r["task"] for r in model_rows if groups[r["task"]] == group})
            lines += ["", f"### {TITLES[group]}"]
            lines += _per_task_table(model_rows, tasks, variants)
            for task in tasks:
                lines += ["", f"#### {task}", ""]
                lines.append("| " + " | ".join(columns) + " |")
                lines.append("|" + "---|" * len(columns))
                for variant in variants:
                    for row in model_rows:
                        if row["task"] == task and row["variant"] == variant:
                            lines.append("| " + " | ".join(str(row[c]) for c in columns) + " |")
    (report / "runs.md").write_text("\n".join(lines) + "\n")
    print((report / "runs.md").read_text())


if __name__ == "__main__":
    main()
