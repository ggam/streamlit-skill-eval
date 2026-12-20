"""Rerun every check on saved runs, after the checks change.

Usage: python3 harness/rescore.py [--model DIR] [--tasks T ...] [--jobs N]

Rewrites the "checks" of each runs/<model>/<variant>/<task>/r<n>/result.json
from its saved workspace: the app is run with AppTest, type checked, and
driven by the task's check script, as at the end of a run. Sessions and
metrics are not touched. Runs whose sandbox failed before pi started are
skipped, like the harness skips them.
"""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))

import checks  # noqa: E402
import run  # noqa: E402


def rescore(result_path: Path) -> str:
    result = json.loads(result_path.read_text())
    task_dir = ROOT / "tasks" / result["task"]
    spec = tomllib.loads((task_dir / "task.toml").read_text())
    result["checks"] = checks.run(spec, result_path.parent / "workspace", run.CHECK_ENV, task_dir)
    result_path.write_text(json.dumps(result, indent=2))
    run._scrub_host_paths(result_path.parent)  # noqa: SLF001 - same scrubbing as a run
    passed = sum(c["passed"] for c in result["checks"])
    return f"{result_path.parent.relative_to(ROOT)}: {passed}/{len(result['checks'])}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", help="A folder in runs/, such as qwen--qwen4-35b-a3b.")
    parser.add_argument("--tasks", nargs="+")
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()

    base = ROOT / "runs" / (args.model or "")
    paths = [
        p
        for p in sorted(base.glob("**/r*/result.json"))
        if run._finished(p.parent)  # noqa: SLF001
        and (not args.tasks or p.parent.parent.name in args.tasks)
        # Runs of tasks since removed from tasks/ are left as they are.
        and (ROOT / "tasks" / p.parent.parent.name / "task.toml").exists()
    ]
    print(f"Rescoring {len(paths)} runs.", flush=True)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for line in pool.map(rescore, paths):
            print(line, flush=True)


if __name__ == "__main__":
    main()
