---
name: developing-with-streamlit
description: "Use this skill before working on Streamlit apps (st., streamlit_app.py, .streamlit/config.toml) or Streamlit custom components — creating, editing, debugging, styling, theming, testing, performance (caching, fragments, slow reruns), session state, accessibility, or deploying. Also use it for new interactive dashboards and data apps even when the user does not mention Streamlit: KPI/BI reports (or BI modernization/migration), forecasting/what-if simulators, approval workflows with editable tables and writeback, AI chat over data, internal data tools, or turning scripts, notebooks, SQL queries, or CSVs into interactive web apps. Skip standalone data analysis, edits to existing non-Streamlit apps (unless migrating to Streamlit), and requests targeting another UI framework or BI tool. Read before coding for version-matched docs, latest features, and starter templates instead of outdated patterns."
license: Apache-2.0
metadata:
  author: streamlit
  version: "1.68"
---

# Developing with Streamlit

The workflow for creating or changing a Streamlit app.

## Workflow

1. **Find the app's entry point** if the request doesn't name it: `streamlit_app.py` or `app.py` at the root, the file that calls `st.navigation`, or the only root-level file that imports Streamlit.
2. **Edit the code**, preserving existing functionality. When the project configures `ruff`, run `ruff check` and `ruff format --check`.
3. **Check the change** with one command, using the Python environment the app runs in:

   ```bash
   python <this skill's directory>/assets/scripts/check_app.py app.py \
       [--query NAME=VALUE] [--page PAGE] [--set KEY_OR_LABEL=VALUE] [--click KEY_OR_LABEL] [--chat TEXT] ...
   ```

   It type checks the app's folder with `ty` (when installed), then runs the app headless with `st.testing.v1.AppTest`: first with the given query parameters, then once after each `--page` (switch to another page by URL path, title, or file), `--set` (a widget value, JSON when it parses), `--click` (a button, or flipping a checkbox or toggle) and `--chat` (a message to `st.chat_input`), in order. It also runs every page of a multipage app and tries every input widget once with another value. It prints `OK` or `FAILED` with each problem and the app line it came from, then a summary of the last page: widgets, metrics, tables, chat messages, Session State, and the URL a user would copy. It needs no server.

   Run it once, with the steps that exercise what you changed. If it prints `OK` and the widgets and text are what you expect, the check is done: don't repeat it or start a server. If it prints `FAILED`, fix the problems and run the same command again.

   Then lint what you changed, from the app's folder:

   ```bash
   python <this skill's directory>/assets/scripts/lint_app.py
   ```

   It reads the source only and lists, one line each, what in the lines you changed (from `git diff`) goes against current Streamlit practice, with the reference that explains it: `error` for deprecated or removed APIs and other rules, `warn` for preferences. Fix the errors, and apply a warning unless the app or the request needs otherwise. Findings in code you didn't change are only counted; leave them unless the user asked you to modernize the app.

   If the app needs credentials, secrets, or services you don't have, say so instead of changing the code to make it run.
4. **Tell the user how to see the change**: if the app is already running, saved edits show up after a rerun or page refresh; otherwise, start it with `streamlit run [path/to/app.py]`. Don't check for running processes.

## Stopping Points

- Ask before running the app when it could have external side effects, such as database writes, emails, or paid API calls.
- Ask before starting the Streamlit app for the user.
- Ask before upgrading Streamlit.
