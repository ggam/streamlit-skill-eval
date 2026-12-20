# Harness

Runs the tasks in sandboxes, scores them, and builds the reports.

| File | What it does |
|---|---|
| `run.py` | One run per sandbox (started through `../run.sh`). |
| `checks.py` | Scores a workspace: the app runs, `ty`, the task's `check.py`, the static guidance checks. |
| `apptest_helpers.py` | Shared helpers for the tasks' `check.py` scripts. |
| `verify_runs.py` | Confirms each execution is valid (see below). |
| `rescore.py` | Reruns the checks on saved runs after a check changes. |
| `results.py` | Writes `report/results.md`, per task group and model. |
| `analyze.py` | Writes `report/runs.md` and `report/runs.csv`, per run. |
| `tasks_index.py` | Writes `tasks/README.md` from the tasks' `task.toml`. |
| `verification_overhead.py` | Lists what agents did after their first edit besides one passing check. |
| `session_metrics.py` | Reads pi's session files (tokens, requests, whether the agent checked the app at runtime). |
| `skill_assets/` | The two scripts the `baseline-scripts` and `scripts-only` variants ship. |
| `sandbox/` | The sandbox image, the OpenRouter provider profile, and the network policy. |
| `setup_check_env.sh` | Creates the host environment the checks run in. |

## A run

1. A fresh OpenShell sandbox starts from [`sandbox/Containerfile`](sandbox/Containerfile):
   Streamlit installed from PyPI as a user would
   (`streamlit-nightly==1.68.1.dev20261219`, the build streamlit/streamlit#18447
   is based on), `ty`, `ruff`, `pytest`, Playwright with Chromium, and pi
   1.10.0 from npm.
2. The task's fixture is copied to `/workspace` and committed to git, as in a
   real repository. The variant's skill replaces the bundled one inside the
   installed Streamlit package, so the agent sees the same path in every
   variant.
3. pi runs the task's prompt once, non-interactively, with thinking set to
   `high`, the variant's skill as its only skill, and no MCP servers,
   context files or prompt templates.
4. The session and the workspace are downloaded and the sandbox deleted.
   The checks run on the host, against that copy.

`verify_runs.py` then checks what no rescoring can fix: the right model and
settings, the exact prompt, the variant's files as the agent read them, a
normal stop, and no provider errors. `run.py` treats a run whose session
ends in a provider error as unfinished and redoes it on the next start; a
run with an error mid-session that still finished has to be deleted and
rerun by hand.

## Isolation

- **No credentials inside.** pi sees a placeholder in `OPENROUTER_API_KEY`;
  OpenShell adds the real key to requests to `openrouter.ai`, and only for
  pi's own process ([`provider-openrouter.yaml`](sandbox/provider-openrouter.yaml)).
- **No other network.** [`policy.yaml`](sandbox/policy.yaml) adds no
  endpoints, so the agent can reach OpenRouter and nothing else; nothing can
  be installed, and the Python environment is read-only.
- **No variant names, no checks.** The agent never sees which variant it
  runs, and the checks, including each task's `check.py` and reference
  solution, never enter the sandbox.
- **A bootstrap skill.** The Streamlit wheel also ships a small bootstrap
  skill at `streamlit/.agents/meta-skill/`, left in place: it only prints the
  bundled skill's path (the variant's skill, or an empty folder in
  `no-skill`). `verify_runs.py` lists any run that opens it.

## Reproduce

Requirements: `uv`, `podman`, OpenShell with a running gateway, and an
OpenRouter API key. From the repository root:

```bash
# 1. The image every sandbox starts from.
podman build -f harness/sandbox/Containerfile -t localhost/streamlit-skill-eval:latest .

# 2. The OpenRouter provider. The key stays in OpenShell's gateway.
openshell profile import --file harness/sandbox/provider-openrouter.yaml
OPENROUTER_API_KEY=... openshell provider create --name openrouter --type openrouter \
  --credential OPENROUTER_API_KEY

# 3. The host environment the checks run in.
harness/setup_check_env.sh

# 4. The runs: simple tasks, then complex tasks.
./run.sh qwen/qwen4-35b-a3b --repetitions 3 --variants no-skill baseline scripts-only \
  --tasks nested-button chat-over-data auto-refresh share-via-url lost-items many-customers add-feature-legacy new-app-from-csv
./run.sh qwen/qwen4-35b-a3b --repetitions 3 --variants baseline baseline-scripts \
  --tasks bi-dashboard legacy-multipage catalog-editor heavy-report support-chat brand-restyle

# 5. Verify and summarize.
python3 harness/verify_runs.py
python3 harness/results.py
```

`run.sh` checks the setup, prints how many new runs it will start, and asks
before starting, since OpenRouter bills each one (`--yes` skips the
question). Finished runs are skipped unless `--force` is given; runs cut
short are redone. `--jobs` sets how many run at once (default 8).
