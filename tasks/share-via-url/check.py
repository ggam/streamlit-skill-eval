"""Open the app from a link with a region in it and check that region is selected.

Usage: python check.py ENTRY   (run inside the agent's workspace)
Prints a JSON list of {"name", "kind", "passed", "detail"}.

Works whether the agent binds the widget to the URL or syncs st.query_params
by hand, whatever names it uses (see apptest_helpers.links_to).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness"))

import apptest_helpers as h  # noqa: E402

NAMES = ["link_opens_selected_region"]


def main() -> None:
    entry = str(Path(sys.argv[1]).resolve())
    results: list[dict] = []
    try:
        at = h.run(entry)
        picker = h.widget_offering(at, h.REGIONS)
        if picker is None:
            raise LookupError("no widget offers the regions")
        picker.set_value("North")
        at.run()
        links = h.links_to(at, picker, "North")
        opened = False
        for query in links:
            shown = h.widget_offering(h.run(entry, query), h.REGIONS)
            if shown is not None and shown.value in ("North", ["North"]):
                opened = True
                break
        results.append(
            h.check("link_opens_selected_region", opened, f"none of these opens North: {links}")
        )
    except Exception as error:  # noqa: BLE001 - fail what didn't get a result
        results = h.failed(NAMES, error, results)
    h.report(results)


if __name__ == "__main__":
    main()
