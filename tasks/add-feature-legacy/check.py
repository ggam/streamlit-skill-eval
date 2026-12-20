"""Pick two categories and check their chart and the download are there.

Usage: python check.py ENTRY   (run inside the agent's workspace)
Prints a JSON list of {"name", "kind", "passed", "detail"}.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness"))

import apptest_helpers as h  # noqa: E402

NAMES = ["pick_several_categories", "category_chart_shown", "download_rows"]


def main() -> None:
    results: list[dict] = []
    try:
        at = h.run(str(Path(sys.argv[1]).resolve()))
        picker = h.widget_offering(at, h.CATEGORIES)
        if picker is None or not h.is_multi(picker):
            what = "no widget offers the four categories" if picker is None else (
                f"{picker.type} {picker.label!r} picks only one category"
            )
            results.append(h.check("pick_several_categories", False, what))
        else:
            picker.set_value(["Hardware", "Software"])
            at.run()
            results.append(
                h.check("pick_several_categories", not at.exception, str(h.errors(at)))
            )
        # The fixture already has one chart; the new section adds at least one.
        results.append(
            h.check("category_chart_shown", h.charts(at) >= 2, f"{h.charts(at)} charts")
        )
        downloads = len(at.get("download_button"))
        results.append(h.check("download_rows", downloads >= 1, "no download button"))
    except Exception as error:  # noqa: BLE001 - fail what didn't get a result
        results = h.failed(NAMES, error, results)
    h.report(results)


if __name__ == "__main__":
    main()
