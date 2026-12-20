"""Lint a Streamlit app against the skill's recommendations, from the source only.

Usage:
    python lint_app.py [PATH ...] [--base REF] [--all]

Checks the Python files under each PATH (default: the current folder) for
patterns the skill recommends against: deprecated and removed APIs, missing
`alt=` and labels, script loops, hand-written URL sync, replaced packages,
and older patterns with a current API (st.card, st.pdf, st.write_stream...).
It never runs the app; check_app.py does that.

Only code you changed is reported: lines in `git diff` (against REF with
--base, else uncommitted changes) and files git doesn't track yet. Findings
in code you didn't change are counted, not listed; --all lists them too.
Outside a git repository every file is reported.

Each finding is one line: file:line, `error` or `warn`, the rule, what to do,
and the reference that explains it. Errors are things the skill states as
rules; warnings are preferences ("unless the app needs otherwise").

Exit code 1 when there are errors in the reported code, else 0.
"""

from __future__ import annotations

import argparse
import ast
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

MAX_LISTED = 30
# The skill's references, when the script sits in a skill's assets/scripts.
REFERENCES = Path(__file__).resolve().parents[2] / "references"


@dataclass
class Finding:
    file: Path
    line: int
    end: int
    level: str
    rule: str
    message: str
    ref: str

    def show(self, root: Path) -> str:
        where = f"{_rel(self.file, root)}:{self.line}" if self.line else _rel(self.file, root)
        pointer = f" (references/{self.ref})" if (REFERENCES / self.ref).is_file() else ""
        return f"{where}: {self.level}[{self.rule}] {self.message}{pointer}"


def _rel(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


# --- What the rules know -------------------------------------------------

ALT_ELEMENTS = {
    "line_chart", "bar_chart", "area_chart", "scatter_chart", "altair_chart",
    "vega_lite_chart", "plotly_chart", "echarts_chart", "pyplot", "image", "map",
    "pydeck_chart", "iframe", "pdf", "video", "audio", "dataframe", "data_editor", "table",
}  # fmt: skip
GENERIC_ALT = {
    "chart", "line chart", "bar chart", "area chart", "scatter chart", "scatter plot",
    "image", "picture", "graph", "plot", "table", "dataframe", "map", "data",
}  # fmt: skip
INPUTS = {
    "text_input", "text_area", "number_input", "selectbox", "multiselect", "radio",
    "checkbox", "toggle", "slider", "select_slider", "date_input", "time_input",
    "datetime_input", "color_picker", "file_uploader", "camera_input", "audio_input",
    "pills", "segmented_control",
}  # fmt: skip
BUTTONS = {"button", "download_button", "link_button", "form_submit_button", "page_link"}
TAKES_ICON = BUTTONS | {"popover", "expander", "text_input", "number_input", "selectbox"}
ALERTS = {"info", "success", "warning", "error"}
CHART_FAMILY = {
    "echarts_chart": "ECharts",
    "line_chart": "built-in charts", "bar_chart": "built-in charts",
    "area_chart": "built-in charts", "scatter_chart": "built-in charts",
    "altair_chart": "Altair/Vega-Lite", "vega_lite_chart": "Altair/Vega-Lite",
    "plotly_chart": "Plotly", "pyplot": "Matplotlib",
}  # fmt: skip
REMOVED = {
    "experimental_rerun": "st.rerun",
    "experimental_get_query_params": "st.query_params",
    "experimental_set_query_params": "st.query_params",
    "cache": "st.cache_data or st.cache_resource",
    "experimental_memo": "st.cache_data",
    "experimental_singleton": "st.cache_resource",
    "experimental_data_editor": "st.data_editor",
    "experimental_dialog": "st.dialog",
    "experimental_fragment": "st.fragment",
    "experimental_user": "st.user",
    "experimental_connection": "st.connection",
    "beta_columns": "st.columns",
    "beta_expander": "st.expander",
    "beta_container": "st.container",
}
REPLACED_PACKAGES = {
    "streamlit_autorefresh": "@st.fragment(run_every=...) or st.set_page_config(run_every=...)",
    "st_aggrid": "st.dataframe, or st.data_editor for editing",
    "streamlit_folium": "st.map or st.pydeck_chart",
    "streamlit_option_menu": "st.navigation, or st.segmented_control within a page",
    "extra_streamlit_components": "st.context.cookies",
    "streamlit_searchbox": "st.selectbox, or st.text_input(live=True)",
    "streamlit_echarts": "st.echarts_chart",
    "st_keyup": "st.text_input(..., live=True)",
    "streamlit_keyup": "st.text_input(..., live=True)",
}
RAW_CONNECTORS = {"sqlite3", "psycopg2", "psycopg", "pymysql", "mysql", "snowflake"}
SENSITIVE = re.compile(r"(api_?key|token|secret|password|passwd|credential)", re.I)
NON_DATASET_SERIES = {"graph", "sankey", "tree", "treemap", "sunburst", "gauge", "themeRiver"}
SHOWS_DATA = {*CHART_FAMILY, "dataframe", "table", "metric", "data_editor", "map", "pydeck_chart"}
EMOJI = re.compile("[\U0001f300-\U0001faff\u2600-\u27bf\u2b50\u2b06\u2194-\u21aa]")
RATING = re.compile("[👍👎⭐★☆]")


def _name(node: ast.AST) -> str:
    """`st.sidebar.button` -> "st.sidebar.button"; anything else -> ""."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _name(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    if isinstance(node, ast.Call):
        return _name(node.func)
    return ""


def _attr(call: ast.Call) -> str:
    return call.func.attr if isinstance(call.func, ast.Attribute) else ""


def _kw(call: ast.Call, name: str) -> ast.expr | None:
    return next((k.value for k in call.keywords if k.arg == name), None)


def _text(node: ast.AST | None) -> str | None:
    """A literal string, or the literal parts of an f-string."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(
            v.value for v in node.values if isinstance(v, ast.Constant) and isinstance(v.value, str)
        )
    return None


def _label(call: ast.Call) -> ast.expr | None:
    return call.args[0] if call.args else _kw(call, "label")


def _is_true(node: ast.AST | None) -> bool:
    return isinstance(node, ast.Constant) and node.value is True


# --- The rules ------------------------------------------------------------


class Linter(ast.NodeVisitor):
    def __init__(self, path: Path, tree: ast.Module) -> None:
        self.path = path
        self.findings: list[Finding] = []
        self.loop_depth = 0
        self.cached = 0
        self.empties: set[str] = set()
        self.chart_families: dict[str, int] = {}
        self.bound_keys: dict[str, int] = {}
        self.manual_keys: dict[str, int] = {}
        self.form_depth = 0
        self.sidebar_depth = 0
        self.tree = tree

    def add(self, node: ast.AST, level: str, rule: str, message: str, ref: str) -> None:
        line = getattr(node, "lineno", 0)
        self.findings.append(
            Finding(
                self.path,
                line,
                getattr(node, "end_lineno", line) or line,
                level,
                rule,
                message,
                ref,
            )
        )

    # Imports: components.v1, replaced packages, internal modules.
    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self._module(node, alias.name)
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        module = node.module or ""
        self._module(node, module)
        if module == "streamlit.components" and any(a.name == "v1" for a in node.names):
            self._module(node, "streamlit.components.v1")
        self.generic_visit(node)

    def _module(self, node: ast.AST, module: str) -> None:
        top = module.split(".")[0]
        if top in RAW_CONNECTORS and (
            top != "snowflake" or module.startswith("snowflake.connector")
        ):
            self.add(
                node,
                "warn",
                "raw-connector",
                "read SQL databases and Snowflake through st.connection and conn.query(..., ttl=...)",
                "performance.md",
            )
        if module.startswith("streamlit.components.v1"):
            self.add(
                node,
                "error",
                "components-v1",
                "st.components.v1 is deprecated; use st.html for HTML, st.iframe for a URL, or st.components.v2 for a component",
                "best-practices.md",
            )
        elif top in REPLACED_PACKAGES:
            self.add(
                node,
                "warn",
                "replaced-package",
                f"{top}: Streamlit covers this natively with {REPLACED_PACKAGES[top]}",
                "third-party-components.md",
            )
        elif re.match(r"streamlit\.(elements|runtime|delta_generator)", module):
            self.add(
                node,
                "warn",
                "internal-import",
                "import Streamlit-owned types from streamlit.typing, not internal modules",
                "api-reference.md",
            )

    # Attribute access: removed APIs.
    def visit_Attribute(self, node: ast.Attribute) -> None:
        if isinstance(node.value, ast.Name) and node.value.id == "st" and node.attr in REMOVED:
            self.add(
                node,
                "error",
                "removed-api",
                f"st.{node.attr} was removed; use {REMOVED[node.attr]}",
                "api-reference.md",
            )
        self.generic_visit(node)

    # Loops: constant keys, placeholders updated in a loop, while True.
    def visit_For(self, node: ast.For) -> None:
        self.loop_depth += 1
        self.generic_visit(node)
        self.loop_depth -= 1

    def visit_While(self, node: ast.While) -> None:
        if _is_true(node.test):
            self.add(
                node,
                "error",
                "script-loop",
                "don't loop the script; use @st.fragment(run_every=...) for live updates",
                "best-practices.md",
            )
        self.loop_depth += 1
        self.generic_visit(node)
        self.loop_depth -= 1

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        for decorator in node.decorator_list:
            if _name(decorator).endswith("cache_data"):
                kwargs = (
                    {k.arg for k in decorator.keywords}
                    if isinstance(decorator, ast.Call)
                    else set()
                )
                if not kwargs & {"ttl", "max_entries", "max_size"}:
                    self.add(
                        decorator,
                        "warn",
                        "cache-no-limit",
                        "st.cache_data is unbounded by default; usually set one limit, ttl= for data that changes",
                        "performance.md",
                    )
        cached = any(
            "cache_data" in _name(d) or "cache_resource" in _name(d) for d in node.decorator_list
        )
        self.cached += cached
        self.generic_visit(node)
        self.cached -= cached

    visit_AsyncFunctionDef = visit_FunctionDef  # type: ignore[assignment]

    def visit_Assign(self, node: ast.Assign) -> None:
        value = node.value
        if isinstance(value, ast.Call) and _name(value.func) == "st.empty":
            self.empties.update(t.id for t in node.targets if isinstance(t, ast.Name))
        # st.query_params["x"] = ... / st.query_params.x = ...
        for target in node.targets:
            owner = target.value if isinstance(target, ast.Subscript | ast.Attribute) else None
            if owner is not None and _name(owner) == "st.query_params":
                key = _text(target.slice) if isinstance(target, ast.Subscript) else target.attr  # type: ignore[union-attr]
                self.manual_keys.setdefault(key or "", node.lineno)
                self.add(
                    node,
                    "warn",
                    "manual-query-params",
                    'sync a widget to the URL with key= and bind="query-params" instead of writing st.query_params',
                    "session-state.md",
                )
        # st.session_state.df = st.data_editor(st.session_state.df)
        if isinstance(value, ast.Call) and _attr(value) == "data_editor" and value.args:
            target_src = ast.unparse(node.targets[0])
            if (
                target_src.startswith("st.session_state")
                and ast.unparse(value.args[0]) == target_src
            ):
                self.add(
                    node,
                    "error",
                    "data-editor-loop",
                    "assigning st.data_editor back to its own input makes every other edit disappear; give it a key= and use the returned value",
                    "data-display.md",
                )
        self.generic_visit(node)

    def visit_With(self, node: ast.With) -> None:
        for item in node.items:
            call = item.context_expr
            if (
                isinstance(call, ast.Call)
                and _attr(call) == "container"
                and _is_true(_kw(call, "border"))
            ):
                first = node.body[0] if node.body else None
                if isinstance(first, ast.Expr) and isinstance(first.value, ast.Call):
                    inner = first.value
                    heading = _attr(inner) in ("header", "subheader") or (
                        _attr(inner) == "markdown"
                        and (_text(_label(inner)) or "").lstrip().startswith("#")
                    )
                    if heading:
                        self.add(
                            node,
                            "warn",
                            "container-heading",
                            'for a titled panel use st.card("Title") instead of a bordered container with a heading',
                            "layouts.md",
                        )
        names = [_name(i.context_expr) for i in node.items]
        is_form = any(n.endswith(".form") or n == "st.form" for n in names)
        is_sidebar = any(n == "st.sidebar" for n in names)
        for item in node.items:
            call = item.context_expr
            if isinstance(call, ast.Call) and _attr(call) == "popover":
                calls = [
                    s.value
                    for s in node.body
                    if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call)
                ]
                if (
                    len(calls) >= 2
                    and len(calls) == len(node.body)
                    and all(_attr(c) == "button" for c in calls)
                ):
                    self.add(
                        node,
                        "warn",
                        "popover-buttons",
                        "for a button that opens one-shot actions use st.menu_button, not a popover of buttons",
                        "layouts.md",
                    )
            if isinstance(call, ast.Call) and _attr(call) == "spinner":
                inner = [
                    n
                    for s in node.body
                    for n in ast.walk(s)
                    if isinstance(n, ast.Call) and _attr(n) in SHOWS_DATA
                ]
                if inner:
                    self.add(
                        node,
                        "warn",
                        "spinner-not-skeleton",
                        "for charts, tables and metrics that load, prefer with st.skeleton(height=...) over st.spinner",
                        "performance.md",
                    )
        self.form_depth += is_form
        self.sidebar_depth += is_sidebar
        self.generic_visit(node)
        self.form_depth -= is_form
        self.sidebar_depth -= is_sidebar

    def visit_Compare(self, node: ast.Compare) -> None:
        sides = [node.left, *node.comparators]
        password = any(
            isinstance(s, ast.Call)
            and _attr(s) == "text_input"
            and (_text(_kw(s, "type")) == "password")
            for s in sides
        )
        if password and any(_text(s) is not None for s in sides):
            self.add(
                node,
                "error",
                "password-gate",
                "a password compared to a literal isn't authentication; use st.login",
                "authentication.md",
            )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        self._medium_call(node)
        self._low_call(node)

    def _medium_call(self, node: ast.Call) -> None:
        name, attr = _name(node.func), _attr(node)
        streamlit_call = (
            name.startswith("st.")
            or name.count(".") == 1
            and not name.startswith(("pd.", "np.", "df.", "os.", "re.", "json."))
        )
        if not streamlit_call:
            return
        if (
            attr in ("markdown", "write", "caption")
            and _is_true(_kw(node, "unsafe_allow_html"))
            and not re.search(
                r"<(style|img|video|audio|iframe|embed)",
                " ".join(_text(a) or "" for a in node.args).lower(),
            )
        ):
            self.add(
                node,
                "warn",
                "unsafe-html",
                "prefer native Streamlit elements over custom HTML; use st.html only when no element fits",
                "markdown.md",
            )
        label = (
            _text(_label(node))
            if attr in INPUTS | BUTTONS | {"title", "header", "subheader"}
            else None
        )
        if name == "st.Page":
            label = _text(_kw(node, "title"))
        words = [w for w in re.findall(r"[A-Za-z][A-Za-z']*", label or "")]
        if (
            len(words) >= 3
            and all(w[0].isupper() for w in words)
            and not all(w.isupper() for w in words)
        ):
            self.add(
                node,
                "warn",
                "title-case",
                "prefer sentence casing in titles and labels",
                "design.md",
            )
        if attr in CHART_FAMILY and attr != "echarts_chart":
            self.add(
                node,
                "warn",
                "not-echarts",
                f"prefer st.echarts_chart for new charts (st.{attr} only for a quick look, or a feature ECharts lacks)",
                "charts.md",
            )
        if attr == "echarts_chart" and node.args and isinstance(node.args[0], ast.Dict):
            option = node.args[0]
            keys = [_text(k) for k in option.keys if k is not None]
            if "dataset" not in keys and "series" in keys:
                series = option.values[keys.index("series")]
                items = series.elts if isinstance(series, ast.List) else [series]
                inline = False
                for item in items:
                    if isinstance(item, ast.Dict):
                        ikeys = [_text(k) for k in item.keys if k is not None]
                        kind = _text(item.values[ikeys.index("type")]) if "type" in ikeys else None
                        if "data" in ikeys and kind not in NON_DATASET_SERIES:
                            inline = True
                if inline:
                    self.add(
                        node,
                        "warn",
                        "echarts-inline-data",
                        "pass ECharts data as a dataframe in dataset.source, not lists in series.data",
                        "charts.md",
                    )
        if attr == "checkbox" and not self.form_depth:
            self.add(
                node,
                "warn",
                "checkbox-setting",
                "for a setting that changes the app use st.toggle; keep st.checkbox for forms",
                "selection-widgets.md",
            )
        if attr == "data_editor":
            config = _kw(node, "column_config")
            if (
                config is not None
                and "CheckboxColumn" in ast.unparse(config)
                and _kw(node, "disabled") is not None
            ):
                self.add(
                    node,
                    "warn",
                    "editor-selection",
                    "for row selection use st.dataframe(on_select=...), not a data editor checkbox column",
                    "data-display.md",
                )
        config = _kw(node, "column_config")
        if attr in ("dataframe", "data_editor") and isinstance(config, ast.Dict):
            for key, value in zip(config.keys, config.values):
                if (
                    isinstance(value, ast.Constant)
                    and value.value is None
                    and SENSITIVE.search(_text(key) or "")
                ):
                    self.add(
                        node,
                        "warn",
                        "hidden-sensitive-column",
                        "a hidden column is still sent to the browser; drop sensitive columns before display",
                        "best-practices.md",
                    )
        if attr in SHOWS_DATA - {"metric"} and (
            self.sidebar_depth or name.startswith("st.sidebar.")
        ):
            self.add(
                node,
                "warn",
                "sidebar-main-content",
                "keep main content (tables, charts) out of the sidebar",
                "layouts.md",
            )
        if (
            name == "st.write"
            and len(node.args) == 1
            and not node.keywords
            and _text(node.args[0]) is not None
        ):
            self.add(
                node,
                "warn",
                "write-text",
                "use the explicit element (st.markdown, st.caption, st.text) instead of st.write for text",
                "text-display.md",
            )
        if attr == "graphviz_chart":
            self.add(
                node,
                "warn",
                "graphviz",
                "prefer st.mermaid_chart for diagrams unless you need Graphviz layouts",
                "charts.md",
            )

    def _low_call(self, node: ast.Call) -> None:
        name, attr = _name(node.func), _attr(node)
        streamlit_call = (
            name.startswith("st.")
            or name.count(".") == 1
            and not name.startswith(("pd.", "np.", "df.", "os.", "re.", "json."))
        )

        if any(k.arg == "use_container_width" for k in node.keywords):
            self.add(
                node,
                "error",
                "use-container-width",
                'use_container_width is deprecated; use width="stretch" or width="content"',
                "layouts.md",
            )

        if streamlit_call and attr in ALT_ELEMENTS:
            alt = _kw(node, "alt")
            if alt is None:
                self.add(
                    node,
                    "warn",
                    "missing-alt",
                    f"st.{attr} needs a keyword alt= that states the takeaway",
                    "accessibility.md",
                )
            elif (_text(alt) or "").strip().lower() in GENERIC_ALT:
                self.add(
                    node,
                    "warn",
                    "generic-alt",
                    "alt= should state the takeaway, not the element type",
                    "accessibility.md",
                )
        if name == "st.logo" and _kw(node, "alt") is not None:
            self.add(node, "error", "logo-alt", "st.logo takes no alt=", "accessibility.md")

        label = _text(_label(node))
        if streamlit_call and (attr in INPUTS or attr in BUTTONS) and label is not None:
            icon = _kw(node, "icon")
            if label.strip() == "" and (attr in INPUTS or icon is None):
                self.add(
                    node,
                    "error",
                    "empty-label",
                    'give the widget a real label; hide it with label_visibility="collapsed"',
                    "accessibility.md",
                )
            elif attr in TAKES_ICON and (
                EMOJI.match(label.strip()) or label.strip().startswith(":material/")
            ):
                self.add(
                    node,
                    "warn",
                    "icon-in-label",
                    "pass the icon with icon= instead of typing it into the label",
                    "design.md",
                )
            elif EMOJI.search(label):
                self.add(
                    node,
                    "warn",
                    "emoji-label",
                    'prefer a Material Symbols icon (icon=":material/name:") over emojis in labels',
                    "best-practices.md",
                )
        if name == "st.Page":
            icon = _text(_kw(node, "icon")) or ""
            if not icon.startswith(":material/") or _kw(node, "help") is None:
                self.add(
                    node,
                    "warn",
                    "page-icon-help",
                    "give every st.Page a Material icon and a short help=",
                    "multipage-apps.md",
                )
            if EMOJI.search(_text(_kw(node, "title")) or ""):
                self.add(
                    node,
                    "warn",
                    "emoji-label",
                    "prefer a Material Symbols icon over emojis in page titles",
                    "best-practices.md",
                )

        if streamlit_call and attr in ALERTS and (label or "").lstrip().startswith("**"):
            self.add(
                node,
                "warn",
                "alert-headline",
                "pass the alert's headline as title= instead of a bold first line",
                "best-practices.md",
            )

        if attr in ("markdown", "html", "write", "caption") and streamlit_call:
            body = " ".join(t for t in (_text(a) for a in node.args) if t)
            low = body.lower()
            if ".block-container" in low:
                self.add(
                    node,
                    "warn",
                    "block-container-css",
                    "set page spacing with theme.paddingTop / paddingBottom in .streamlit/config.toml, not CSS",
                    "theme.md",
                )
            elif "<style" in low:
                self.add(
                    node,
                    "warn",
                    "custom-css",
                    "don't style the app with CSS unless the user asked; use .streamlit/config.toml",
                    "theme.md",
                )
            if ".pdf" in low and re.search(r"<(iframe|embed|object)", low):
                self.add(
                    node,
                    "warn",
                    "pdf-html",
                    "show PDFs with st.pdf, not an HTML embed",
                    "media-display.md",
                )
            elif re.search(r"<(img|video|audio)\b", low):
                self.add(
                    node,
                    "warn",
                    "media-html",
                    "use st.image, st.video or st.audio instead of raw HTML",
                    "media-display.md",
                )

        if self.cached and name == "st.connection":
            self.add(
                node,
                "error",
                "cached-connection",
                "st.connection is already cached; don't wrap it in st.cache_*",
                "performance.md",
            )

        if (
            name == "st.session_state.setdefault"
            and len(node.args) > 1
            and isinstance(node.args[1], ast.Call)
        ):
            self.add(
                node,
                "warn",
                "setdefault-loader",
                "setdefault(key, loader()) runs loader() on every rerun; use `if key not in st.session_state:`",
                "multipage-apps.md",
            )

        if attr in CHART_FAMILY and streamlit_call:
            family = CHART_FAMILY[attr]
            if family not in self.chart_families:
                if self.chart_families:
                    self.add(
                        node,
                        "warn",
                        "mixed-chart-libraries",
                        f"prefer one charting library per page; this page already uses {', '.join(self.chart_families)}",
                        "charts.md",
                    )
                self.chart_families[family] = node.lineno

        if name.endswith("create_engine") and "sqlalchemy" in name or name == "create_engine":
            self.add(
                node,
                "warn",
                "raw-connector",
                "read SQL databases through st.connection and conn.query(..., ttl=...)",
                "performance.md",
            )
        if attr == "disable_max_rows":
            self.add(
                node,
                "warn",
                "disable-max-rows",
                "Streamlit sends Altair data as Arrow; don't disable the row limit",
                "charts.md",
            )

        if streamlit_call and attr == "radio" and _is_true(_kw(node, "horizontal")):
            self.add(
                node,
                "warn",
                "horizontal-radio",
                "prefer st.segmented_control over st.radio(horizontal=True)",
                "selection-widgets.md",
            )

        options = node.args[1] if len(node.args) > 1 else _kw(node, "options")
        if (
            streamlit_call
            and attr in ("selectbox", "multiselect")
            and isinstance(options, ast.List | ast.Tuple)
            and 2 <= len(options.elts) <= 5
        ):
            alternative = (
                'st.pills(..., selection_mode="multi")'
                if attr == "multiselect"
                else "st.segmented_control"
            )
            self.add(
                node,
                "warn",
                "few-options-dropdown",
                f"keep 2-5 options visible with {alternative}",
                "selection-widgets.md",
            )
        if (
            streamlit_call
            and attr in ("segmented_control", "radio", "pills")
            and isinstance(options, ast.List | ast.Tuple)
        ):
            if any(RATING.search(_text(e) or "") for e in options.elts):
                self.add(
                    node,
                    "warn",
                    "rating-widget",
                    "use st.feedback for thumbs, faces or star ratings",
                    "selection-widgets.md",
                )

        if name in ("st.query_params.update", "st.query_params.from_dict"):
            self.add(
                node,
                "warn",
                "manual-query-params",
                'sync a widget to the URL with key= and bind="query-params" instead of writing st.query_params',
                "session-state.md",
            )
        if _text(_kw(node, "bind")) == "query-params" and (key := _text(_kw(node, "key"))):
            self.bound_keys.setdefault(key, node.lineno)

        key = _kw(node, "key")
        if self.loop_depth and isinstance(key, ast.Constant) and streamlit_call:
            self.add(
                node,
                "error",
                "constant-key-in-loop",
                'a fixed key= inside a loop repeats; derive it from a stable item id (key=f"done_{item.id}")',
                "best-practices.md",
            )

        if attr in ("query", "execute") and node.args:
            sql = node.args[0]
            interpolated = isinstance(sql, ast.JoinedStr) and any(
                isinstance(v, ast.FormattedValue) for v in sql.values
            )
            interpolated |= (
                isinstance(sql, ast.BinOp)
                and isinstance(sql.op, ast.Mod)
                and _text(sql.left) is not None
            )
            interpolated |= (
                isinstance(sql, ast.Call)
                and _attr(sql) == "format"
                and _text(sql.func.value) is not None
            )  # type: ignore[union-attr]
            if interpolated:
                self.add(
                    node,
                    "error",
                    "sql-interpolation",
                    "don't build SQL with string formatting; pass params=",
                    "best-practices.md",
                )

        if (
            streamlit_call
            and attr in ("dataframe", "data_editor")
            and node.args
            and ".style" in ast.unparse(node.args[0])
        ):
            self.add(
                node,
                "warn",
                "styler-dataframe",
                "format st.dataframe with column_config, not a pandas Styler",
                "data-display.md",
            )

        if (
            self.loop_depth
            and attr in ("markdown", "write", "text")
            and isinstance(node.func, ast.Attribute)
        ):
            if isinstance(node.func.value, ast.Name) and node.func.value.id in self.empties:
                self.add(
                    node,
                    "warn",
                    "placeholder-stream",
                    "stream text with st.write_stream instead of rewriting a placeholder in a loop",
                    "chat-ui.md",
                )
        self.generic_visit(node)

    # Rules that look at a whole body.
    def finish(self) -> None:
        self._module_rules()
        self._sleep_rerun(self.tree)
        self._button_columns()
        for key in self.bound_keys:
            if key in self.manual_keys:
                node = ast.Pass(lineno=self.manual_keys[key], end_lineno=self.manual_keys[key])
                self.add(
                    node,
                    "error",
                    "bind-and-manual",
                    f"{key!r} is bound with bind=; don't also write it through st.query_params",
                    "session-state.md",
                )

    def _module_rules(self) -> None:
        body = self.tree.body
        source = ast.unparse(self.tree)
        uses_streamlit = "streamlit" in source
        # Magic: a bare string or name on its own line (not the docstring).
        for index, stmt in enumerate(body):
            if isinstance(stmt, ast.Expr) and uses_streamlit:
                value = stmt.value
                docstring = index == 0 and isinstance(value, ast.Constant)
                if not docstring and (isinstance(value, ast.Name) or _text(value) is not None):
                    self.add(
                        stmt,
                        "warn",
                        "magic",
                        "magic output is for quick debugging; use an explicit element",
                        "text-display.md",
                    )
        # Module-level mutable state that the script mutates.
        mutable = {
            t.id
            for s in body
            if isinstance(s, ast.Assign)
            for t in s.targets
            if isinstance(t, ast.Name)
            and (
                isinstance(s.value, ast.Dict | ast.List)
                or (
                    isinstance(s.value, ast.Call) and _name(s.value.func) in ("dict", "list", "set")
                )
            )
        }
        if uses_streamlit and mutable:
            for node in ast.walk(self.tree):
                target = None
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr
                    in ("append", "update", "extend", "add", "insert", "pop", "clear")
                ):
                    target = node.func.value
                elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Subscript):
                    target = node.targets[0].value
                if isinstance(target, ast.Name) and target.id in mutable:
                    self.add(
                        node,
                        "warn",
                        "module-state",
                        f"{target.id} lives at module level and is shared by every user; keep per-user data in st.session_state",
                        "best-practices.md",
                    )
                    mutable.discard(target.id)
        # Hard-coded secrets.
        for node in ast.walk(self.tree):
            if (
                isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
            ):
                value = _text(node.value)
                if (
                    SENSITIVE.search(node.targets[0].id)
                    and value
                    and len(value) >= 8
                    and " " not in value
                ):
                    self.add(
                        node,
                        "warn",
                        "hardcoded-secret",
                        "read credentials from st.secrets, never from the source",
                        "best-practices.md",
                    )
        # Page files wrapped in a render function.
        if any(part in ("app_pages", "pages") for part in self.path.parts):
            defined = {s.name for s in body if isinstance(s, ast.FunctionDef)}
            calls = [s for s in body if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call)]
            others = [
                s
                for s in body
                if not isinstance(
                    s, ast.Import | ast.ImportFrom | ast.FunctionDef | ast.Expr | ast.Assign
                )
            ]
            if len(calls) == 1 and not others and _name(calls[0].value.func) in defined:
                self.add(
                    calls[0],
                    "warn",
                    "page-render-function",
                    "keep page files as direct scripts, not a function called at the bottom",
                    "best-practices.md",
                )
        # Navigation built from st.page_link without st.navigation.
        links = [
            n
            for n in ast.walk(self.tree)
            if isinstance(n, ast.Call) and _name(n.func) == "st.page_link"
        ]
        if len(links) >= 2 and "st.navigation" not in source:
            self.add(
                links[0],
                "warn",
                "page-link-nav",
                "build navigation with st.navigation and st.Page, not st.page_link in the page body",
                "multipage-apps.md",
            )

    def _sleep_rerun(self, tree: ast.AST) -> None:
        for node in ast.walk(tree):
            body = getattr(node, "body", None)
            if not isinstance(body, list):
                continue
            slept = None
            for stmt in body:
                src = ast.unparse(stmt) if isinstance(stmt, ast.Expr) else ""
                if re.match(r"time\.sleep\(|sleep\(", src):
                    slept = stmt
                elif slept is not None and src.startswith("st.rerun("):
                    self.add(
                        slept,
                        "error",
                        "script-loop",
                        "don't sleep and rerun the script; use @st.fragment(run_every=...)",
                        "best-practices.md",
                    )
                    slept = None

    def _button_columns(self) -> None:
        for node in ast.walk(self.tree):
            if not (
                isinstance(node, ast.Assign)
                and isinstance(node.value, ast.Call)
                and _attr(node.value) == "columns"
            ):
                continue
            target = node.targets[0]
            if not isinstance(target, ast.Tuple) or not all(
                isinstance(e, ast.Name) for e in target.elts
            ):
                continue
            names = {e.id for e in target.elts}  # type: ignore[union-attr]
            uses: dict[str, list[str]] = {n: [] for n in names}
            for other in ast.walk(self.tree):
                if (
                    isinstance(other, ast.Call)
                    and isinstance(other.func, ast.Attribute)
                    and isinstance(other.func.value, ast.Name)
                    and other.func.value.id in names
                ):
                    uses[other.func.value.id].append(other.func.attr)
                if isinstance(other, ast.With):
                    for item in other.items:
                        if (
                            isinstance(item.context_expr, ast.Name)
                            and item.context_expr.id in names
                        ):
                            calls = [
                                _attr(s.value)
                                for s in other.body
                                if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call)
                            ]
                            extra = len(other.body) - len(calls)
                            uses[item.context_expr.id] += calls + ["other"] * extra
            if len(names) > 1 and all(len(u) == 1 and u[0] in BUTTONS for u in uses.values()):
                self.add(
                    node,
                    "warn",
                    "button-columns",
                    "put a row of buttons in st.container(horizontal=True), not st.columns",
                    "layouts.md",
                )


# --- Files, git, and reporting --------------------------------------------


def _python_files(paths: list[Path]) -> list[Path]:
    files = []
    for path in paths:
        if path.is_file() and path.suffix == ".py":
            files.append(path.resolve())
        elif path.is_dir():
            files += [
                p.resolve()
                for p in sorted(path.rglob("*.py"))
                if not any(
                    part.startswith(".") or part in ("node_modules", "__pycache__")
                    for part in p.parts
                )
            ]
    return files


def _git(root: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True, check=False
        )
    except FileNotFoundError:
        return None
    return result.stdout if result.returncode == 0 else None


def _changed_lines(root: Path, base: str | None) -> dict[Path, set[int] | None] | None:
    """Changed line numbers per file (None: the whole file); None outside git."""
    top = _git(root, "rev-parse", "--show-toplevel")
    if top is None:
        return None
    top_path = Path(top.strip())
    diff = _git(root, "diff", "-U0", "--no-color", *([base] if base else []), "--", ".")
    if diff is None:
        return None
    changed: dict[Path, set[int] | None] = {}
    current: Path | None = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            name = line[4:].removeprefix("b/")
            current = None if name == "/dev/null" else (top_path / name).resolve()
            if current is not None:
                changed.setdefault(current, set())
        elif line.startswith("@@") and current is not None:
            match = re.search(r"\+(\d+)(?:,(\d+))?", line)
            if match:
                start, count = int(match.group(1)), int(match.group(2) or 1)
                changed[current].update(range(start, start + count))  # type: ignore[union-attr]
    untracked = _git(root, "ls-files", "--others", "--exclude-standard", "--", ".") or ""
    for name in untracked.splitlines():
        changed[(root / name).resolve()] = None
    return changed


def _in_scope(finding: Finding, changed: dict[Path, set[int] | None] | None) -> bool:
    if changed is None:
        return True
    if finding.file not in changed:
        return False
    lines = changed[finding.file]
    if lines is None:
        return True
    return any(n in lines for n in range(finding.line, finding.end + 1))


def _project_findings(root: Path) -> list[Finding]:
    findings = []
    pages = root / "pages"
    if pages.is_dir() and any(pages.glob("*.py")):
        findings.append(
            Finding(
                pages,
                0,
                0,
                "warn",
                "legacy-pages-folder",
                "pages/ is the legacy multipage pattern; prefer st.navigation with st.Page and an app_pages/ folder",
                "multipage-apps.md",
            )
        )
    secrets = root / ".streamlit" / "secrets.toml"
    if secrets.exists():
        ignore = root / ".gitignore"
        if not ignore.exists() or "secrets.toml" not in ignore.read_text(errors="replace"):
            findings.append(
                Finding(
                    secrets,
                    0,
                    0,
                    "error",
                    "secrets-not-ignored",
                    "add .streamlit/secrets.toml to .gitignore",
                    "best-practices.md",
                )
            )
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("paths", nargs="*", type=Path, default=[Path(".")])
    parser.add_argument("--base", help="diff against this git ref instead of uncommitted changes")
    parser.add_argument(
        "--all", action="store_true", help="also list findings in code you didn't change"
    )
    args = parser.parse_args()

    root = Path.cwd().resolve()
    files = _python_files(args.paths)
    changed = None if args.all else _changed_lines(root, args.base)

    findings: list[Finding] = []
    for path in files:
        try:
            tree = ast.parse(path.read_text(errors="replace"), filename=str(path))
        except SyntaxError as error:
            findings.append(
                Finding(
                    path,
                    error.lineno or 0,
                    error.lineno or 0,
                    "error",
                    "syntax",
                    str(error.msg),
                    "best-practices.md",
                )
            )
            continue
        linter = Linter(path, tree)
        linter.visit(tree)
        linter.finish()
        findings += linter.findings
    project = _project_findings(root)

    reported = [f for f in findings if _in_scope(f, changed)]
    other = [f for f in findings if not _in_scope(f, changed)]
    for finding in project:
        is_new = (
            changed is None
            or finding.file.resolve() in changed
            or (
                finding.rule == "legacy-pages-folder"
                and any(
                    changed.get(p.resolve(), set()) is None for p in (root / "pages").glob("*.py")
                )
            )
        )
        (reported if is_new else other).append(finding)
    reported.sort(key=lambda f: (str(f.file), f.line))

    errors = sum(f.level == "error" for f in reported)
    warnings = len(reported) - errors
    if args.all:
        scope = "all code"
    elif changed is None:
        scope = "all files (not a git repository)"
    else:
        scope = "changed code"
    print(("FAILED" if errors else "OK") + f": {errors} errors, {warnings} warnings in {scope}")
    for finding in reported[:MAX_LISTED]:
        print("  " + finding.show(root))
    if len(reported) > MAX_LISTED:
        print(f"  … {len(reported) - MAX_LISTED} more")
    if other:
        print(
            f"  {len(other)} more in code you didn't change (--all lists them; fix them only if asked)"
        )
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
