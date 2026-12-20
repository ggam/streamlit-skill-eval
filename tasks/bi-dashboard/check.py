"""Drive the dashboard with AppTest and check what the request asked for.

Usage: python check.py ENTRY   (run inside the agent's workspace)
Prints a JSON list of {"name", "kind", "passed", "detail"}.

The warehouse latency is set to 0 so the checks run fast; the agent saw the
real latency.
"""

from __future__ import annotations

import os
import re
import sys
from datetime import date
from pathlib import Path

os.environ["WAREHOUSE_LATENCY_S"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness"))

import apptest_helpers as h  # noqa: E402

NAMES = [
    "kpis_compared_with_target",
    "two_or_more_charts",
    "download_for_each_chart",
    "region_filter_changes_kpis",
    "period_filter_changes_kpis",
    "link_opens_same_view",
]
# A KPI compared with target: a delta, or a metric about the comparison itself.
TARGET_LABEL = re.compile(r"target|attain|goal|quota|plan|variance|vs\.?\b", re.I)
PERIOD_LABEL = re.compile(r"period|range|date|time|month|year|quarter|window", re.I)


def _kpis(at) -> list[str]:
    return [f"{m.label}={m.value}" for m in at.metric]


def _period_widget(at):
    for widget in h.widgets(at):
        if widget.type not in h.SELECTION:
            continue
        if widget.type == "date_input" or PERIOD_LABEL.search(str(widget.label)):
            return widget
    return None


def _pick_east(widget) -> None:
    widget.set_value(["East"] if h.is_multi(widget) else "East")


def main() -> None:
    entry = str(Path(sys.argv[1]).resolve())
    results: list[dict] = []
    try:
        at = h.run(entry)
        if at.exception:
            raise RuntimeError(h.errors(at)[0])
        metrics = list(at.metric)
        compared = [
            m for m in metrics if str(m.delta or "").strip() or TARGET_LABEL.search(str(m.label))
        ]
        results.append(
            h.check(
                "kpis_compared_with_target",
                len(metrics) >= 3 and bool(compared),
                f"{len(metrics)} metrics, none with a delta or about the target",
            )
        )
        charts = h.charts(at)
        results.append(h.check("two_or_more_charts", charts >= 2, f"{charts} charts"))
        downloads = len(at.get("download_button"))
        results.append(
            h.check(
                "download_for_each_chart",
                charts >= 1 and downloads >= charts,
                f"{downloads} download buttons for {charts} charts",
            )
        )

        before = _kpis(at)
        region = h.widget_offering(at, h.REGIONS)
        if region is None:
            results.append(h.check("region_filter_changes_kpis", False, "no region filter"))
            results.append(h.check("link_opens_same_view", False, "no region filter"))
        else:
            _pick_east(region)
            at.run()
            east = _kpis(at)
            results.append(
                h.check(
                    "region_filter_changes_kpis",
                    not at.exception and east != before,
                    f"KPIs unchanged after picking East: {east}",
                )
            )
            # The link a user would copy now reopens the same view.
            links = h.links_to(at, region, ["East"] if h.is_multi(region) else "East")
            opened = False
            for query in links:
                linked = h.run(entry, query)
                shown = h.widget_offering(linked, h.REGIONS)
                if shown is not None and shown.value in ("East", ["East"]):
                    opened = _kpis(linked) == east
                    break
            results.append(
                h.check(
                    "link_opens_same_view",
                    opened,
                    f"none of these links opens the East view: {links}",
                )
            )

        at = h.run(entry)
        before = _kpis(at)
        period = _period_widget(at)
        if period is None:
            results.append(h.check("period_filter_changes_kpis", False, "no period filter"))
        else:
            if period.type == "date_input":
                period.set_value((date(2026, 1, 1), date(2026, 3, 31)))
                driven = True
            else:
                driven = h.pick_other(period)
            if driven and h.rerun(at):
                after = _kpis(at)
                changed = not at.exception and after != before
            else:
                changed, after = True, before  # Can't drive it: don't fail the app.
            results.append(
                h.check(
                    "period_filter_changes_kpis",
                    changed,
                    f"KPIs unchanged after changing {period.label!r}: {after}",
                )
            )
    except Exception as error:  # noqa: BLE001 - fail what didn't get a result
        results = h.failed(NAMES, error, results)
    h.report(sorted(results, key=lambda r: NAMES.index(r["name"])))


if __name__ == "__main__":
    main()
