#!/usr/bin/env bash
# Run the evaluation with one OpenRouter model.
#
# Usage:
#   ./run.sh MODEL [--repetitions N] [--jobs N] [--variants V ...] [--tasks T ...]
#                  [--thinking LEVEL] [--force] [--yes]
#
# Examples:
#   ./run.sh qwen/qwen4-35b-a3b                  # 1 run of every variant x task
#   ./run.sh qwen/qwen4-35b-a3b --repetitions 3 --variants no-skill baseline scripts-only --tasks lost-items
#   ./run.sh qwen/qwen4-35b-a3b --repetitions 2 --jobs 1   # one run at a time
#
# --repetitions is how many times each variant runs each task (default 1), and
# --jobs how many runs execute at the same time (default 8).
#
# Results go to runs/<model>/<variant>/<task>/r<n>/, and report/ is rebuilt at
# the end. Existing runs are skipped unless --force is given.
set -euo pipefail

cd "$(dirname "$0")"

if [ "$#" -lt 1 ] || [[ "$1" == -* ]]; then
  awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"
  exit 1
fi
MODEL="$1"
shift
REPETITIONS=1
ASSUME_YES=0
ARGS=()
while [ "$#" -gt 0 ]; do
  case "$1" in
    --repetitions)
      [[ "${2:-}" =~ ^[1-9][0-9]*$ ]] || { echo "error: --repetitions needs a positive number" >&2; exit 1; }
      REPETITIONS="$2"
      shift 2
      ;;
    --yes) ASSUME_YES=1; shift ;;
    *) ARGS+=("$1"); shift ;;
  esac
done

# Preflight: everything a run needs, so a batch doesn't fail halfway.
fail() { echo "error: $*" >&2; exit 1; }
command -v openshell >/dev/null || fail "openshell is not installed"
podman image exists localhost/streamlit-skill-eval:latest \
  || fail "image missing; build it with: podman build -f harness/sandbox/Containerfile -t localhost/streamlit-skill-eval:latest ."
openshell provider get openrouter >/dev/null 2>&1 \
  || fail "OpenShell provider 'openrouter' missing; see 'Setup' in README.md"
[ -x envs/checks/bin/python ] || fail "check environment missing; run harness/setup_check_env.sh"

# The model must exist on OpenRouter: pi otherwise sends an unknown ID and can
# exit without doing anything. The public model list needs no key.
python3 - "$MODEL" <<'EOF' || exit 1
import difflib
import json
import sys
import urllib.request

model = sys.argv[1]
try:
    with urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=30) as response:
        ids = [m["id"] for m in json.load(response)["data"]]
except OSError as error:
    print(f"warning: couldn't check the model ID against OpenRouter: {error}", file=sys.stderr)
    sys.exit(0)
if model.endswith(":batch"):
    print(
        f"error: '{model}' is a batch-only model: OpenRouter serves it through its"
        " asynchronous batch API, not the chat endpoint pi uses, so every request"
        f" fails. Use '{model.removesuffix(':batch')}'.",
        file=sys.stderr,
    )
    sys.exit(1)
if model not in ids:
    close = difflib.get_close_matches(model, ids, n=5, cutoff=0.6)
    hint = f" Did you mean: {', '.join(close)}?" if close else ""
    print(f"error: '{model}' is not an OpenRouter model ID.{hint}", file=sys.stderr)
    sys.exit(1)
EOF

# Count the runs this will start, so a paid batch is never a surprise.
PLANNED="$(python3 - "$MODEL" "$REPETITIONS" "${ARGS[@]}" <<'EOF'
import sys
from pathlib import Path

sys.path.insert(0, "harness")
import run

model, repetitions, rest = sys.argv[1], int(sys.argv[2]), sys.argv[3:]

def values(flag):
    if flag not in rest:
        return None
    i = rest.index(flag) + 1
    out = []
    while i < len(rest) and not rest[i].startswith("--"):
        out.append(rest[i])
        i += 1
    return out

variants = values("--variants") or run._variant_names()
tasks = values("--tasks") or run._task_names()
if variants == ["all"]:
    variants = run._variant_names()
if tasks == ["all"]:
    tasks = run._task_names()
force = "--force" in rest
base = Path("runs") / run.model_dir_name(model)
todo = sum(
    force or not run._finished(base / v / t / f"r{r}")
    for r in range(1, repetitions + 1)
    for t in tasks
    for v in variants
)
print(f"{todo} {len(variants)} {len(tasks)}")
EOF
)"
read -r TODO NVARIANTS NTASKS <<<"$PLANNED"
echo "Model $MODEL: $TODO new runs ($NVARIANTS variants x $NTASKS tasks x $REPETITIONS repetitions, finished ones skipped)."
if [ "$TODO" -eq 0 ]; then
  exit 0
fi
if [ "$ASSUME_YES" -ne 1 ]; then
  read -r -p "Each run is billed by OpenRouter. Start? [y/N] " answer
  [[ "$answer" =~ ^[Yy]$ ]] || exit 1
fi

python3 harness/run.py --model "$MODEL" --repetitions "$REPETITIONS" "${ARGS[@]}"
python3 harness/analyze.py >/dev/null
python3 harness/results.py >/dev/null
echo "Report: report/results.md (every run: report/runs.md)"
