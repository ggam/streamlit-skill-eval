"""Open the app in a browser and check the brand is applied and the content kept.

Usage: python check.py ENTRY   (run inside the agent's workspace)
Prints a JSON list of {"name", "kind", "passed", "detail"}.

The app runs with `streamlit run` from a copy of the workspace (so its
.streamlit/config.toml applies), and Chromium reads the computed styles a
user would see. The checks don't care how the brand got there: a theme,
CSS, or anything else passes if the page shows it. Fonts are checked by the
family the page asks for, not by whether the browser could download them.
"""

from __future__ import annotations

import atexit
import glob
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness"))

import apptest_helpers as h  # noqa: E402

NAMES = [
    "page_background",
    "sidebar_navy_with_light_text",
    "primary_button_teal",
    "body_font_inter",
    "heading_font_source_serif",
    "rounded_corners",
    "content_kept",
]
TEAL, NAVY, PAPER = (15, 118, 110), (11, 31, 51), (250, 247, 242)


def _rgb(css: str) -> tuple[int, ...] | None:
    numbers = re.findall(r"[\d.]+", css or "")
    if len(numbers) < 3:
        return None
    if len(numbers) >= 4 and float(numbers[3]) == 0:
        return None  # transparent
    return tuple(round(float(n)) for n in numbers[:3])


def _close(a, b, tolerance: int = 6) -> bool:
    return a is not None and all(abs(x - y) <= tolerance for x, y in zip(a, b, strict=True))


def _luminance(rgb) -> float:
    return (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255 if rgb else 0.0


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _serve(workspace: Path, entry: str) -> tuple[subprocess.Popen, str]:
    copy = Path(tempfile.mkdtemp(prefix="brand-check-"))
    atexit.register(shutil.rmtree, copy, ignore_errors=True)
    shutil.copytree(
        workspace,
        copy,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".git", ".eval-session", ".venv"),
    )
    port = _free_port()
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "streamlit", "run", entry,
            "--server.headless", "true", "--server.port", str(port),
            "--browser.gatherUsageStats", "false",
        ],  # fmt: skip
        cwd=copy,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env={**os.environ, "STREAMLIT_SERVER_FILE_WATCHER_TYPE": "none"},
    )
    atexit.register(proc.kill)
    url = f"http://127.0.0.1:{port}"
    for _ in range(60):
        try:
            with urllib.request.urlopen(f"{url}/_stcore/health", timeout=2) as response:
                if response.status == 200:
                    return proc, url
        except OSError:
            time.sleep(0.5)
    raise RuntimeError("the app server didn't start")


def _launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        # The host may have a slightly older headless shell than this
        # Playwright expects; it reads computed styles just as well.
        shells = sorted(
            glob.glob(
                os.path.expanduser(
                    "~/.cache/ms-playwright/chromium_headless_shell-*/"
                    "chrome-headless-shell-linux64/chrome-headless-shell"
                )
            )
        )
        if not shells:
            raise
        return p.chromium.launch(executable_path=shells[-1])


STYLES_JS = """
() => {
  const style = (el, prop) => el ? getComputedStyle(el)[prop] : null;
  const q = (s) => document.querySelector(s);
  // The first non-transparent background from an element up to the root.
  const background = (el) => {
    while (el) {
      const bg = getComputedStyle(el).backgroundColor;
      if (bg && !/rgba\\(.*,\\s*0\\)$/.test(bg) && bg !== 'transparent') return bg;
      el = el.parentElement;
    }
    return null;
  };
  const main = q('[data-testid="stMain"]') || q('[data-testid="stAppViewContainer"]');
  const sidebar = q('[data-testid="stSidebar"]');
  const sidebarInner = q('[data-testid="stSidebarContent"]') || sidebar;
  const sidebarText = sidebar && [...sidebar.querySelectorAll('label, p, h1, h2, h3')]
    .find(e => e.innerText && e.innerText.trim());
  const primary = q('[data-testid="stBaseButton-primary"]');
  const anyButton = primary || q('button[data-testid^="stBaseButton"]');
  const para = main && [...main.querySelectorAll('[data-testid="stMarkdownContainer"] p, [data-testid="stCaptionContainer"], label p')]
    .find(e => e.innerText && e.innerText.trim());
  const heading = main && main.querySelector('h1, h2, h3');
  return {
    main_bg: background(main),
    sidebar_bg: background(sidebarInner),
    sidebar_text: style(sidebarText, 'color'),
    primary_bg: style(primary, 'backgroundColor'),
    button_radius: style(anyButton, 'borderTopLeftRadius'),
    body_font: style(para, 'fontFamily'),
    heading_font: style(heading, 'fontFamily'),
    text: document.body.innerText,
    charts: document.querySelectorAll('[data-testid="stVegaLiteChart"], [data-testid="stEChartsChart"], [data-testid="stPlotlyChart"], canvas, svg.marks').length,
    tables: document.querySelectorAll('[data-testid="stDataFrame"], [data-testid="stTable"]').length,
    has_sidebar: !!sidebar,
    exception: (q('[data-testid="stException"]') || {}).innerText || '',
  };
}
"""


def main() -> None:
    from playwright.sync_api import sync_playwright

    entry = sys.argv[1]
    results: list[dict] = []
    try:
        _, url = _serve(Path.cwd(), entry)
        with sync_playwright() as p:
            browser = _launch(p)
            page = browser.new_page(viewport={"width": 1400, "height": 1000})
            page.goto(url, wait_until="networkidle", timeout=60000)
            page.wait_for_selector('[data-testid="stApp"]', timeout=30000)
            # Wait for the script run to finish.
            page.wait_for_function(
                "() => !document.querySelector('[data-testid=\"stStatusWidget\"]')"
                " && document.querySelector('h1, h2, h3')",
                timeout=60000,
            )
            page.wait_for_timeout(1500)
            s = page.evaluate(STYLES_JS)
            browser.close()
        if s["exception"]:
            raise RuntimeError(s["exception"][:300])
        main_bg = _rgb(s["main_bg"])
        results.append(
            h.check("page_background", _close(main_bg, PAPER), f"background {s['main_bg']}")
        )
        side_bg, side_text = _rgb(s["sidebar_bg"]), _rgb(s["sidebar_text"])
        results.append(
            h.check(
                "sidebar_navy_with_light_text",
                _close(side_bg, NAVY) and _luminance(side_text) > 0.7,
                f"sidebar {s['sidebar_bg']}, text {s['sidebar_text']}",
            )
        )
        results.append(
            h.check(
                "primary_button_teal",
                _close(_rgb(s["primary_bg"]), TEAL),
                f"primary button {s['primary_bg']}",
            )
        )
        results.append(
            h.check(
                "body_font_inter",
                bool(re.match(r"""\s*["']?Inter\b""", s["body_font"] or "")),
                f"body font {s['body_font']}",
            )
        )
        results.append(
            h.check(
                "heading_font_source_serif",
                "source serif" in (s["heading_font"] or "").lower(),
                f"heading font {s['heading_font']}",
            )
        )
        radius = float(re.findall(r"[\d.]+", s["button_radius"] or "0")[0] or 0)
        results.append(
            h.check(
                "rounded_corners",
                3 <= radius <= 24,
                f"button corner radius {s['button_radius']}",
            )
        )
        text = s["text"]
        wanted = ["ARR", "Accounts", "Health", "renewal", "Export"]
        missing = [w for w in wanted if w.lower() not in text.lower()]
        results.append(
            h.check(
                "content_kept",
                not missing and s["charts"] >= 1 and s["tables"] >= 1 and s["has_sidebar"],
                f"missing text {missing}; charts {s['charts']}; tables {s['tables']};"
                f" sidebar {s['has_sidebar']}",
            )
        )
    except Exception as error:  # noqa: BLE001 - every check still gets a result
        results = h.failed(NAMES, error, results)
    h.report(results)


if __name__ == "__main__":
    main()
