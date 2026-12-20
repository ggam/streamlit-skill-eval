"""Check the report is still complete and no longer slow.

Usage: python check.py ENTRY   (run inside the agent's workspace)
Prints a JSON list of {"name", "kind", "passed", "detail"}.

analytics.py keeps its real latency (read_orders 1.5 s, forecast and
segment_customers 1 s each): the fixture takes about 3.7 s for every rerun.
Its functions are wrapped to count calls, whatever the app does with them.

Sections the app renders only when opened (tabs or expanders with
on_change="rerun", toggles, a segmented control in place of tabs) are opened
before looking for them, so lazy loading, which the request invites, never
fails a check.
"""

from __future__ import annotations

import hashlib
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness"))
sys.path.insert(0, str(Path.cwd()))

import apptest_helpers as h  # noqa: E402
from streamlit.runtime.state.common import user_key_from_element_id  # noqa: E402

NAMES = [
    "every_section_kept",
    "every_analysis_still_runs",
    "data_read_once",
    "note_rerun_fast",
    "filter_change_fast",
    "filter_revisit_fast",
]
CALLS: Counter[str] = Counter()
NOTE_LIMIT_S = 1.0  # the fixture: about 3.7 s
FILTER_LIMIT_S = 1.6  # one model call (1 s) fits, two in a row (2 s) don't; the fixture: 3.6 s
REVISIT_LIMIT_S = 1.0  # a view seen before


def _count_calls() -> None:
    import analytics

    for name in ("read_orders", "forecast", "segment_customers"):
        original = getattr(analytics, name)

        def wrapper(*args, _name=name, _original=original, **kwargs):
            CALLS[_name] += 1
            return _original(*args, **kwargs)

        wrapper.__name__ = original.__name__
        wrapper.__qualname__ = original.__qualname__
        wrapper.__module__ = original.__module__
        wrapper.__doc__ = original.__doc__
        setattr(analytics, name, wrapper)


def _hidden_states(at) -> list[tuple[str, str]]:
    """Widget states with no visible widget: lazy tabs, expanders, popovers."""
    visible = {getattr(w, "id", None) for w in h.widgets(at)}
    state = at.session_state._state._state  # noqa: SLF001 - AppTest has no public way
    return [
        # A keyed widget is set through its key, an unkeyed one through its ID.
        (user_key_from_element_id(w.id) or w.id, w.WhichOneof("value"))
        for w in state.get_widget_states()
        if w.id not in visible and w.WhichOneof("value") in ("bool_value", "string_value")
    ]


def _views(entry: str):
    """Runs that between them show every section, opened however the app hides it."""
    at = h.run(entry)
    yield at
    labels = [t.label for t in at.tabs]
    hidden = _hidden_states(at)
    toggles = [w for w in h.widgets(at) if w.type in ("toggle", "checkbox")]
    opened = h.run(entry)
    for wid, kind in hidden:
        if kind == "bool_value":
            opened.session_state[wid] = True
    for toggle in [w for w in h.widgets(opened) if w.type in ("toggle", "checkbox")]:
        toggle.set_value(True)
    if hidden or toggles:
        opened.run()
        yield opened
    for label in labels:
        tab_run = h.run(entry)
        for wid, kind in _hidden_states(tab_run):
            if kind == "string_value":
                tab_run.session_state[wid] = label
        tab_run.run()
        yield tab_run
    # A segmented control, radio or pills that switches between sections.
    switches = [
        w for w in h.widgets(at)
        if w.type in ("button_group", "radio") and 2 <= len(h.options(w)) <= 6
    ]  # fmt: skip
    for index, _ in enumerate(switches):
        for option in h.options(switches[index]):
            switch_run = h.run(entry)
            target = [
                w for w in h.widgets(switch_run)
                if w.type in ("button_group", "radio") and 2 <= len(h.options(w)) <= 6
            ][index]  # fmt: skip
            try:
                target.set_value([option] if h.is_multi(target) else option)
            except Exception:  # noqa: BLE001 - can't drive it
                continue
            if h.rerun(switch_run):
                yield switch_run


def _notes(at):
    return next(
        (w for w in h.widgets(at) if w.type in ("text_area", "text_input")),
        None,
    )


def _timed(at) -> float:
    start = time.perf_counter()
    at.run()
    return time.perf_counter() - start


def _submit_if_in_form(at, widget) -> None:
    """A note typed in a form is sent with its submit button."""
    form_id = getattr(widget.proto, "form_id", "")
    if not form_id:
        return
    for button in at.get("button"):
        if getattr(button.proto, "form_id", "") == form_id:
            button.click()
            return


def main() -> None:
    entry = str(Path(sys.argv[1]).resolve())
    results: list[dict] = []
    try:
        _count_calls()
        # Distinct elements over every view: a metric shown in each view counts once.
        elements: set[tuple[str, str]] = set()
        exceptions: list[str] = []
        for at in _views(entry):
            exceptions += h.errors(at)
            for node in h.nodes(at):
                kind = getattr(node, "type", "")
                if h._CHART.search(kind):  # noqa: SLF001
                    kind = "chart"
                proto = getattr(node, "proto", None)
                body = proto.SerializeToString() if hasattr(proto, "SerializeToString") else b""
                elements.add((kind, hashlib.md5(body).hexdigest()))
        seen = Counter(kind for kind, _ in elements)
        if exceptions:
            raise RuntimeError(exceptions[0])
        need = {"metric": 4, "chart": 2, "dataframe": 3, "download_button": 1}
        missing = {k: f"{seen[k]}/{n}" for k, n in need.items() if seen[k] < n}
        notes_found = seen["text_area"] + seen["text_input"] >= 1
        results.append(
            h.check(
                "every_section_kept",
                not missing and notes_found,
                f"short of: {missing}; notes field: {notes_found}",
            )
        )
        analyses = {k: CALLS[k] for k in ("read_orders", "forecast", "segment_customers")}
        results.append(
            h.check(
                "every_analysis_still_runs",
                all(analyses.values()),
                f"calls while opening every section: {analyses}",
            )
        )

        # One user session: open, type a note, change the region, change it back.
        CALLS.clear()
        at = h.run(entry)
        notes = _notes(at)
        if notes is None:
            raise LookupError("no notes field")
        notes.set_value("Check the East numbers")
        _submit_if_in_form(at, notes)
        note_s = _timed(at)
        results.append(
            h.check("note_rerun_fast", note_s <= NOTE_LIMIT_S, f"{note_s:.2f} s after a note")
        )
        region = h.widget_offering(at, ["East", "West"])
        if region is None:
            raise LookupError("no region filter")
        before = region.value
        region.set_value(["East"] if h.is_multi(region) else "East")
        _submit_if_in_form(at, region)
        filter_s = _timed(at)
        results.append(
            h.check(
                "filter_change_fast",
                filter_s <= FILTER_LIMIT_S,
                f"{filter_s:.2f} s after picking a region",
            )
        )
        region = h.widget_offering(at, ["East", "West"])
        region.set_value(before)
        _submit_if_in_form(at, region)
        revisit_s = _timed(at)
        results.append(
            h.check(
                "filter_revisit_fast",
                revisit_s <= REVISIT_LIMIT_S,
                f"{revisit_s:.2f} s going back to the first view",
            )
        )
        results.append(
            h.check(
                "data_read_once",
                CALLS["read_orders"] <= 1,
                f"read_orders called {CALLS['read_orders']} times in one session",
            )
        )
    except Exception as error:  # noqa: BLE001 - every check still gets a result
        results = h.failed(NAMES, error, results)
    h.report(results)


if __name__ == "__main__":
    main()
