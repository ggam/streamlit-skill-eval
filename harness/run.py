"""Run pi on evaluation tasks in OpenShell sandboxes and save the trajectories.

Each run gets a fresh sandbox from the image in harness/sandbox/Containerfile,
with the OpenRouter provider attached and harness/sandbox/policy.yaml applied:

1. The task's fixture goes to /workspace, the skill variant to /tmp/skill
   (which the installed Streamlit package links to), and pi's settings to
   /tmp/pi-agent. The sandbox never receives the API key: OpenShell adds it to
   requests to openrouter.ai.
2. pi refreshes its OpenRouter model list, then runs the task with only the
   variant's skill loaded.
3. The session and the workspace are downloaded, and the sandbox is deleted.
4. The checks run on the host, against the downloaded workspace, so nothing
   about them is ever visible inside the sandbox.

Results go to runs/<model>/<variant>/<task>/r<n>/. Use run.sh to start runs.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))

import checks  # noqa: E402
import session_metrics  # noqa: E402

IMAGE = "localhost/streamlit-skill-eval:latest"
PROVIDER = "openrouter"
POLICY = ROOT / "harness" / "sandbox" / "policy.yaml"
# The environment the host-side checks run in (see harness/setup_check_env.sh).
CHECK_ENV = ROOT / "envs" / "checks"

# The pi command inside the sandbox. The prompt is read from a file so no
# quoting is needed, and the skill path is the one inside the installed
# Streamlit package. pi's output stream is large and the session file holds
# the trajectory, so only its end is kept, in the log, to show API errors.
_PI_COMMAND = """
# OpenShell's exec does not apply the image's environment variables, so set
# them here: pi's shell, and every command the agent runs, inherit them.
export PATH="/opt/venv/bin:$PATH" VIRTUAL_ENV=/opt/venv \\
  UV_PROJECT_ENVIRONMENT=/opt/venv UV_NO_SYNC=1 UV_PYTHON_INSTALL_DIR=/opt/python \\
  PI_CODING_AGENT_DIR=/tmp/pi-agent STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
pi update --models >/dev/null 2>&1 || true
# The no-skill control uploads an empty skill folder: pi then gets no skill.
if [ -f /tmp/skill/SKILL.md ]; then
  set -- --skill "$(cat /opt/skill-path)"
else
  set --
fi
pi \\
  --model "openrouter/$MODEL" \\
  --thinking "$THINKING" \\
  --session-dir /tmp/session \\
  --no-skills "$@" \\
  --no-mcp --no-context-files --no-prompt-templates --no-themes --no-approve \\
  --mode json -p "$(cat /tmp/prompt.md)" > /tmp/pi-output.jsonl
status=$?
echo "--- end of pi output:"
tail -c 3000 /tmp/pi-output.jsonl
exit $status
"""

# OpenShell only downloads from /workspace, so the session is copied there
# after pi exits, when the agent can no longer see it.
_COPY_SESSION = (
    "rm -rf /workspace/.eval-session && mkdir -p /workspace/.eval-session"
    " && cp -a /tmp/session/. /workspace/.eval-session/ 2>/dev/null; true"
)


def _variant_names() -> list[str]:
    return sorted(p.name for p in (ROOT / "variants").iterdir() if p.is_dir())


def _task_names() -> list[str]:
    return sorted(p.name for p in (ROOT / "tasks").iterdir() if p.is_dir())


def model_dir_name(model: str) -> str:
    """A folder name for an OpenRouter model ID, such as ``qwen/qwen4-35b``."""
    return model.replace("/", "--").replace(":", "-")


def _openshell(
    *args: str, timeout: int | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["openshell", *args],
        capture_output=True,
        # The agent's output can hold any bytes (a binary file it printed);
        # failing to decode it would lose the run, so replace them.
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        stdin=subprocess.DEVNULL,
    )


def _finished(out: Path) -> bool:
    """A run with a result, not one whose sandbox failed before pi started."""
    result = out / "result.json"
    if not result.exists():
        return False
    # These failures happen before pi starts, so the run never happened; a
    # negative exit code means pi was killed by a signal (-2: Ctrl+C), so the
    # run was cut short. Both are retried.
    recorded = json.loads(result.read_text())
    exit_code = recorded.get("exit_code")
    # pi exits 0 when the provider rejects the model; the session then ends
    # with an error and the agent never worked.
    if (recorded.get("metrics") or {}).get("stop_reason") == "error":
        return False
    if isinstance(exit_code, int):
        return exit_code >= 0
    return exit_code not in ("sandbox-create-failed", "upload-failed")


def _stage(tmp: Path, task_dir: Path, variant: str, prompt: str) -> Path:
    """Lay out the files to upload, named as they must appear in the sandbox."""
    stage = tmp / "stage"
    shutil.copytree(task_dir / "fixture", stage / "fixture")
    shutil.copytree(ROOT / "variants" / variant, stage / "skill")
    (stage / "pi-agent").mkdir(parents=True)
    (stage / "pi-agent" / "settings.json").write_text(
        json.dumps({"defaultProvider": PROVIDER, "quietStartup": True}, indent=2)
    )
    (stage / "prompt.md").write_text(prompt)
    return stage


def _run_in_sandbox(
    name: str,
    stage: Path,
    out: Path,
    *,
    model: str,
    thinking: str,
    timeout_s: int,
) -> int | str:
    """Create the sandbox, run pi, and download the results. Returns pi's exit code."""
    log = out / "sandbox.log"

    def record(step: str, proc: subprocess.CompletedProcess[str]) -> None:
        with log.open("a") as f:
            f.write(f"## {step}: exit {proc.returncode}\n{proc.stdout}{proc.stderr}\n")

    created = _openshell(
        "sandbox", "create", "--name", name, "--from", IMAGE,
        "--provider", PROVIDER, "--policy", str(POLICY),
        "--detach", "--no-tty", "--no-credential-warnings",
        timeout=600,
    )  # fmt: skip
    record("create", created)
    if created.returncode != 0:
        return "sandbox-create-failed"

    for local, dest in [
        (stage / "skill", "/tmp"),
        (stage / "pi-agent", "/tmp"),
        (stage / "prompt.md", "/tmp"),
        (stage / "fixture", "/tmp"),
    ]:
        uploaded = _openshell(
            "sandbox", "upload", "--no-git-ignore", name, str(local), dest, timeout=300
        )
        record(f"upload {local.name}", uploaded)
        if uploaded.returncode != 0:
            return "upload-failed"
    moved = _openshell(
        "sandbox", "exec", "--no-tty", name, "--",
        "sh", "-c",
        # The fixture is the project's last commit, as in a real repository,
        # so git diff (and lint_app.py) can tell the agent's changes apart.
        "cp -a /tmp/fixture/. /workspace/ && rm -rf /tmp/fixture && cd /workspace"
        " && git init -q && git add -A"
        " && git -c user.name=developer -c user.email=developer@example.invalid"
        " commit -qm 'Initial commit'",
        timeout=120,
    )  # fmt: skip
    record("move fixture", moved)

    try:
        ran = _openshell(
            "sandbox", "exec", "--no-tty", "--workdir", "/workspace",
            "--env", f"MODEL={model}", "--env", f"THINKING={thinking}",
            name, "--", "sh", "-c", _PI_COMMAND,
            timeout=timeout_s,
        )  # fmt: skip
        record("pi", ran)
        exit_code: int | str = ran.returncode
    except subprocess.TimeoutExpired:
        exit_code = "timeout"

    copied = _openshell(
        "sandbox", "exec", "--no-tty", name, "--", "sh", "-c", _COPY_SESSION,
        timeout=120,
    )  # fmt: skip
    record("copy session", copied)
    (out / "workspace").mkdir(parents=True, exist_ok=True)
    downloaded = _openshell(
        "sandbox", "download", name, "/workspace", str(out / "workspace"), timeout=300
    )
    record("download /workspace", downloaded)
    session = out / "workspace" / ".eval-session"
    if session.exists():
        session.rename(out / "session")
    return exit_code


def _scrub_host_paths(out: Path) -> None:
    """Replace the host's home folder in a run's saved text files.

    The sandbox hides host paths, but the kernel still lists the container's
    overlay folders (under the host user's home) in /proc/mounts, so an agent
    that runs ``mount`` sees them.
    """
    home = str(Path.home())
    for path in out.rglob("*"):
        if not path.is_file():
            continue
        try:
            text = path.read_text()
        except (UnicodeDecodeError, OSError):
            continue
        if home in text:
            path.write_text(text.replace(home, "/home/user"))


def run_one(
    model: str,
    variant: str,
    task: str,
    rep: int,
    *,
    thinking: str,
    timeout_s: int,
    force: bool,
    progress: str = "",
) -> Path:
    out = ROOT / "runs" / model_dir_name(model) / variant / task / f"r{rep}"
    if _finished(out) and not force:
        print(f"skip {out.relative_to(ROOT)} (done; pass --force to rerun)")
        return out
    # A folder without a finished result is a run that was interrupted or never
    # started: start over.
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    task_dir = ROOT / "tasks" / task
    spec = tomllib.loads((task_dir / "task.toml").read_text())
    tmp = Path(tempfile.mkdtemp(prefix="skill-eval-"))
    stage = _stage(tmp, task_dir, variant, spec["prompt"].strip())
    # OpenShell limits sandbox names to 19 characters.
    name = f"sse-{uuid.uuid4().hex[:12]}"

    print(f"run  [{progress}] {variant} / {task} / r{rep} in sandbox {name}", flush=True)
    started = time.monotonic()
    try:
        exit_code = _run_in_sandbox(
            name, stage, out, model=model, thinking=thinking, timeout_s=timeout_s
        )
    finally:
        _openshell("sandbox", "delete", name, timeout=120)
        shutil.rmtree(tmp, ignore_errors=True)
    elapsed = time.monotonic() - started

    # Drop caches and anything the agent left that isn't part of its answer.
    workspace = out / "workspace"
    workspace.mkdir(exist_ok=True)  # Empty when the sandbox step failed.
    for pattern in (
        ".git",
        ".venv",
        "__pycache__",
        ".ruff_cache",
        ".pytest_cache",
        ".mypy_cache",
    ):
        for path in list(workspace.rglob(pattern)):
            shutil.rmtree(path, ignore_errors=True)
    diff = subprocess.run(
        ["diff", "-ruN", "fixture", str(workspace)],
        cwd=task_dir,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    (out / "workspace.diff").write_text(diff.stdout)

    _scrub_host_paths(out)
    session_files = sorted((out / "session").rglob("*.jsonl"))
    if not session_files and exit_code == 0:
        # pi can exit cleanly without doing anything, for example on an
        # unknown model; sandbox.log has the end of its output.
        exit_code = "no-session"
    elif session_files and exit_code == 0:
        last = session_metrics.from_session(session_files[0]).get("stop_reason")
        if last == "error":
            # The provider rejected a request (the session has the message);
            # pi still exits 0. The run is redone next time.
            exit_code = "provider-error"
    result = {
        "model": model,
        "variant": variant,
        "task": task,
        "rep": rep,
        "thinking": thinking,
        "exit_code": exit_code,
        "elapsed_s": round(elapsed, 1),
        "metrics": session_metrics.from_session(session_files[0])
        if session_files
        else None,
        "checks": checks.run(spec, workspace, CHECK_ENV, task_dir),
    }
    (out / "result.json").write_text(json.dumps(result, indent=2))
    # The checks run on the host, so their error details can name host paths.
    _scrub_host_paths(out)
    metrics = result["metrics"] or {}
    passed = sum(c["passed"] for c in result["checks"])
    print(
        f"done [{progress}] {variant} / {task} / r{rep}: exit={exit_code} {elapsed:.0f}s"
        f" checks {passed}/{len(result['checks'])}"
        f" tokens {metrics.get('total_tokens', 0):,}",
        flush=True,
    )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", required=True, help="OpenRouter model ID.")
    parser.add_argument(
        "--repetitions", type=int, default=1, help="Runs of each variant on each task."
    )
    parser.add_argument("--variants", nargs="+", default=["all"])
    parser.add_argument("--tasks", nargs="+", default=["all"])
    parser.add_argument("--thinking", default="high")
    parser.add_argument("--timeout", type=int, default=3600, help="Seconds per run.")
    parser.add_argument("--force", action="store_true", help="Rerun existing runs.")
    parser.add_argument(
        "--jobs", type=int, default=8, help="Runs to execute at the same time."
    )
    args = parser.parse_args()

    if not (CHECK_ENV / "bin" / "python").exists():
        sys.exit(f"Missing {CHECK_ENV}; run harness/setup_check_env.sh first.")
    variants = _variant_names() if args.variants == ["all"] else args.variants
    tasks = _task_names() if args.tasks == ["all"] else args.tasks
    # Interleave variants so a drifting endpoint affects them evenly, and
    # finish each round of runs before the next one starts.
    jobs = [
        (variant, task, rep)
        for rep in range(1, args.repetitions + 1)
        for task in tasks
        for variant in variants
    ]
    base = ROOT / "runs" / model_dir_name(args.model)
    pending = [
        job
        for job in jobs
        if args.force or not _finished(base / job[0] / job[1] / f"r{job[2]}")
    ]
    if len(pending) < len(jobs):
        print(f"Skipping {len(jobs) - len(pending)} finished runs.", flush=True)

    def run_job(numbered: tuple[int, tuple[str, str, int]]) -> None:
        number, (variant, task, rep) = numbered
        try:
            run_one(
                args.model,
                variant,
                task,
                rep,
                thinking=args.thinking,
                timeout_s=args.timeout,
                force=args.force,
                progress=f"{number}/{len(pending)}",
            )
        except Exception as error:  # noqa: BLE001 - one failed run must not stop the rest
            print(f"FAIL {variant} / {task} / r{rep}: {type(error).__name__}: {error}", flush=True)

    # Each run has its own sandbox, temporary folder, and results folder, so
    # runs don't share state. Threads are enough: each one mostly waits on
    # OpenShell and the model.
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        list(pool.map(run_job, enumerate(pending, start=1)))


if __name__ == "__main__":
    main()
