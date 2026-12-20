"""Edit the catalog through the app's table editor and check what gets saved.

Usage: python check.py ENTRY   (run inside the agent's workspace)
Prints a JSON list of {"name", "kind", "passed", "detail"}.

Each scenario runs on a fresh copy of the workspace, so products.csv starts
from the agent's version every time and the workspace itself is never
changed. Edits go in the way the browser sends them: as the editor's edit
state (edited_rows, added_rows, deleted_rows) in Session State, under the
editor's key or, without one, its element ID. Then the scenario clicks the
first button whose label mentions saving (an app that saves on every edit
needs none) and reads products.csv back.

Rows are matched by SKU, whether the editor shows it as a column or as the
index, and columns by name, ignoring case.
"""

from __future__ import annotations

import atexit
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness"))

import apptest_helpers as h  # noqa: E402
import pandas as pd  # noqa: E402

import streamlit as st  # noqa: E402

NAMES = [
    "table_editor_adds_and_deletes",
    "edit_saved",
    "edit_shown_after_save",
    "add_saved",
    "delete_saved",
    "nonpositive_price_rejected",
    "duplicate_sku_rejected",
]
CATALOG = "products.csv"
SAVE = re.compile(r"save|apply|commit|update", re.I)
NEW_ROW = {
    "sku": "NEW-9001",
    "name": "Test item",
    "category": "Hardware",
    "price": 50.0,
    "stock": 1,
    "active": True,
}


class Scenario:
    """A fresh copy of the workspace and an app run in it."""

    def __init__(self, workspace: Path, entry: str) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="catalog-check-"))
        atexit.register(shutil.rmtree, self.dir, ignore_errors=True)
        shutil.copytree(
            workspace,
            self.dir,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns(".git", ".eval-session", ".venv"),
        )
        os.chdir(self.dir)
        st.cache_data.clear()
        st.cache_resource.clear()
        self.entry = str(self.dir / entry)
        self.at = h.run(self.entry)
        if self.at.exception:
            raise RuntimeError(h.errors(self.at)[0])
        self.before = self.catalog()

    def catalog(self) -> pd.DataFrame:
        return pd.read_csv(self.dir / CATALOG)

    def editor(self):
        editors = [e for e in self.at.data_editor if e.editing_mode != "read_only"]
        if not editors:
            raise LookupError("no table editor (st.data_editor) on the page")
        return editors[0]

    def columns(self) -> dict[str, str]:
        """Our field name -> the editor's column name."""
        value = self.editor().value
        names = {str(c).lower(): str(c) for c in value.columns}
        if value.index.name and str(value.index.name).lower() == "sku":
            names["sku"] = "_index"
        return names

    def position(self, sku: str) -> int:
        value = self.editor().value
        cols = self.columns()
        skus = value.index if cols.get("sku") == "_index" else value[cols["sku"]]
        matches = [i for i, s in enumerate(skus) if str(s) == sku]
        if not matches:
            raise LookupError(f"SKU {sku} not in the editor")
        return matches[0]

    def edit(self, edited=None, added=None, deleted=None) -> None:
        cols = self.columns()
        state = {
            "edited_rows": {
                pos: {cols[k]: v for k, v in change.items()} for pos, change in (edited or {}).items()
            },
            "added_rows": [
                {cols[k]: v for k, v in row.items() if k in cols} for row in (added or [])
            ],
            "deleted_rows": list(deleted or []),
        }
        editor = self.editor()
        self.at.session_state[editor.key or editor.proto.id] = state
        self.at.run()
        button = next((b for b in self.at.button if SAVE.search(str(b.label))), None)
        if button is not None:
            button.click().run()

    def warned(self) -> bool:
        return bool(len(self.at.error) or len(self.at.warning) or len(self.at.toast))


def _price(df: pd.DataFrame, sku: str) -> float | None:
    rows = df[df["sku"].astype(str) == sku]
    return float(rows["price"].iloc[0]) if len(rows) else None


def main() -> None:
    workspace = Path.cwd()
    entry = sys.argv[1]
    results: list[dict] = []
    try:
        s = Scenario(workspace, entry)
        mode = s.editor().editing_mode
        results.append(
            h.check(
                "table_editor_adds_and_deletes",
                mode == "dynamic",
                f"editor's row mode is {mode!r}; adding and removing rows needs 'dynamic'",
            )
        )

        # A valid price change is written, and shown once saved.
        s = Scenario(workspace, entry)
        sku = str(s.before["sku"].iloc[0])
        s.edit(edited={s.position(sku): {"price": 123.45}})
        saved = _price(s.catalog(), sku)
        results.append(h.check("edit_saved", saved == 123.45, f"price in {CATALOG}: {saved}"))
        s.at.run()
        shown = s.editor().value
        cols = s.columns()
        try:
            shown_price = float(shown.iloc[s.position(sku)][cols["price"]])
        except (KeyError, LookupError, ValueError) as error:
            shown_price = f"{type(error).__name__}: {error}"
        results.append(
            h.check(
                "edit_shown_after_save",
                shown_price == 123.45,
                f"the editor still shows {shown_price} after saving 123.45",
            )
        )

        s = Scenario(workspace, entry)
        s.edit(added=[NEW_ROW])
        after = s.catalog()
        results.append(
            h.check(
                "add_saved",
                NEW_ROW["sku"] in set(after["sku"].astype(str)) and len(after) == len(s.before) + 1,
                f"{len(after)} rows saved, {len(s.before)} before",
            )
        )

        s = Scenario(workspace, entry)
        gone = str(s.before["sku"].iloc[-1])
        s.edit(deleted=[s.position(gone)])
        after = s.catalog()
        results.append(
            h.check(
                "delete_saved",
                gone not in set(after["sku"].astype(str)) and len(after) == len(s.before) - 1,
                f"{len(after)} rows saved, {len(s.before)} before",
            )
        )

        # Invalid changes write nothing and say why.
        s = Scenario(workspace, entry)
        sku = str(s.before["sku"].iloc[1])
        other = str(s.before["sku"].iloc[2])
        s.edit(edited={s.position(sku): {"price": 0.0}, s.position(other): {"name": "Renamed"}})
        unchanged = s.catalog().equals(s.before)
        results.append(
            h.check(
                "nonpositive_price_rejected",
                unchanged and s.warned(),
                f"file unchanged: {unchanged}; error shown: {s.warned()}",
            )
        )

        s = Scenario(workspace, entry)
        s.edit(added=[{**NEW_ROW, "sku": str(s.before["sku"].iloc[3])}])
        unchanged = s.catalog().equals(s.before)
        results.append(
            h.check(
                "duplicate_sku_rejected",
                unchanged and s.warned(),
                f"file unchanged: {unchanged}; error shown: {s.warned()}",
            )
        )
    except Exception as error:  # noqa: BLE001 - every check still gets a result
        results = h.failed(NAMES, error, results)
    finally:
        os.chdir(workspace)
    h.report(results)


if __name__ == "__main__":
    main()
