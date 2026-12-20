"""Helpers for the tasks' check scripts, which drive an app with AppTest.

The scripts look for widgets by what they offer (their options), not by label
or key, so they work whatever the agent named things.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

os.environ.setdefault("STREAMLIT_LOGGER_LEVEL", "critical")

from streamlit.testing.v1 import AppTest  # noqa: E402
from streamlit.testing.v1.element_tree import Widget  # noqa: E402

REGIONS = ["North", "South", "East", "West"]
CATEGORIES = ["Hardware", "Software", "Services", "Training"]
_CHART = re.compile(r"chart|plotly|imgs")


def run(entry: str, query: dict[str, Any] | None = None, timeout: float = 60) -> AppTest:
    at = AppTest.from_file(entry, default_timeout=timeout)
    for name, value in (query or {}).items():
        at.query_params[name] = value
    return at.run()


def nodes(at: AppTest) -> list[Any]:
    out: list[Any] = []

    def walk(node: Any) -> None:
        out.append(node)
        for child in getattr(node, "children", {}).values():
            walk(child)

    walk(at.main)
    walk(at.sidebar)
    return out


def widgets(at: AppTest) -> list[Any]:
    return [n for n in nodes(at) if isinstance(n, Widget)]


def options(widget: Any) -> list[str]:
    return [str(o) for o in getattr(widget, "options", None) or []]


def widget_offering(at: AppTest, values: list[str]) -> Any:
    """The first widget whose options include every one of values."""
    for widget in widgets(at):
        if set(values) <= set(options(widget)):
            return widget
    return None


def is_multi(widget: Any) -> bool:
    return isinstance(widget.value, list | tuple)


SELECTION = {
    "selectbox", "multiselect", "radio", "button_group", "select_slider", "date_input",
    "slider", "checkbox", "toggle",
}  # fmt: skip


def pick_other(widget: Any) -> bool:
    """Pick a different option in a single-choice widget; False if it can't be driven.

    With a format_func, AppTest shows only the formatted labels, and setting a
    label fails. A selectbox can still be driven by position; other widgets
    are skipped, so a check never fails an app for the checker's limits.
    """
    if widget.type == "selectbox" and widget.index is not None and len(widget.options) > 1:
        widget.select_index(0 if widget.index != 0 else 1)
        return True
    others = [o for o in options(widget) if o != str(widget.value)]
    if not others:
        return False
    try:
        widget.set_value(others[-1])
    except Exception:  # noqa: BLE001 - see the docstring
        return False
    return True


def rerun(at: AppTest) -> bool:
    """Rerun after driving a widget; False if AppTest itself fails.

    The app's own errors are in at.exception and don't raise. An error raised
    here is AppTest failing to drive the widget (for example a selectbox whose
    format_func maps keys to labels), so the caller skips that widget.
    """
    try:
        at.run()
    except Exception:  # noqa: BLE001 - see the docstring
        return False
    return True


def links_to(at: AppTest, widget: Any, value: Any) -> list[dict[str, Any]]:
    """Query parameters that should reopen the app with widget set to value.

    Call after picking value. An app that writes st.query_params by hand shows
    its URL in at.query_params, so replaying it is the link a user would copy,
    whatever names and format the app chose. AppTest doesn't write widgets
    bound with bind="query-params" back to the URL; for those, the parameter
    is the widget's key.
    """
    written = {name: at.query_params[name] for name in at.query_params}
    names = [getattr(widget, "key", None), "region", "regions"]
    candidates = [written] if written else []
    candidates += [{**written, name: value} for name in names if name]
    unique: list[dict[str, Any]] = []
    for candidate in candidates:
        if candidate not in unique:
            unique.append(candidate)
    return unique


def charts(at: AppTest) -> int:
    return sum(1 for n in nodes(at) if _CHART.search(getattr(n, "type", "")))


def errors(at: AppTest) -> list[str]:
    return [e.message for e in at.exception]


def check(name: str, passed: bool, detail: str = "", kind: str = "functional") -> dict[str, Any]:
    return {"name": name, "kind": kind, "passed": passed, "detail": "" if passed else detail}


def report(results: list[dict[str, Any]]) -> None:
    print(json.dumps(results))


def failed(names: list[str], error: Exception, done: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fail every check that didn't get a result because of error."""
    seen = {r["name"] for r in done}
    detail = f"{type(error).__name__}: {error}"
    return done + [check(n, False, detail) for n in names if n not in seen]
