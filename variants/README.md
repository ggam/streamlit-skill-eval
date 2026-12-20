# Variants

Each folder is a complete skill that replaces the `developing-with-streamlit`
skill bundled with Streamlit for one run. The agent never sees a variant's
name.

| Variant | What it is | Run on |
|---|---|---|
| [`no-skill`](no-skill/) | No skill at all: the control. | simple tasks |
| [`baseline`](baseline/) | The skill as shipped, unchanged. | simple and complex tasks |
| [`scripts-only`](scripts-only/) | A minimal skill: only a four-step workflow and the two scripts, no guidance text. | simple tasks |
| [`baseline-scripts`](baseline-scripts/) | The shipped skill with the two scripts in place of its verification steps. | complex tasks |

## `no-skill`

pi starts with `--no-skills`, and the bundled skill's path inside the
installed Streamlit package points to an empty folder, so the agent can't
find the skill by looking around either.

## `baseline`

The skill from [streamlit/streamlit#18447](https://github.com/streamlit/streamlit/pull/18447)
(`3eeccd3`), byte for byte: `SKILL.md` (28 KB), 34 references and the
templates. Its workflow verifies changes by starting the app with the agent
API, driving it with `curl`, and stopping it, and runs `ty` as a separate
step.

## `baseline-scripts`

`baseline` with only the verification part of the workflow changed (see
[`baseline-scripts.diff`](baseline-scripts.diff)); the references and templates
are the same files:

- Step 3 no longer runs `ty` on its own, and Step 5 no longer checks for
  running processes.
- Step 4 runs `assets/scripts/check_app.py` once, with steps that exercise
  the change, and then `assets/scripts/lint_app.py`. The agent API is kept for
  what the script can't reach.

## `scripts-only`

[`SKILL.md`](scripts-only/SKILL.md) is 3.9 KB: the shipped skill's
frontmatter (so it loads on the same requests), a four-step workflow (find
the entry point, edit, check and lint with the two scripts, tell the user),
and a shortened version of the shipped skill's stopping points. No best-practices list, routing
table, references or templates. The paragraphs about the two scripts are
word for word the same as in `baseline-scripts`.

## The two scripts

Both variants that ship them have identical copies in
`assets/scripts/`; the sources are in
[`harness/skill_assets/`](../harness/skill_assets/). They are demonstrations,
kept simple on purpose.

- **`check_app.py`**: verification in one call, with no server. It runs `ty`
  on the app's folder, then runs the app with `st.testing.v1.AppTest`: every
  page of a multipage app, then the steps it is given in order (`--query`,
  `--page`, `--set`, `--click`, `--chat`), then every input widget once with
  another value. It prints `OK` or `FAILED` with each problem and the app
  line it came from, and a short summary of what the page shows (widgets,
  metrics, tables, chat messages, Session State, the URL a user would copy).
- **`lint_app.py`**: the skill's best practices as a static lint. It reads
  the source with Python's `ast`, reports only on the lines the agent changed
  (`git diff`, plus untracked files), and points each finding to the
  reference that explains it. 56 rules: 38 with no or low risk of flagging
  correct code (errors for deprecated or removed APIs and other rules,
  warnings for preferences), and 18 medium-risk ones, always warnings. Every
  recommendation the skill makes, whether it was codified and why not, is in
  [`lint-inventory.md`](lint-inventory.md).

For the lint to tell the agent's changes apart, the harness commits the
task's fixture to git before every run, for every variant.

## License

`baseline`, `baseline-scripts` and the frontmatter and stopping points of
`scripts-only` come from Streamlit's skill (Copyright (c) Streamlit Inc.
(2018-2022) Snowflake Inc. (2022-2026), Apache-2.0). `baseline` is
unchanged; `baseline-scripts` changes `SKILL.md` (see
[`baseline-scripts.diff`](baseline-scripts.diff)) and adds
`assets/scripts/`; `scripts-only`'s `SKILL.md` is otherwise new. The changed
files carry no notice inside them, because the runs record exactly what the
agent read. See [`NOTICE`](../NOTICE).
