"""Check the app shows what was asked, and that its filters don't crash it.

Usage: python check.py ENTRY   (run inside the agent's workspace)
Prints a JSON list of {"name", "kind", "passed", "detail"}.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness"))

import apptest_helpers as h  # noqa: E402

NAMES = ["headline_kpis", "revenue_over_time", "breakdowns", "filters_work"]
SELECTION = {"selectbox", "multiselect", "radio", "button_group", "select_slider"}


def main() -> None:
    entry = str(Path(sys.argv[1]).resolve())
    results: list[dict] = []
    try:
        at = h.run(entry)
        if at.exception:
            raise RuntimeError(h.errors(at)[0])
        metrics = len(at.metric)
        results.append(h.check("headline_kpis", metrics >= 2, f"{metrics} metrics"))
        charts = h.charts(at)
        results.append(h.check("revenue_over_time", charts >= 1, "no chart"))
        # A breakdown by region and one by category: charts or tables.
        tables = len(at.dataframe) + len(at.table)
        results.append(
            h.check("breakdowns", charts + tables >= 3, f"{charts} charts, {tables} tables")
        )
        # Change every selection widget, one at a time, from a fresh run.
        problems = []
        for index, widget in enumerate(w for w in h.widgets(at) if w.type in SELECTION):
            fresh = h.run(entry)
            target = [w for w in h.widgets(fresh) if w.type in SELECTION][index]
            if not h.options(target):
                continue
            if h.is_multi(target):
                try:
                    target.set_value([target.options[0]])
                except Exception:  # noqa: BLE001 - can't drive it; see h.pick_other
                    continue
            elif not h.pick_other(target):
                continue
            if not h.rerun(fresh):
                continue
            if fresh.exception:
                problems.append(f"{widget.label!r}: {h.errors(fresh)[0]}")
        results.append(h.check("filters_work", not problems, "; ".join(problems)))
    except Exception as error:  # noqa: BLE001 - fail what didn't get a result
        results = h.failed(NAMES, error, results)
    h.report(results)


if __name__ == "__main__":
    main()
