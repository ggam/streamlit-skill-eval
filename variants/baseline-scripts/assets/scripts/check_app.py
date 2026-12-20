"""Check a Streamlit app in one step: type check it, run it, and drive it.

Usage:
    python check_app.py APP.py [--query NAME=VALUE] [--page PAGE]
                               [--set KEY_OR_LABEL=VALUE] [--click KEY_OR_LABEL]
                               [--chat TEXT] ...

1. Runs `ty check` on the app's folder (skipped if ty isn't installed).
   pandas-stubs' `Timestamp | NaTType` diagnostics are left out: they flag
   code that is correct at runtime.
2. Runs the app headless with st.testing.v1.AppTest, with the given query
   parameters, then applies each --page, --set, --click and --chat in order,
   rerunning after each one, and stops at the first exception.
   --page switches to another page (URL path, title, or file), keeping
   Session State and the query parameters. --set values are parsed as JSON
   when they parse (numbers, true, ["a", "b"]), else taken as text. --chat
   sends a message through st.chat_input.
3. In a multipage app (st.navigation or a pages/ folder), runs every page once
   on its own, and lists each page with its URL path.
4. Tries every input widget on the last page once with another value, each in
   a fresh session, and reports the ones that make the app raise.
5. Prints OK or FAILED, the problems, then a short summary of the last page:
   widgets, metrics, tables, chat messages, Session State, and the URL a user
   would copy (query parameters the app wrote, and widgets bound with
   bind="query-params").

Exit code 0 when the app type checks and runs without an exception, 1 when it
doesn't, 2 for a usage error. Needs no server, port, or cleanup.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

MAX_TEXT = 60
MAX_WIDGETS_TRIED = 15
# pandas-stubs types some pandas results as `Timestamp | NaTType`, so correct
# code fails ty. The eval's harness drops the same diagnostics.
TY_FALSE_POSITIVE = re.compile(r"NaTType")
CLICKABLE = ("button", "form_submit_button")
NOT_TRIED = (*CLICKABLE, "download_button", "chat_input", "file_uploader", "camera_input")


def _short(value: Any, limit: int = MAX_TEXT) -> str:
    text = " ".join(str(value).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _type_check(folder: Path) -> list[str]:
    ty = shutil.which("ty")
    if ty is None:
        return []
    result = subprocess.run(
        [ty, "check", "--python", sys.prefix, "--output-format", "concise", "."],
        cwd=folder,
        capture_output=True,
        text=True,
        check=False,
    )
    errors = [
        line
        for line in result.stdout.splitlines()
        if "error[" in line and not TY_FALSE_POSITIVE.search(line)
    ]
    return [f"ty: {line}" for line in errors[:20]]


def _parse_value(raw: str, current: Any) -> Any:
    """JSON when it parses; for list-valued widgets, also `a, b` or `[a, b]`."""
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        value = raw
    if isinstance(current, list | tuple) and not isinstance(value, list):
        if isinstance(value, str):
            items = value.strip().removeprefix("[").removesuffix("]").split(",")
            return [item.strip().strip("'\"") for item in items if item.strip()]
        return [value]
    return value


def _walk(node: Any) -> list[Any]:
    out = [node]
    for child in getattr(node, "children", {}).values():
        out += _walk(child)
    return out


def _nodes(at: Any) -> list[Any]:
    return _walk(at.main) + _walk(at.sidebar) + _walk(at.bottom)


def _widgets(at: Any) -> list[Any]:
    from streamlit.testing.v1.element_tree import Widget

    return [n for n in _nodes(at) if isinstance(n, Widget)]


def _label(widget: Any) -> str:
    return str(getattr(widget, "label", "") or getattr(widget, "placeholder", "") or "")


def _describe(widget: Any) -> str:
    key = getattr(widget, "key", None)
    return f"{widget.type} {_label(widget)!r}" + (f" key={key}" if key else "")


def _find_widget(at: Any, name: str, *, kinds: tuple[str, ...] = ()) -> Any:
    """By key, then label (exact, then partial), then type (`pills`, `st.pills`)."""
    # Quotes typed around a name (--click '"Reset filters"') aren't part of it.
    name = name.strip().strip("'\"")
    with contextlib.suppress(Exception):
        widget = at.get_by_key(name)
        if widget is not None:
            return widget
    widgets = _widgets(at)
    if kinds:
        widgets = [w for w in widgets if w.type in kinds or isinstance(w.value, bool)]
    lowered = name.lower()
    kind = lowered.removeprefix("st.")
    for match in (
        lambda w: _label(w).lower() == lowered,
        lambda w: lowered in _label(w).lower(),
        lambda w: w.type == kind,
    ):
        found = [w for w in widgets if match(w)]
        if found:
            return found[0]
    listed = "; ".join(_describe(w) for w in widgets) or "none"
    raise LookupError(f"no widget {name!r}; widgets on this page: {listed}")


CONTAINERS = ("popover", "expander", "tab", "dialog")


def _container(at: Any, name: str) -> str | None:
    """The type of a popover, expander, tab or dialog labelled name, if any."""
    name = name.strip().strip("'\"").lower()
    for node in _nodes(at):
        kind = getattr(node, "type", "")
        if kind not in CONTAINERS:
            continue
        label = getattr(node, "label", None)
        if label is None:
            label = getattr(getattr(getattr(node, "proto", None), kind, None), "label", "")
        if str(label or "").lower() == name:
            return kind
    return None


def _click(widget: Any) -> None:
    """Click a button, or flip a checkbox or toggle."""
    if widget.type in CLICKABLE:
        widget.click()
    elif isinstance(widget.value, bool):
        widget.set_value(not widget.value)
    else:
        raise TypeError(f"can't click {_describe(widget)}; use --set")


def _exceptions(at: Any, app: Path) -> list[str]:
    """Each exception, with the last line of the app's own code it went through."""
    problems = []
    frame = re.compile(r'File "([^"]+)", line (\d+)')
    for exc in at.exception:
        stack = "\n".join(exc.stack_trace or [])
        where = ""
        for match in frame.finditer(stack):
            path = Path(match.group(1))
            if path.is_relative_to(app.parent) and path.is_file():
                lines = path.read_text().splitlines()
                code = lines[int(match.group(2)) - 1].strip()
                rel = path.relative_to(app.parent)
                where = f" at {rel}:{match.group(2)}: {_short(code)}"
        # One line per problem: some messages span several lines.
        message = " ".join(str(exc.message).split())
        problems.append(f"exception: {message}{where}")
    return problems


def _pages(at: Any, app: Path) -> list[dict[str, str]]:
    """The pages the last run registered, with their URL paths and files."""
    registry = getattr(at, "_registered_pages", None) or {}
    pages = []
    for info in registry.values():
        script = info.get("script_path")
        file = ""
        if script:
            path = Path(str(script))
            file = (
                str(path.relative_to(app.parent)) if path.is_relative_to(app.parent) else str(path)
            )
        pages.append(
            {
                "title": str(info.get("page_name") or ""),
                "url": "/" + str(info.get("url_pathname") or ""),
                "file": file,
            }
        )
    return pages


def _find_page(pages: list[dict[str, str]], name: str) -> dict[str, str]:
    name = name.strip().strip("'\"")
    wanted = "/" + name.lstrip("/")
    for match in (
        lambda p: p["url"] == wanted,
        lambda p: p["url"].lower() == wanted.lower(),
        lambda p: p["title"].lower() == name.lower(),
        lambda p: p["file"] == name or Path(p["file"]).stem == name,
    ):
        found = [p for p in pages if match(p) and p["file"]]
        if found:
            return found[0]
    listed = ", ".join(f"{p['title']} ({p['url']})" for p in pages) or "none"
    raise LookupError(f"no page {name!r} (pages: {listed})")


def _other_value(widget: Any) -> tuple[bool, Any]:
    """A different value a user could pick, or (False, None) if there is none."""
    value = widget.value
    if isinstance(value, bool):
        return True, not value
    options = [o for o in getattr(widget, "options", None) or []]
    if options:
        if isinstance(value, list | tuple):
            pick = [options[0]] if list(value) != [options[0]] else options[:2]
            return list(pick) != list(value), pick
        others = [o for o in options if str(o) != str(value)]
        return bool(others), (others[-1] if others else None)
    if widget.type == "number_input" and isinstance(value, int | float):
        top = getattr(widget, "max", None)
        return True, value - 1 if top is not None and value >= top else value + 1
    if widget.type == "slider" and isinstance(value, int | float):
        low, high = getattr(widget, "min", None), getattr(widget, "max", None)
        if low is not None and high is not None and low != high:
            return True, high if value != high else low
    if widget.type in ("text_input", "text_area"):
        return True, "check"
    return False, None


def _url(at: Any) -> str:
    """The query string a user would copy: what the app wrote, plus bound widgets."""
    params = {name: at.query_params[name] for name in at.query_params}
    for widget in _widgets(at):
        bound = getattr(getattr(widget, "proto", None), "query_param_key", "")
        if bound:
            params[bound] = widget.value
    if not params:
        return ""
    parts = []
    for name, value in params.items():
        values = value if isinstance(value, list | tuple) else [value]
        parts += [f"{name}={v}" for v in values]
    return "?" + "&".join(parts)


def _summary(at: Any) -> list[str]:
    from streamlit.testing.v1.element_tree import Widget

    lines = []
    widgets = _widgets(at)
    for widget in widgets[:20]:
        value = "" if widget.type in NOT_TRIED else getattr(widget, "value", None)
        shown = f" = {_short(value)}" if value not in ("", None) else ""
        lines.append(f"  {_describe(widget)}{shown}")
    if len(widgets) > 20:
        lines.append(f"  … {len(widgets) - 20} more widgets")
    lines += [f"  metric {m.label!r} = {_short(m.value)}" for m in at.metric]
    for node in [n for n in _nodes(at) if getattr(n, "type", "") in ("dataframe", "table")][:3]:
        value = getattr(node, "value", None)
        shape = getattr(value, "shape", None)
        if shape is None:
            continue
        columns = ", ".join(str(c) for c in list(value.columns)[:6])
        first = value.head(2).to_dict("records") if shape[0] else []
        lines.append(f"  {node.type} {shape[0]} rows x {shape[1]} cols [{_short(columns)}]")
        lines += [f"    {_short(row, 100)}" for row in first]
    for message in list(at.chat_message)[-4:]:
        said = " ".join(m.value for m in message.markdown) or "(no text)"
        lines.append(f"  chat {message.name}: {_short(said, 100)}")
    for kind in ("error", "warning", "success", "info"):
        lines += [f"  st.{kind}: {_short(e.value)}" for e in getattr(at, kind)]
    state = {
        k: v
        for k, v in at.session_state.to_dict().items()
        if not str(k).startswith(("$$", "FormSubmitter"))
    }
    if state:
        shown = ", ".join(f"{k}={_short(v, 30)}" for k, v in list(state.items())[:10])
        lines.append(f"  session_state: {shown}")
    if url := _url(at):
        lines.append(f"  url: {url}")
    counts: dict[str, int] = {}
    for node in _nodes(at):
        kind = getattr(node, "type", "")
        if kind and not isinstance(node, Widget) and kind not in ("main", "sidebar", "bottom"):
            counts[kind] = counts.get(kind, 0) + 1
    if counts:
        lines.append("  elements: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    texts = [t.value for t in at.title] + [h.value for h in at.header]
    texts += [s.value for s in at.subheader] + [c.value for c in at.caption]
    texts += [m.value for m in at.markdown]
    if texts:
        lines.append("  text: " + " | ".join(_short(t) for t in texts[:8]))
    return lines


def _fresh(app: Path, query: list[str], page: dict[str, str] | None, timeout: float) -> Any:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(app), default_timeout=timeout)
    for item in query:
        name, _, value = item.partition("=")
        at.query_params[name] = value
    at.run()
    if page is not None and not at.exception:
        at.switch_page(page["file"])
        at.run()
    return at


def _locate(
    at: Any, app: Path, name: str, pages: list[dict[str, str]], kinds: tuple[str, ...] = ()
) -> tuple[Any, dict[str, str] | None]:
    """The widget on this page, or else on another page, switching to it."""
    try:
        return _find_widget(at, name, kinds=kinds), None
    except LookupError as missing:
        for other in pages if len(pages) > 1 else []:
            at.switch_page(other["file"])
            at.run()
            with contextlib.suppress(LookupError):
                widget = _find_widget(at, name, kinds=kinds)
                return widget, other
        raise missing


def _try_widgets(
    app: Path, query: list[str], page: dict[str, str] | None, timeout: float, final: Any
) -> tuple[int, list[str]]:
    """Each input widget once with another value, in a fresh session."""
    targets = [w for w in _widgets(final) if w.type not in NOT_TRIED][:MAX_WIDGETS_TRIED]
    tried, problems = 0, []
    for target in targets:
        try:
            at = _fresh(app, query, page, timeout)
            same = [w for w in _widgets(at) if w.type == target.type]
            key = getattr(target, "key", None)
            widget = next((w for w in same if key and w.key == key), None) or next(
                (w for w in same if _label(w) == _label(target)), None
            )
            if widget is None:
                continue
            ok, value = _other_value(widget)
            if not ok:
                continue
            widget.set_value(value)
            at.run()
        except Exception:  # noqa: BLE001, S112 - AppTest can't drive this widget; skip it
            continue
        tried += 1
        problems += [
            f"{p} [after setting {_describe(target)} to {_short(value, 30)}]"
            for p in _exceptions(at, app)
        ]
    return tried, problems


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("app", type=Path)
    parser.add_argument("--query", action="append", default=[], metavar="NAME=VALUE")
    for flag, metavar in (
        ("set", "KEY_OR_LABEL=VALUE"),
        ("click", "KEY_OR_LABEL"),
        ("page", "PAGE"),
        ("chat", "TEXT"),
    ):
        parser.add_argument(
            f"--{flag}",
            dest="actions",
            action="append",
            type=lambda s, kind=flag: (kind, s),
            metavar=metavar,
        )
    parser.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args()

    app = args.app.resolve()
    if not app.is_file():
        print(f"FAILED\n  no such file: {args.app}")
        return 2

    problems = _type_check(app.parent)

    # Exceptions are reported below; Streamlit's own tracebacks would repeat
    # them. Set before importing Streamlit, which reads it from the config.
    os.environ["STREAMLIT_LOGGER_LEVEL"] = "critical"
    import streamlit.logger
    from streamlit.testing.v1 import AppTest

    streamlit.logger.set_log_level("critical")
    at = AppTest.from_file(str(app), default_timeout=args.timeout)
    for item in args.query:
        name, _, value = item.partition("=")
        at.query_params[name] = value
    actions = args.actions or []
    steps = ["first run"]
    pages: list[dict[str, str]] = []
    page: dict[str, str] | None = None
    raised = False
    notes: list[str] = []
    try:
        at.run()
        found = _exceptions(at, app)
        problems += [f"{p} [first run]" for p in found]
        raised = bool(found)
        pages = _pages(at, app)
        for kind, raw in actions:
            if raised:
                break
            steps.append(f"{kind} {raw}")
            if kind == "page":
                page = _find_page(_pages(at, app) or pages, raw)
                at.switch_page(page["file"])
            elif kind == "set":
                name, _, value = raw.partition("=")
                widget, moved = _locate(at, app, name, pages)
                page = moved or page
                if moved:
                    notes.append(
                        f"{steps[-1]!r}: widget is on page {moved['title']}; switched there first"
                    )
                widget.set_value(_parse_value(value, widget.value))
            elif kind == "chat":
                if not at.chat_input:
                    raise LookupError("no st.chat_input on this page")
                at.chat_input[0].set_value(raw)
            elif container := _container(at, raw):
                # Checks see every container's content; nothing to open.
                notes.append(f"{container} {raw!r} needs no click: its widgets are reachable")
                steps[-1] += " (not a widget)"
                continue
            else:
                widget, moved = _locate(at, app, raw, pages, kinds=CLICKABLE)
                page = moved or page
                if moved:
                    notes.append(
                        f"{steps[-1]!r}: widget is on page {moved['title']}; switched there first"
                    )
                _click(widget)
            at.run()
            found = _exceptions(at, app)
            problems += [f"{p} [after {steps[-1]}]" for p in found]
            raised = bool(found)
    except Exception as error:  # noqa: BLE001 - report anything the run raises
        problems.append(f"{type(error).__name__}: {error} [at {steps[-1]}]")
        raised = True
    skipped = len(actions) - (len(steps) - 1)
    if raised and skipped > 0:
        problems.append(f"skipped {skipped} remaining steps: fix the exception above first")

    # Every page once on its own, from a fresh session: a page the steps never
    # open still has to run.
    for each in pages if len(pages) > 1 else []:
        try:
            visit = _fresh(app, [], each, args.timeout)
            problems += [f"{p} [page {each['title']}]" for p in _exceptions(visit, app)]
        except Exception as error:  # noqa: BLE001 - report anything the run raises
            problems.append(f"{type(error).__name__}: {error} [page {each['title']}]")

    tried = 0
    if not raised:
        tried, found = _try_widgets(app, args.query, page, args.timeout, at)
        problems += found

    runs = f"{len(steps)} steps: {', '.join(steps)}"
    extra = []
    if len(pages) > 1:
        extra.append(f"{len(pages)} pages")
    if tried:
        extra.append(f"{tried} widgets tried with another value")
    print(
        "FAILED" if problems else "OK",
        f"({runs}" + (f"; {', '.join(extra)}" if extra else "") + ")",
    )
    shown: set[str] = set()
    for problem in problems:
        message = problem.rsplit(" [", 1)[0]
        if message not in shown:
            shown.add(message)
            print(f"  {problem}")
    for note in notes:
        print(f"  note: {note}")
    if len(pages) > 1:
        print("  pages: " + ", ".join(f"{p['title']} {p['url']}" for p in pages))
    print("\n".join(_summary(at)))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
