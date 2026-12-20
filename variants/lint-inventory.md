# Lint inventory: which of the skill's recommendations can be code

Every recommendation the skill makes about app code, from `SKILL.md`'s best
practices list and the references' rules and BAD/GOOD examples (mainly
`best-practices.md`, `accessibility.md`, `performance.md`,
`selection-widgets.md`, `data-display.md`, `charts.md`, `design.md`,
`layouts.md`, `markdown.md`, `multipage-apps.md`, `session-state.md`,
`third-party-components.md`, `authentication.md`). Source: the skill as in
`variants/baseline-scripts/` (the shipped skill, PR 18447).

The idea: a rule the skill states in prose is paid on every turn of every
task; a rule in a lint costs nothing when the code follows it, and one line,
with a pointer to the reference, when it doesn't. The lint
(`harness/skill_assets/lint_app.py`) reads the source only, never runs the
app, and reports only on lines the agent changed (`git diff`), with a count
of the rest.

Columns:

- **Detect:** `static` (from the source, with the AST), `runtime` (only when
  the app runs; not in the lint), or `judgment` (not codifiable).
- **Level:** `error` for what the skill states as a rule (deprecated or wrong
  API, a security mistake), `warn` for a preference the skill qualifies
  ("prefer", "unless the app clearly needs otherwise"). Errors make the lint
  fail; warnings are printed and don't.
- **Risk:** how likely a static check is to flag correct code.

## Codifiable from the source

| # | Rule | Where the skill says it | How to detect | Level | Risk |
|---|---|---|---|---|---|
| 1 | Don't use `use_container_width`; use `width=` | SKILL.md (marked IMPORTANT), best-practices, data-display | keyword `use_container_width` on any call | error | none |
| 2 | Don't use `st.components.v1.html` / `.iframe`; use `st.html` or `st.iframe` | SKILL.md, best-practices | import of `streamlit.components.v1`, or calls through it | error | none |
| 3 | No custom CSS unless the user asks for it | SKILL.md, best-practices, design | a string containing `<style` passed to `st.markdown`, `st.html`, `st.write` | warn | low (the user may have asked) |
| 4 | No custom HTML to recreate UI; no HTML in Markdown to restyle text | SKILL.md, best-practices, markdown | `unsafe_allow_html=True` on `st.markdown`/`st.write`/`st.caption` | warn | medium (legitimate uses exist) |
| 5 | Give charts, images, maps, media, iframes, PDFs, tables, dataframes and data editors a keyword-only `alt=` | SKILL.md, best-practices, accessibility | calls to `st.*_chart`, `st.image`, `st.pyplot`, `st.map`, `st.pydeck_chart`, `st.iframe`, `st.pdf`, `st.video`, `st.audio`, `st.dataframe`, `st.data_editor`, `st.table` without `alt` | warn | low |
| 6 | `alt=` says the takeaway, not the chart type | accessibility | `alt` is a literal like "Line chart", "Bar chart", "Chart", "Image" | warn | low |
| 7 | Don't pass `alt=` to `st.logo` | SKILL.md | `st.logo(..., alt=...)` | error | none |
| 8 | No empty widget labels; use `label_visibility` | SKILL.md, best-practices, accessibility | first argument (or `label=`) of an input widget is `""` | error | none (icon-only buttons with `icon=` excepted) |
| 9 | `help=` and `placeholder` aren't labels | SKILL.md, accessibility | covered by 8 | — | — |
| 10 | Material Symbols over emojis in labels | SKILL.md, best-practices | widget label, `st.Page` title, or title literal containing an emoji | warn | low |
| 11 | Sentence casing over title casing | SKILL.md, best-practices, design | label/title literal of 3+ words with every word capitalized | warn | medium (proper nouns) |
| 12 | `title=` for an alert's headline, not a bold first line | SKILL.md | `st.info/success/warning/error` body starting with `**…**` | warn | low |
| 13 | `st.navigation` + `st.Page` with `app_pages/`, not the legacy `pages/` folder | SKILL.md, best-practices, multipage-apps | a `pages/` folder with `.py` files next to the entry point | warn | none (but a modernization; see "Changed code only") |
| 14 | Every `st.Page` gets a Material icon and a `help` | best-practices, multipage-apps | `st.Page(...)` without `icon=":material/…"` or without `help=` | warn | none |
| 15 | No navigation built from `st.page_link` in the app body | SKILL.md, best-practices | several `st.page_link` calls outside the sidebar with no `st.navigation` | warn | medium |
| 16 | Keep page files as direct scripts, not a `render()` function | SKILL.md, best-practices | a page file whose only top-level call runs a function defined in it | warn | medium |
| 17 | Don't loop the script: no `while True`, no `time.sleep()` then `st.rerun()` | SKILL.md, best-practices | `while True:` in a script that calls `st.*`; `time.sleep(` followed by `st.rerun()` in the same block | error | low |
| 18 | Cache limits: `st.cache_data`/`st.cache_resource` usually set one limit (`ttl`, `max_entries`) | SKILL.md, performance | `@st.cache_data` with no arguments | warn | medium (static data may need none) |
| 19 | Don't wrap `st.connection` or `conn.query` in a cache | SKILL.md, performance | `st.connection(` or `.query(` inside a function decorated with `st.cache_*` | error | low |
| 20 | Read SQL through `st.connection`, not a raw connector | SKILL.md, performance | imports of `sqlite3`, `psycopg2`, `snowflake.connector`, `pymysql`, `sqlalchemy.create_engine` used in the app | warn | medium |
| 21 | Cache the expensive source, filter outside the cached function | best-practices | a cached function whose arguments come straight from a widget | warn | high (hard to tell statically) |
| 22 | Don't use `setdefault(key, loader())` for session state | multipage-apps | `st.session_state.setdefault(k, f(...))` where the default is a call | warn | low |
| 23 | Live updates with `@st.fragment(run_every=…)`, not `streamlit-autorefresh` | SKILL.md, best-practices, third-party | import of `streamlit_autorefresh` | warn | none |
| 24 | Native commands over packages they replace (`streamlit-aggrid`, `streamlit-folium`, `streamlit-option-menu`, `streamlit-echarts`, `streamlit-keyup`, `streamlit-searchbox`, cookie managers) | SKILL.md, best-practices, third-party | imports of those packages | warn | none |
| 25 | `st.echarts_chart` for new charts; built-in charts only for a quick look; Plotly and Matplotlib not for ordinary 2D charts | SKILL.md, best-practices, charts | calls to `st.pyplot`, `st.plotly_chart`, `st.altair_chart`, `st.line_chart` etc. in code the agent added | warn | medium (the skill allows fallbacks) |
| 26 | One charting library per page | SKILL.md, best-practices | two or more chart families in the same page file | warn | low |
| 27 | ECharts data as a dataframe in `dataset.source`, not inline lists | SKILL.md, charts | `st.echarts_chart` option with `series[].data` as a list and no `dataset` | warn | medium (graph, sankey, tree keep `series.data`) |
| 28 | Don't add `alt.data_transformers.disable_max_rows()` | charts | that call | warn | none |
| 29 | `st.segmented_control` over `st.radio(horizontal=True)` | SKILL.md, best-practices, selection-widgets | `st.radio(..., horizontal=True)` | warn | none |
| 30 | 2–5 options stay visible (`segmented_control`, `pills`), not a dropdown | SKILL.md, selection-widgets | `st.selectbox`/`st.multiselect` whose options are a literal list of 2–5 items | warn | low |
| 31 | `st.menu_button` for a button that opens actions, not a popover of buttons | SKILL.md | `st.popover(...)` whose body only has `st.button` calls | warn | medium |
| 32 | Row actions with `ButtonColumn`, not dataframe selections | SKILL.md, data-display | `st.dataframe(..., on_select=...)` that opens `st.dialog` | warn | high |
| 33 | Sync a widget to the URL with `bind="query-params"`, not by hand | SKILL.md (routing), best-practices, session-state | assignments to `st.query_params[...]`, `.update(`, `.from_dict(` | warn | low |
| 34 | Don't mix `bind=` with manual `st.query_params` for the same key | session-state | a key used both in `bind=` and in `st.query_params` writes | error | low |
| 35 | Unique, stable keys; in loops derive them from an item ID | SKILL.md, best-practices | a constant `key=` literal inside a `for` loop | error | low |
| 36 | No module-level mutable state for per-user data | SKILL.md, best-practices | a module-level `{}`/`[]` mutated inside the script | warn | medium |
| 37 | Credentials from `st.secrets`, never hard-coded | SKILL.md, best-practices | string assigned to a name like `*_key`, `*token`, `password`, `secret` | error | medium |
| 38 | Parameterized queries, no string interpolation | SKILL.md, best-practices | f-string or `%`/`.format` SQL passed to `.query(`/`.execute(` | error | low |
| 39 | Keep `.streamlit/secrets.toml` out of git | SKILL.md, best-practices | the file exists and isn't in `.gitignore` | error | none |
| 40 | Don't hand-roll a password gate; use `st.login` | authentication | `st.text_input(..., type="password")` compared to a literal, then `st.stop()` | error | low |
| 41 | Format dataframes with `column_config`, not a pandas Styler | data-display | `st.dataframe(df.style...)` | warn | low |
| 42 | No `st.data_editor` feedback loop (`st.session_state.x = st.data_editor(st.session_state.x)`) | data-display | that assignment shape | error | none |
| 43 | Hide sensitive columns by dropping them, not with `column_config={"col": None}` | best-practices | `column_config` value `None` on a column whose name looks sensitive | warn | medium |
| 44 | Main content not in the sidebar | layouts | `st.dataframe` or `st.*_chart` inside `with st.sidebar:` | warn | medium |
| 45 | `st.caption` over `st.info` for light information | design | `st.info` with a short literal mentioning "updated", "last" | warn | high |
| 46 | Dividers are heavy; usually remove them | design | `st.divider()` between headers | warn | high |
| 47 | Import `streamlit.typing` for Streamlit-owned types, not internal modules | SKILL.md, best-practices | imports from `streamlit.elements…`, `streamlit.runtime…` | warn | low |
| 48 | Type-check with `ty` | SKILL.md, best-practices | already in `check_app.py` | — | — |

## Codifiable from the source: the current way, from the other references

Statements of the form "use X for Y" or "X instead of Y" outside the best
practices, mostly an older pattern with a current API that replaces it.

| # | Rule | Where the skill says it | How to detect | Level | Risk |
|---|---|---|---|---|---|
| 49 | A titled panel is `st.card("Title")`, not a bordered container with a heading | layouts, dashboards | `with st.container(border=True):` whose first statement is `st.header`/`st.subheader` or a `### ` Markdown heading | warn | low |
| 50 | Button groups in `st.container(horizontal=True)`, not `st.columns` | layouts, best-practices | `st.columns(...)` where every column holds only one `st.button`/`st.download_button` | warn | low |
| 51 | Pass icons with `icon=`, not typed into the label | design | label literal starting with an emoji or `:material/…:` on a command that takes `icon=` | warn | low |
| 52 | Explicit text elements, not `st.write` or magic, in real apps | text-display | `st.write("literal")`; a bare string or name on its own line in the script (magic) | warn | medium |
| 53 | PDFs with `st.pdf`, not an `<iframe>`/`<embed>` HTML hack | media-display | `.pdf` inside an HTML string passed to `st.html`/`st.markdown`/`st.iframe` | warn | low |
| 54 | Images, video and audio with their typed commands, not raw HTML | media-display | `<img`, `<video`, `<audio` in an HTML string passed to `st.html`/`st.markdown` | warn | low |
| 55 | Page spacing with `theme.paddingTop`/`paddingBottom`, not `.block-container` CSS | theme | `.block-container` in a style string (a specific case of 3, pointing to theme.md) | warn | none |
| 56 | Settings that change the app with `st.toggle`; `st.checkbox` for forms | selection-widgets | `st.checkbox` outside `with st.form(...)` | warn | medium |
| 57 | Ratings with `st.feedback`, not buttons or a segmented control | selection-widgets | `st.segmented_control`/`st.radio` with options like `["👍", "👎"]` or star characters | warn | low |
| 58 | Row selection with `st.dataframe(on_select=...)`, not a data editor checkbox column | data-display | `st.data_editor` with a `CheckboxColumn` and no other editable column | warn | medium |
| 59 | Stream text with `st.write_stream`, not a placeholder updated in a loop | chat-ui | `placeholder = st.empty()` then `placeholder.markdown(...)` inside a `for` loop over chunks | warn | low |
| 60 | Loading charts, tables and metrics with `st.skeleton`, not `st.spinner` | performance | `with st.spinner(...)` whose body draws a chart, dataframe or metric | warn | medium |
| 61 | Diagrams with `st.mermaid_chart` unless Graphviz layout is needed | charts | `st.graphviz_chart` | warn | medium |
| 62 | Removed APIs: `st.experimental_*`, `st.cache`, `st.experimental_rerun` and others | Streamlit itself (also caught by `ty` and at runtime) | attribute access to the removed name, with the replacement in the message | error | none |
| 63 | Removed or replaced component APIs: `st.components.v1` for new components; `st.components.v2.component()` | custom-components-v2 | covered by 2 | — | — |

The rest of what these references say is judgment: when a grid, a popover,
a dialog or a placeholder fits (layouts), dashboard composition and card
header menus (dashboards), number formats and chart styling (charts), chat
UX details (chat-ui), and the modernizing checklist itself (modernizing,
which points to the rules above).

## Visible only when the app runs (not in the lint)

| Rule | Where | Why not static |
|---|---|---|
| Keep option lists in the low thousands; don't send a whole column to a selectbox | selection-widgets | the size of `df["x"].unique()` is known only at runtime (`check_app.py` could report it) |
| Order scripts so fast UI renders before slow work; skeletons for slow elements | SKILL.md, best-practices, performance, dashboards | which calls are slow is known only at runtime |
| Don't put expensive work unguarded in tabs, expanders, popovers | SKILL.md, best-practices, performance | same |
| Deprecation warnings in general | SKILL.md, agent-api | Streamlit logs them when the app runs; rules 1–2 cover the known ones statically |

## Judgment (stays in the text)

- Which widget fits, and when a form, a fragment, `on_change="ignore"` or a
  parallel fragment helps (performance, layouts).
- When a card, a bordered container, columns or a horizontal row fits;
  aligning side-by-side elements; consistent card content (layouts, design).
- Theme and brand choices, contrast (theme, accessibility).
- Dashboard composition: KPI rows, card header menus (`header_extras`),
  certified metrics, definition drawers (dashboards).
- Chat UX: streaming, thinking and step expanders, suggestions (chat-ui).
- Templates for new apps (templates).
- Choosing the right reference, and modernizing only when asked.

## Changed code only

The skill says to modernize only when the user asks and to fix only what you
create or change. The lint reports findings only on lines in `git diff` (and
on untracked files), and prints one line with the count of findings in code
the agent didn't change. Outside a git repo it reports everything and says
so; `--base REF` sets what to diff against. In the eval, the harness runs
`git init` and commits the fixture before the agent starts (every variant).

## Count

- **From the source:** 60 rules (46 from the best practices, 14 from the
  other references). By risk of flagging correct code: 38 none or low, 18
  medium, 4 high.
- **Only at runtime:** 4. **Judgment:** the rest, listed above.

## What to measure

The guidance checks in `tasks/*/task.toml` split into **codified**, marked
`codified = true` (a lint rule covers them: `use_container_width`,
`components.v1`, CSS, `alt=`, horizontal radio, `bind=`, `pages/`, page
icons, ECharts, cache limits, ratings with `st.feedback`, emoji labels), and
**held out** (no rule covers them: cards, skeletons, parallel fragments,
`persist_state`, `write_stream`, `run_every`, `page_title`, theme options,
`column_config` editors, lazy sections). Codified checks show the lint is
followed; held-out checks show whether following the skill goes beyond the
rules the lint encodes. Both only detect whether a pattern is present, not
whether it was the right choice. `harness/results.py` reports both.

## What `lint_app.py` implements

56 rules. The 38 with no or low risk, as errors or warnings as listed in the
tables: 1, 2, 3, 5, 6, 7, 8, 10, 12, 13, 14, 17, 19, 22, 23-24, 26, 28, 29,
30, 33, 34, 35, 38, 39, 40, 41, 42, 47, 49, 50, 51, 53, 54, 55, 57, 59, 62.
The 18 medium-risk ones, always as warnings (printed, never failing),
including hard-coded secrets, since a static check can mistake a placeholder
for a secret: 4, 11, 15, 16, 18, 20, 25, 27, 31, 36, 37, 43, 44, 52, 56, 58,
60, 61. The 4 high-risk rules (21, 32, 45, 46) stay out.

Static only (Python's `ast`), no dependencies. It reports only lines in
`git diff` plus untracked files, with a count of findings in untouched code;
`--all` lists everything, `--base REF` diffs against a commit.

Checked offline before the runs:

- The reference solutions of `bi-dashboard` and `legacy-multipage`: no
  findings, except two `cache-no-limit` warnings on a static CSV loader (the
  medium risk: data that never changes needs no `ttl`).
- The two legacy fixtures: every legacy pattern flagged (removed APIs,
  `use_container_width`, `components.v1`, CSS, horizontal radio, missing
  `alt=`, the `pages/` folder).
- Scoping, in a fresh repository with the fixture committed: only new lines
  and untracked files are listed; `--base` works after the agent commits.
