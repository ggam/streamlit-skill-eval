"""Write report/results.md: the results per task group and model, from runs/.

Simple tasks compare no-skill, baseline and scripts-only; complex tasks
compare baseline and baseline-scripts (each task's `group` in task.toml).

Two steps per group and model: quality first, then cost. Cost only matters
where quality held, so the cost table is per task and the quality section
names the tasks where it didn't.

- Quality: runs where every functional check passed (a crash fails several
  checks at once; this counts it once), then functional and guidance checks
  summed over every run. Guidance splits into codified (`codified = true` in
  task.toml: a rule lint_app.py also enforces) and held out; ty_check is
  reported on its own. Then every check that failed in some run, and in how
  many runs of each variant.
- Cost: pi's totalTokens summed over the session (input, cached or not, and
  output), recomputed from the saved session. Per task, the median over the
  repetitions and its ratio to baseline's median. No average across tasks:
  the tasks differ too much in size for one to mean anything.

Usage: python3 harness/results.py
"""

from __future__ import annotations

import json
import statistics
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))

import session_metrics  # noqa: E402

DESIGN = {
    "simple": ["no-skill", "baseline", "scripts-only"],
    "complex": ["baseline", "baseline-scripts"],
}
REFERENCE = "baseline"
TITLES = {
    "simple": "Simple tasks: no skill, the shipped skill, and the scripts alone",
    "complex": "Complex tasks: the shipped skill, and the skill with the scripts",
}
KINDS = {"f": "functional", "c": "codified", "h": "held out", "t": "ty"}


def _run(path: Path, codified: set[str]) -> dict:
    result = json.loads(path.read_text())
    counts = {key: [0, 0] for key in KINDS}
    kinds: dict[str, str] = {}
    failed: list[str] = []
    for check in result["checks"]:
        if check.get("kind") == "functional":
            key = "f"
        elif check["name"] == "ty_check":
            key = "t"
        else:
            key = "c" if check["name"] in codified else "h"
        kinds[check["name"]] = key
        counts[key][0] += check["passed"]
        counts[key][1] += 1
        if not check["passed"]:
            failed.append(check["name"])
    sessions = sorted((path.parent / "session").rglob("*.jsonl"))
    metrics = session_metrics.from_session(sessions[0]) if sessions else {}
    return {
        **counts,
        "working": counts["f"][0] == counts["f"][1],
        "tokens": metrics.get("total_tokens") or 0,
        "failed": failed,
        "kinds": kinds,
    }


def _k(tokens: float) -> str:
    return f"{tokens / 1e6:.1f}M" if tokens >= 1e6 else f"{tokens / 1e3:,.0f}k"


def _share(passed: int, total: int) -> str:
    return f"{passed}/{total} ({100 * passed / total:.0f}%)" if total else "-"


def _group(model: Path, tasks: list[str], variants: list[str], specs: dict) -> list[str]:
    runs: dict[tuple[str, str], list[dict]] = {}
    for variant in variants:
        for task in tasks:
            codified = {c["name"] for c in specs[task].get("checks", []) if c.get("codified")}
            runs[variant, task] = [
                _run(p, codified)
                for p in sorted((model / variant / task).glob("r*/result.json"))
            ]

    out = [
        f"{len(tasks)} tasks, 3 runs each; runs per variant: "
        + ", ".join(f"{v} {sum(len(runs[v, t]) for t in tasks)}" for v in variants)
        + ".",
        "",
        "#### 1. Quality",
        "",
        "| Variant | Runs fully working | Functional | Codified guidance | Held-out guidance | ty_check |",
        "|---|---|---|---|---|---|",
    ]
    for variant in variants:
        all_runs = [r for t in tasks for r in runs[variant, t]]
        sums = {key: [sum(r[key][i] for r in all_runs) for i in (0, 1)] for key in KINDS}
        out.append(
            f"| {variant} "
            f"| {_share(sum(r['working'] for r in all_runs), len(all_runs))} "
            + "".join(f"| {_share(*sums[key])} " for key in ("f", "c", "h", "t"))
            + "|"
        )

    out += [
        "",
        "Every check that failed in some run, and in how many runs of each variant:",
        "",
        "| Task | Check | Kind | " + " | ".join(variants) + " |",
        "|---|---|---|" + "---|" * len(variants),
    ]
    for task in tasks:
        kinds: dict[str, str] = {}
        for variant in variants:
            for r in runs[variant, task]:
                kinds.update(r["kinds"])
        names = sorted(
            {name for v in variants for r in runs[v, task] for name in r["failed"]},
            key=lambda name: (list(KINDS).index(kinds[name]), name),
        )
        for name in names:
            cells = []
            for variant in variants:
                rs = runs[variant, task]
                fails = sum(name in r["failed"] for r in rs)
                cells.append(f"{fails}/{len(rs)}" if fails else "")
            out.append(
                f"| {task} | `{name}` | {KINDS[kinds[name]]} | " + " | ".join(cells) + " |"
            )

    median = {key: statistics.median(r["tokens"] for r in rs) for key, rs in runs.items() if rs}
    out += [
        "",
        "#### 2. Cost",
        "",
        "Median tokens per run, per task, and the ratio to baseline:",
        "",
        "| Task | " + " | ".join(variants) + " |",
        "|---|" + "---|" * len(variants),
    ]
    for task in tasks:
        cells = []
        for variant in variants:
            cell = _k(median[variant, task])
            if variant != REFERENCE:
                cell += f" ({median[variant, task] / median[REFERENCE, task]:.2f}×)"
            cells.append(cell)
        out.append(f"| {task} | " + " | ".join(cells) + " |")
    out.append("")
    out.append(
        "; ".join(
            f"{variant} cheaper than baseline on "
            f"{sum(median[variant, t] < median[REFERENCE, t] for t in tasks)}/{len(tasks)} tasks"
            for variant in variants
            if variant != REFERENCE
        )
        + "."
    )
    return out


def main() -> None:
    specs = {
        p.parent.name: tomllib.loads(p.read_text()) for p in sorted((ROOT / "tasks").glob("*/task.toml"))
    }
    models = sorted(p for p in (ROOT / "runs").iterdir() if p.is_dir())
    out = [
        "<!-- Generated from runs/ by harness/results.py; don't edit by hand. -->",
        "",
        "# Results",
        "",
        "The goal is to cut the skill's cost while keeping its quality. So for each task",
        "group and model, quality comes first: did the variant pass the same checks as",
        "baseline, and if not, on which tasks? Cost is then compared task by task; where",
        "quality didn't hold, the lower cost doesn't count as a saving.",
        "",
        "Each task ran 3 times per variant and model. With so few runs, a difference of one",
        "or two checks is noise; a check that fails in most runs of one variant and none of",
        "another is not.",
        "",
        "- **Runs fully working**: runs where every functional check passed (a crash fails",
        "  several checks at once; here it counts once).",
        "- **Functional, codified guidance, held-out guidance, ty_check**: checks passed,",
        "  summed over every run (see [tasks/README.md](../tasks/README.md)). Codified",
        "  guidance checks test a rule `lint_app.py` also enforces, so a variant with the",
        "  lint is expected to pass them; held-out ones test what the lint doesn't cover.",
        "- **Tokens**: pi's `totalTokens` summed over the session (input, cached or not, and",
        "  output); per task, the median of the 3 runs.",
        "",
        "Every run behind these tables, task by task: [runs.md](runs.md).",
    ]
    for model in models:
        out += ["", f"## {model.name.replace('--', '/', 1)}"]
        for group, variants in DESIGN.items():
            tasks = [t for t, s in specs.items() if s["group"] == group]
            out += ["", f"### {TITLES[group]}", ""]
            out += _group(model, tasks, variants, specs)
    (ROOT / "report" / "results.md").write_text("\n".join(out) + "\n")
    print("report/results.md written")


if __name__ == "__main__":
    main()
