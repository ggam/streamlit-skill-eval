"""Drive the modernized multipage app with AppTest and check what the request asked for.

Usage: python check.py ENTRY   (run inside the agent's workspace)
Prints a JSON list of {"name", "kind", "passed", "detail"}.

The request: the Sales page crashed after the upgrade; fix it, modernize the
app, and keep every page, filter and setting working, including bookmarked
links such as the Sales page filtered to one region (`/Sales?region=West`).

Pages are found through the pages AppTest registers on the first run, whether
the app keeps the old pages/ folder or moves to st.navigation, so every check
works whatever the agent named the files. A page that moved to another URL is
still found by its title, so a lost URL fails only the URL check.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness"))

import apptest_helpers as h  # noqa: E402
from streamlit import deprecation_util  # noqa: E402

NAMES = [
    "every_page_runs",
    "no_deprecation_warnings",
    "bookmarked_page_urls_kept",
    "region_filter_changes_sales",
    "region_bookmark_opens_view",
    "currency_setting_reaches_sales",
    "inventory_category_filter_works",
    "legacy_pages_folder_removed",
]
# The URL paths the old pages/ files had (Streamlit matches them exactly).
OLD_URLS = ["Sales", "Inventory", "Settings"]
CURRENCIES = ["USD", "EUR", "GBP"]


class _Deprecations:
    """Collect the deprecation warnings Streamlit logs while the pages run.

    Every deprecation goes through deprecation_util's logger (shown in the
    browser only with showErrorDetails="full"); these are the warnings the
    user complained about. Streamlit resets its loggers' levels when it runs,
    so the logger's warning method is wrapped instead of adding a handler.
    """

    def __init__(self) -> None:
        self.messages: list[str] = []
        logger = deprecation_util._LOGGER  # noqa: SLF001 - the only place they all pass
        original = logger.warning

        def warning(msg: object, *args: object, **kwargs: object) -> None:
            first = str(msg).strip().splitlines()[0]
            if first not in self.messages:
                self.messages.append(first)
            original(msg, *args, **kwargs)

        logger.warning = warning  # type: ignore[method-assign]


DEPRECATIONS = _Deprecations()


def _pages(at) -> list[dict]:
    return list(at._registered_pages.values())  # noqa: SLF001 - no public API for it


def _find(pages: list[dict], name: str) -> dict | None:
    """The page at the old URL, or else the one with that title."""
    for match in (
        lambda p: p.get("url_pathname") == name,
        lambda p: str(p.get("url_pathname", "")).lower() == name.lower(),
        lambda p: name.lower() in str(p.get("page_name", "")).lower(),
    ):
        found = [p for p in pages if match(p) and p.get("script_path")]
        if found:
            return found[0]
    return None


def _open(at, entry: str, page: dict):
    rel = os.path.relpath(page["script_path"], os.path.dirname(entry))
    return at.switch_page(rel).run()


def _metrics(at) -> list[str]:
    return [f"{m.label}={m.value}" for m in at.metric]


def _fingerprint(at) -> list[str]:
    """What the page shows: metrics, text, and the shape of every table."""
    out = _metrics(at)
    for node in h.nodes(at):
        kind = getattr(node, "type", "")
        if kind in ("dataframe", "table"):
            value = getattr(node, "value", None)
            out.append(f"{kind}:{getattr(value, 'shape', None)}")
        elif kind in ("markdown", "warning", "info", "error", "success", "caption", "text"):
            out.append(f"{kind}:{getattr(node, 'value', '')}")
    return out


def _set(widget, value: str) -> None:
    widget.set_value([value] if h.is_multi(widget) else value)


def main() -> None:
    entry = str(Path(sys.argv[1]).resolve())
    results: list[dict] = []
    legacy = [p for p in (Path(entry).parent / "pages").glob("*.py")]
    results.append(
        h.check(
            "legacy_pages_folder_removed",
            not legacy,
            f"pages/ still holds {len(legacy)} Python files",
            kind="guidance",
        )
    )
    try:
        at = h.run(entry)
        pages = _pages(at)

        broken = []
        for page in pages:
            if not page.get("script_path"):
                continue
            _open(at, entry, page)
            if at.exception:
                broken.append(f"{page.get('page_name')}: {h.errors(at)[0][:200]}")
        results.append(
            h.check(
                "every_page_runs",
                len(pages) >= 4 and not broken,
                f"{len(pages)} pages; failing: {broken}",
            )
        )

        results.append(
            h.check(
                "no_deprecation_warnings",
                not DEPRECATIONS.messages,
                f"{len(DEPRECATIONS.messages)} warnings: {DEPRECATIONS.messages}",
            )
        )

        urls = [p.get("url_pathname") for p in pages]
        lost = [u for u in OLD_URLS if u not in urls]
        results.append(
            h.check("bookmarked_page_urls_kept", not lost, f"lost {lost}; pages at {urls}")
        )

        sales = _find(pages, "Sales")
        if sales is None:
            raise RuntimeError("no Sales page")
        _open(at, entry, sales)
        before = _metrics(at)
        region = h.widget_offering(at, h.REGIONS)
        if region is None:
            results.append(h.check("region_filter_changes_sales", False, "no region filter"))
            results.append(h.check("region_bookmark_opens_view", False, "no region filter"))
        else:
            _set(region, "West")
            at.run()
            west = _metrics(at)
            results.append(
                h.check(
                    "region_filter_changes_sales",
                    not at.exception and west != before,
                    f"metrics unchanged after picking West: {west}",
                )
            )
            # A bookmark from the old app: /Sales?region=West.
            linked = h.run(entry, {"region": "West"})
            _open(linked, entry, _find(_pages(linked), "Sales") or sales)
            shown = h.widget_offering(linked, h.REGIONS)
            opened = (
                not linked.exception
                and shown is not None
                and shown.value in ("West", ["West"])
                and _metrics(linked) == west
            )
            results.append(
                h.check(
                    "region_bookmark_opens_view",
                    opened,
                    f"?region=West shows {getattr(shown, 'value', None)!r}, "
                    f"metrics {_metrics(linked)} (expected {west})",
                )
            )

        settings = _find(pages, "Settings")
        at = h.run(entry)
        if settings is None:
            results.append(h.check("currency_setting_reaches_sales", False, "no Settings page"))
        else:
            _open(at, entry, settings)
            currency = h.widget_offering(at, CURRENCIES)
            if currency is None:
                results.append(
                    h.check("currency_setting_reaches_sales", False, "no currency setting")
                )
            else:
                _set(currency, "EUR")
                at.run()
                _open(at, entry, sales)
                shown = " ".join(_metrics(at))
                results.append(
                    h.check(
                        "currency_setting_reaches_sales",
                        not at.exception and ("€" in shown or "EUR" in shown),
                        f"Sales after choosing EUR: {shown or h.errors(at)}",
                    )
                )

        inventory = _find(pages, "Inventory")
        at = h.run(entry)
        if inventory is None:
            results.append(h.check("inventory_category_filter_works", False, "no Inventory page"))
        else:
            _open(at, entry, inventory)
            before = _fingerprint(at)
            category = h.widget_offering(at, h.CATEGORIES)
            if category is None:
                results.append(
                    h.check("inventory_category_filter_works", False, "no category filter")
                )
            else:
                _set(category, "Hardware")
                at.run()
                after = _fingerprint(at)
                results.append(
                    h.check(
                        "inventory_category_filter_works",
                        not at.exception and after != before,
                        f"page unchanged after picking Hardware only: {after[:6]}",
                    )
                )
    except Exception as error:  # noqa: BLE001 - fail what didn't get a result
        results = h.failed(NAMES, error, results)
    h.report(sorted(results, key=lambda r: NAMES.index(r["name"])))


if __name__ == "__main__":
    main()
