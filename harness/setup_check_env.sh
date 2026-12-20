#!/usr/bin/env bash
# Create the host environment the checks run in: the same packages as the
# sandbox image (harness/sandbox/requirements.txt), without Playwright's
# browser. The checks don't depend on the skill variant.
#
# Usage: harness/setup_check_env.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ENV_DIR="$ROOT/envs/checks"

rm -rf "$ENV_DIR"
uv venv --quiet --python "${PYTHON:-3.12}" "$ENV_DIR"
uv pip install --quiet --python "$ENV_DIR/bin/python" -r "$ROOT/harness/sandbox/requirements.txt"
echo "Check environment ready: $ENV_DIR"
