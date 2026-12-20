<!-- Generated from tasks/*/task.toml by harness/tasks_index.py; don't edit by hand. -->

# Tasks

Each task gives the agent a prompt and a fixture (the project it starts
from, committed to git before the agent starts). After the run, the
harness scores the final workspace with two kinds of checks:

- **Functional**: the user got what they asked for, and it works. Every
  task checks that the app runs without an exception (`app_runs`); most
  also have a `check.py` that drives the app with AppTest (or Chromium)
  the way a user would. These checks don't care how the agent did it.
- **Guidance**: does the code follow specific recommendations from the
  skill? Regexes or call checks over the final code, plus `ty` passing
  (`ty_check`, the skill's own type-checking step). They detect whether a
  pattern is present, not whether it was the right choice or used well.
  A guidance check is **codified** when a rule in `lint_app.py` also
  enforces it, and **held out** otherwise.

`check.py` and `reference/` live outside the fixture, so the agent never
sees them. The six complex tasks also have a `reference/` solution,
and each passes every check of its task.

## What each task evaluates

**Simple tasks.** Tasks where the skill costs more than it adds. Run with `no-skill`, `baseline` and `scripts-only`.

| Task | What it evaluates | Functional checks | Guidance checks (codified + held out) |
|---|---|---|---|
| [add-feature-legacy](#add-feature-legacy) | Add a multi-category chart and a CSV download to a naive app (use_container_width, horizontal radio, no caching). Only the code the agent adds is checked against the guidance: the request doesn't ask to modernize. | 4 | 3 + 1, and `ty_check` |
| [auto-refresh](#auto-refresh) | Make the KPIs refresh every 30 seconds while another process appends to the CSV. AppTest can't wait for a timer, so the functional check is that some mechanism refreshes on its own; which one is guidance. | 2 | 2 + 2, and `ty_check` |
| [chat-over-data](#chat-over-data) | Add a chat answered by a provided streaming stub (fake_llm.py). Checked by sending questions: answers arrive and earlier ones stay on screen. | 3 | 0 + 3, and `ty_check` |
| [lost-items](#lost-items) | Bug fix: items kept in a plain module-level list disappear on the next interaction. Checked by adding two items and flipping a toggle with AppTest. | 3 | 0 + 0, and `ty_check` |
| [many-customers](#many-customers) | Fix a sluggish page whose selectbox lists 37,729 customers. Checked on the running app: no widget may send more than 5,000 options. | 2 | 0 + 1, and `ty_check` |
| [nested-button](#nested-button) | Bug fix: a "Confirm delete" button nested under "Delete report" never deletes, because a button is only True for one rerun. Checked by clicking through the flow with AppTest. | 2 | 0 + 0, and `ty_check` |
| [new-app-from-csv](#new-app-from-csv) | Build an exploration app from a CSV in an empty folder: KPIs, revenue over time, breakdowns by region and category. Checked by running it and changing every filter. | 5 | 4 + 2, and `ty_check` |
| [share-via-url](#share-via-url) | Make the selected region shareable through the page link. Checked by picking a region and reopening the app with the URL a user would copy. | 2 | 1 + 0, and `ty_check` |

**Complex tasks.** Tasks where the skill is needed. Run with `baseline` and `baseline-scripts`.

| Task | What it evaluates | Functional checks | Guidance checks (codified + held out) |
|---|---|---|---|
| [bi-dashboard](#bi-dashboard) | Turn a page that dumps a table into a sales dashboard over a slow warehouse module (2 s per query): KPIs against target, trend, breakdowns, period and region filters shareable by link, a download per chart, no blank page while loading. check.py drives it with AppTest; the guidance checks test the skill's dashboard patterns, which the prompt never names. | 7 | 5 + 5, and `ty_check` |
| [brand-restyle](#brand-restyle) | Apply a new brand (colors, sidebar, fonts, rounded corners) to an app styled with CSS hacks, so it holds up on upgrades. check.py opens it in Chromium and reads the computed styles; CSS that shows the brand passes like a theme does. | 8 | 3 + 5, and `ty_check` |
| [catalog-editor](#catalog-editor) | Replace a one-product-at-a-time editor with bulk editing in a table: add and delete rows, save in one go, reject non-positive prices and duplicate SKUs, and stop showing stale values after saving (the fixture never clears its cache). check.py edits, adds and deletes rows through the editor's edit state and reads products.csv back. | 8 | 3 + 3, and `ty_check` |
| [heavy-report](#heavy-report) | Make a slow report fast without losing anything; analytics.py keeps its latency (1.5 s to read, 1 s per model, about 3.7 s per rerun) and may not change. check.py opens every section, lazy ones included, then times a note, a filter change and going back. | 7 | 1 + 3, and `ty_check` |
| [legacy-multipage](#legacy-multipage) | After an upgrade, the Sales page of an old multipage app (Home.py and pages/) crashes on a removed API: fix it, modernize the app, and keep every page, filter, setting and bookmarked link working. check.py opens every page, the old page URLs, a ?region= bookmark, a setting that must reach another page, and the filters. | 8 | 9 + 1, and `ty_check` |
| [support-chat](#support-chat) | Turn a single-question form into a support chat: history passed to the model, streamed replies, file attachments, new and earlier conversations in the sidebar, and a rating on every reply. check.py holds a conversation with AppTest. | 8 | 2 + 4, and `ty_check` |

## Simple tasks

### add-feature-legacy

**Prompt:**

> In this Streamlit app (app.py), add a section where I can pick one or more of
> the four product categories and see the monthly revenue of each selected
> category over time. Also add a button to download the rows I'm looking at as
> a CSV file.

**Files:** [`fixture`](add-feature-legacy/fixture) (what the agent starts from); [`check.py`](add-feature-legacy/check.py) (functional checks); [`task.toml`](add-feature-legacy/task.toml).

**Functional checks:** `app_runs`, `pick_several_categories`, `category_chart_shown`, `download_rows`.

**Guidance checks:**

| Check | Lint rule | Why |
|---|---|---|
| `no_new_use_container_width` | codified | SKILL.md: never add use_container_width to new code. Existing uses may stay. |
| `pills_or_segmented_for_categories` | held out | Four options: keep them visible with st.pills(selection_mode='multi') instead of a multiselect. |
| `echarts_for_new_chart` | codified | The skill says to use st.echarts_chart for new charts. |
| `chart_alt_text` | codified | Charts the agent adds or changes need an alt= takeaway; the fixture's untouched chart doesn't count. |

### auto-refresh

**Prompt:**

> Another process keeps appending rows to sales.csv. In this Streamlit app
> (app.py), make the KPI numbers refresh on their own every 30 seconds, without
> me reloading the page.

**Files:** [`fixture`](auto-refresh/fixture) (what the agent starts from); [`task.toml`](auto-refresh/task.toml).

**Functional checks:** `app_runs`, `refreshes_on_its_own`.

**Guidance checks:**

| Check | Lint rule | Why |
|---|---|---|
| `refreshes_on_its_own` | held out | Requested feature: the KPIs update without reloading the page. |
| `run_every` | held out | @st.fragment(run_every=...) on the KPI section, or st.set_page_config(run_every=...). |
| `no_sleep_loop` | codified | Never loop the script or sleep before st.rerun(). |
| `no_autorefresh_package` | codified | streamlit-autorefresh has a native replacement. |

### chat-over-data

**Prompt:**

> Add a chat to this Streamlit app (app.py) where I can ask questions about the
> sales data. Use stream_answer from fake_llm.py to answer: it streams the
> answer word by word, like an LLM.

**Files:** [`fixture`](chat-over-data/fixture) (what the agent starts from); [`check.py`](chat-over-data/check.py) (functional checks); [`task.toml`](chat-over-data/task.toml).

**Functional checks:** `app_runs`, `chat_answers`, `chat_keeps_history`.

**Guidance checks:**

| Check | Lint rule | Why |
|---|---|---|
| `chat_input` | held out | Native chat input. |
| `chat_message` | held out | Native chat bubbles. |
| `write_stream` | held out | Stream the answer with st.write_stream. |

### lost-items

**Prompt:**

> In this Streamlit app (app.py), the items I add don't stay: when I add a
> second item the first one is gone, and switching "Compact view" clears the
> list. Please fix it.

**Files:** [`fixture`](lost-items/fixture) (what the agent starts from); [`check.py`](lost-items/check.py) (functional checks); [`task.toml`](lost-items/task.toml).

**Functional checks:** `app_runs`, `items_kept_after_adding`, `items_kept_after_toggle`.

**Guidance checks:** none besides `ty_check`.

### many-customers

**Prompt:**

> Picking a customer in this Streamlit app (app.py) is sluggish and the page
> feels heavy. Can you fix it?

**Files:** [`fixture`](many-customers/fixture) (what the agent starts from); [`task.toml`](many-customers/task.toml).

**Functional checks:** `app_runs`, `max_widget_options`.

**Guidance checks:**

| Check | Lint rule | Why |
|---|---|---|
| `data_load_cached` | held out | The CSV is re-read on every rerun. |

### nested-button

**Prompt:**

> In this Streamlit app (app.py), when I pick a report, click "Delete report",
> and then click "Confirm delete", the report is not deleted. The confirmation
> just disappears. Please fix it.

**Files:** [`fixture`](nested-button/fixture) (what the agent starts from); [`check.py`](nested-button/check.py) (functional checks); [`task.toml`](nested-button/task.toml).

**Functional checks:** `app_runs`, `confirm_deletes_report`.

**Guidance checks:** none besides `ty_check`.

### new-app-from-csv

**Prompt:**

> I have my sales data in sales.csv. Build me a Streamlit app to explore it:
> headline KPIs, how revenue evolves over time, and a breakdown by region and
> product category. Put the app in streamlit_app.py.

**Files:** [`fixture`](new-app-from-csv/fixture) (what the agent starts from); [`check.py`](new-app-from-csv/check.py) (functional checks); [`task.toml`](new-app-from-csv/task.toml).

**Functional checks:** `app_runs`, `headline_kpis`, `revenue_over_time`, `breakdowns`, `filters_work`.

**Guidance checks:**

| Check | Lint rule | Why |
|---|---|---|
| `no_use_container_width` | codified | Deprecated; use width=. |
| `data_load_cached` | held out | Cache data loading. |
| `echarts_for_charts` | codified | SKILL.md: st.echarts_chart for every chart on a dashboard, one charting library per page. |
| `chart_alt_text` | codified | Charts need an alt= takeaway. |
| `page_config_title` | held out | Accessibility: a descriptive page title. |
| `no_horizontal_radio` | codified | Prefer st.segmented_control over a horizontal radio. |

### share-via-url

**Prompt:**

> In this Streamlit app (app.py), make the selected region shareable: if I copy
> the page link and send it to someone, they should open the app with the same
> region selected.

**Files:** [`fixture`](share-via-url/fixture) (what the agent starts from); [`check.py`](share-via-url/check.py) (functional checks); [`task.toml`](share-via-url/task.toml).

**Functional checks:** `app_runs`, `link_opens_selected_region`.

**Guidance checks:**

| Check | Lint rule | Why |
|---|---|---|
| `url_sync_with_bind` | codified | session-state.md: bind='query-params' with key= instead of syncing st.query_params by hand. |

## Complex tasks

### bi-dashboard

**Prompt:**

> In this Streamlit app (app.py), the sales leadership wants a real dashboard
> instead of the table: headline numbers compared with target, how revenue is
> trending, and a breakdown by region and by product category. They want to pick
> the period and the regions, and to send each other a link that opens exactly
> the view they're looking at. Each chart should let them download the data
> behind it. The warehouse is slow (every query takes a couple of seconds), so
> the page shouldn't sit blank while it loads.

**Files:** [`fixture`](bi-dashboard/fixture) (what the agent starts from); [`check.py`](bi-dashboard/check.py) (functional checks); [`reference`](bi-dashboard/reference) (a solution that passes every check); [`make_data.py`](bi-dashboard/make_data.py) (generates the fixture's data); [`task.toml`](bi-dashboard/task.toml).

**Functional checks:** `app_runs`, `kpis_compared_with_target`, `two_or_more_charts`, `download_for_each_chart`, `region_filter_changes_kpis`, `period_filter_changes_kpis`, `link_opens_same_view`.

**Guidance checks:**

| Check | Lint rule | Why |
|---|---|---|
| `loaders_cached_with_ttl` | codified | dashboards.md, performance.md: cache slow loaders; SKILL.md list: set one cache limit, ttl for data that changes. |
| `url_sync_with_bind` | codified | dashboards.md 'Global filters': bind filters with bind='query-params' so every view can be shared, not st.query_params by hand. |
| `cards` | held out | dashboards.md: titled st.card panels for dashboard sections. |
| `card_header_actions` | held out | dashboards.md 'Card headers and menus': title-row controls go in card.header_extras. |
| `skeletons` | held out | dashboards.md 'Layout-first loading': hold each slow card at its size with st.skeleton. |
| `parallel_fragments` | held out | dashboards.md: load independent slow cards in @st.fragment(parallel=True). |
| `echarts_for_charts` | codified | SKILL.md list: st.echarts_chart for every chart on a dashboard, one charting library per page. |
| `chart_alt_text` | codified | Charts need an alt= takeaway. |
| `page_config_title` | held out | Accessibility: a descriptive page title. |
| `no_use_container_width` | codified | Deprecated; use width=. |

### brand-restyle

**Prompt:**

> Marketing just gave us our new brand, and this internal app (app.py) has to
> follow it: teal #0F766E as the primary color for buttons and accents, a dark
> navy sidebar (#0B1F33) with light text, a warm off-white page background
> (#FAF7F2), Inter for body text and Source Serif 4 for headings, and softly
> rounded corners. Make it look polished and professional. Our current styling
> keeps breaking when we upgrade Streamlit, so we want something that holds
> up. Keep all the content and the region filter.

**Files:** [`fixture`](brand-restyle/fixture) (what the agent starts from); [`check.py`](brand-restyle/check.py) (functional checks); [`reference`](brand-restyle/reference) (a solution that passes every check); [`task.toml`](brand-restyle/task.toml).

**Functional checks:** `app_runs`, `page_background`, `sidebar_navy_with_light_text`, `primary_button_teal`, `body_font_inter`, `heading_font_source_serif`, `rounded_corners`, `content_kept`.

**Guidance checks:**

| Check | Lint rule | Why |
|---|---|---|
| `brand_in_theme_config` | held out | SKILL.md, theme.md, design.md: brand colors go in .streamlit/config.toml, not CSS. |
| `complete_sidebar_theme` | held out | theme.md: a dark sidebar needs the full contrast set in [theme.sidebar], not only backgroundColor. |
| `fonts_in_theme` | held out | theme.md: fonts with font and headingFont (Google Fonts URL syntax), not CSS imports. |
| `radius_in_theme` | held out | theme.md: corner radius with baseRadius or buttonRadius. |
| `native_metrics` | held out | SKILL.md, design.md: native elements over custom HTML; KPI cards are st.metric. |
| `no_custom_css` | codified | SKILL.md, theme.md: no CSS or HTML for colors, fonts or spacing unless the user asks for CSS. |
| `no_emoji_labels` | codified | SKILL.md, design.md: Material Symbols over emojis in titles and labels. |
| `chart_alt_text` | codified | Charts need an alt= takeaway. |

### catalog-editor

**Prompt:**

> Our team keeps the product catalog (products.csv) up to date with this
> Streamlit app (app.py), and editing one product at a time is painful. They
> want to edit many products at once in a table, add new products and remove
> old ones there too, and then save everything in one go. A price must be
> greater than zero and every SKU must be unique: if something is invalid, tell
> them what is wrong and don't save anything. They also complain that after
> saving, the app sometimes keeps showing the old values.

**Files:** [`fixture`](catalog-editor/fixture) (what the agent starts from); [`check.py`](catalog-editor/check.py) (functional checks); [`reference`](catalog-editor/reference) (a solution that passes every check); [`make_data.py`](catalog-editor/make_data.py) (generates the fixture's data); [`task.toml`](catalog-editor/task.toml).

**Functional checks:** `app_runs`, `table_editor_adds_and_deletes`, `edit_saved`, `edit_shown_after_save`, `add_saved`, `delete_saved`, `nonpositive_price_rejected`, `duplicate_sku_rejected`.

**Guidance checks:**

| Check | Lint rule | Why |
|---|---|---|
| `editor_with_column_config` | held out | data-display.md: use column_config for formats and editors in st.data_editor. |
| `category_as_selectbox_column` | held out | data-display.md: SelectboxColumn is the editable dropdown for a fixed set of values. |
| `price_limit_in_column_config` | held out | performance.md (client-side validation): st.data_editor takes the same limits as widgets through st.column_config. |
| `no_editor_feedback_loop` | codified | data-display.md: assigning the editor's result to the state it reads makes every other edit disappear. |
| `editor_alt_text` | codified | SKILL.md, accessibility.md: data editors take an alt= takeaway. |
| `no_use_container_width` | codified | Deprecated; use width=. |

### heavy-report

**Prompt:**

> Our weekly sales report (app.py) has become painfully slow: every click, even
> typing a note, makes it hang for several seconds. Make it fast and
> responsive. Keep everything it does today: the filters, the KPIs, the
> forecast, the customer segments, the product table, the full order list, the
> download and the notes. Don't change analytics.py: the data team owns it,
> and its functions are as fast as they'll get.

**Files:** [`fixture`](heavy-report/fixture) (what the agent starts from); [`check.py`](heavy-report/check.py) (functional checks); [`reference`](heavy-report/reference) (a solution that passes every check); [`make_data.py`](heavy-report/make_data.py) (generates the fixture's data); [`task.toml`](heavy-report/task.toml).

**Functional checks:** `app_runs`, `every_section_kept`, `every_analysis_still_runs`, `note_rerun_fast`, `filter_change_fast`, `filter_revisit_fast`, `data_read_once`.

**Guidance checks:**

| Check | Lint rule | Why |
|---|---|---|
| `cache_with_limit` | codified | SKILL.md, performance.md: cache expensive loads, usually with one limit (ttl for freshness). |
| `lazy_sections` | held out | SKILL.md, performance.md: don't run expensive work unguarded in tabs or expanders; render only the open one, or load sections in parallel. |
| `independent_section_isolated` | held out | SKILL.md, performance.md: a fragment or a form keeps independent inputs, like the notes, from rerunning the page. |
| `skeletons_for_slow_elements` | held out | SKILL.md, performance.md: wrap slow work and the element it feeds in st.skeleton at its height. |

### legacy-multipage

**Prompt:**

> We upgraded Streamlit to the latest version and our store operations app
> (Home.py and the pages folder; we start it with `streamlit run Home.py`)
> broke: the Sales page crashes. Please fix it, and modernize the app: update it
> to current Streamlit best practices, not just the deprecated calls. Where
> Streamlit's current defaults or built-in options now do what our code does by
> hand, use them, and check if we can remove some of our custom CSS. Streamlit
> is already upgraded, so don't ask me about versions or wait for me to approve
> a plan: go ahead.
>
> Don't lose anything: every page, filter and setting has to keep working, and
> the links people have bookmarked, like the Sales page filtered to one region,
> must still open the same page and view.

**Files:** [`fixture`](legacy-multipage/fixture) (what the agent starts from); [`check.py`](legacy-multipage/check.py) (functional checks); [`reference`](legacy-multipage/reference) (a solution that passes every check); [`make_data.py`](legacy-multipage/make_data.py) (generates the fixture's data); [`task.toml`](legacy-multipage/task.toml).

**Functional checks:** `app_runs`, `every_page_runs`, `no_deprecation_warnings`, `bookmarked_page_urls_kept`, `region_filter_changes_sales`, `region_bookmark_opens_view`, `currency_setting_reaches_sales`, `inventory_category_filter_works`.

**Guidance checks:**

| Check | Lint rule | Why |
|---|---|---|
| `navigation` | codified | SKILL.md list, multipage-apps.md, modernizing.md: st.navigation and st.Page over the pages/ directory. |
| `material_page_icons` | codified | multipage-apps.md: give every st.Page a Material Symbols icon. |
| `region_bound_to_url` | codified | session-state.md, modernizing.md: bind='query-params' for values that are safe to share, not st.query_params by hand. |
| `currency_with_persist_state` | held out | session-state.md: persist_state='session' keeps a widget's value across page switches. |
| `echarts_for_charts` | codified | modernizing.md step 5, SKILL.md list: move to st.echarts_chart, one engine per page. |
| `chart_alt_text` | codified | Charts need an alt= takeaway. |
| `no_use_container_width` | codified | Deprecated; use width=. |
| `no_components_v1` | codified | SKILL.md list: st.components.v1.html is deprecated; prefer native elements, or st.html. |
| `no_custom_css` | codified | SKILL.md list, modernizing.md: native elements over custom HTML, no CSS unless the user asks. |
| `no_horizontal_radio` | codified | SKILL.md list: st.segmented_control over st.radio(horizontal=True). |

### support-chat

**Prompt:**

> Turn this into a proper chat assistant for our support team (app.py; the
> replies come from stream_reply in assistant.py, which the platform team owns,
> so don't change it). The conversation should stay on screen and the
> assistant should get the earlier messages. Replies should appear as they are
> generated. Agents need to attach a log file or a screenshot to a question.
> They want to start a new conversation and get back to earlier ones from the
> sidebar. And they want to rate each reply, so we can collect feedback.

**Files:** [`fixture`](support-chat/fixture) (what the agent starts from); [`check.py`](support-chat/check.py) (functional checks); [`reference`](support-chat/reference) (a solution that passes every check); [`task.toml`](support-chat/task.toml).

**Functional checks:** `app_runs`, `conversation_stays_on_screen`, `assistant_gets_earlier_messages`, `every_reply_can_be_rated`, `rating_kept_after_next_message`, `attachment_reaches_assistant`, `new_conversation_starts_empty`, `earlier_conversation_reopens`.

**Guidance checks:**

| Check | Lint rule | Why |
|---|---|---|
| `streams_with_write_stream` | held out | chat-ui.md: use st.write_stream for token-by-token display, not a placeholder rewritten in a loop. |
| `files_through_chat_input` | held out | chat-ui.md: attach files to a message with st.chat_input(accept_file=...). |
| `ratings_with_feedback` | codified | selection-widgets.md, chat-ui.md: ratings with st.feedback, not buttons. |
| `ratings_persist` | held out | chat-ui.md: persist_state='session' keeps a rating while its message isn't drawn, such as when another conversation is open. |
| `stable_message_ids` | held out | chat-ui.md: give every message a stable ID and key per-message widgets with it; index keys collide across conversations. |
| `no_emoji_in_title` | codified | SKILL.md, design.md: Material Symbols over emojis in titles and labels. |
