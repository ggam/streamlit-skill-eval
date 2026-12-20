# streamlit-skill-eval

A small, non-scientific evaluation of Streamlit's bundled
`developing-with-streamlit` agent skill, as shipped in
[streamlit/streamlit#18447](https://github.com/streamlit/streamlit/pull/18447),
against two scripts that codify the parts of it that proved valuable:

- [`check_app.py`](harness/skill_assets/check_app.py) verifies an app in one
  call: a type check, then the app run headless with `AppTest`, every page
  and widget.
- [`lint_app.py`](harness/skill_assets/lint_app.py) turns the skill's best
  practices into a static lint, scoped to the lines the agent changed.

## Why

With a small model (Qwen 4 35B), the skill added a lot of overhead on simple
tasks: [streamlit/streamlit#18432](https://github.com/streamlit/streamlit/issues/18432).
A first PR fixed part of it, and a second one, #18447 (still open), finishes
it up. That second PR is the base of this experiment.

The first hypothesis was that too much wording confused the model. But
experiments with shorter wording showed the opposite: the model followed the
instructions better and opened more of the files the skill pointed to, and
ended up using even more tokens.

After a lot of trial and error, the hypothesis changed. Even a small model
knows how to write a working Streamlit app, for most complex tasks too. The
skill adds two things:

- **Current best practices.** Without the skill, the code works but doesn't
  follow current Streamlit practice.
- **A validation workflow.** The skill enforces a specific loop that results
  in better code and fewer bugs.

So the skill adds some value even on the simplest tasks, but its cost only
pays off on complex ones. And most of the extra tokens didn't come from the
skill's prose: they came from the validation loop, the part that proved
useful. The agent wrote a lot of code and spent many turns fixing simple
errors to verify its changes.

Hence the two scripts. `check_app.py` gives the agent a simple way to
validate the app without writing that code. On simple tasks it gave the whole
benefit of the validation loop without the skill's cost, but the code was
still outdated. So the next step was to codify the best practices the skill
states in prose: first an inventory of every recommendation, in
[`variants/lint-inventory.md`](variants/lint-inventory.md), then the rules
that can be checked statically, in `lint_app.py`.

With the two scripts alone, on simple tasks, the agent verified its app about
as often as with the skill, at a fraction of its tokens: its apps
didn't crash, passed `ty`, and followed the practices the lint codifies.
What the scripts don't carry is the rest of the skill's knowledge: the
recommendations the lint doesn't cover, and a performance fix the skill
knew and the scripts don't. On complex tasks, where the skill is still
needed, adding the scripts to it cut the tokens on every task with no
measurable loss on the functional checks. What "the checks" mean here, and what they
don't, is below.

## What is compared

Four variants of the skill ([details](variants/README.md)):

| Variant | What it is |
|---|---|
| `no-skill` | No skill: the control. |
| `baseline` | The skill as shipped. |
| `scripts-only` | Only a short workflow and the two scripts; no guidance text. |
| `baseline-scripts` | The shipped skill, with the two scripts in place of its verification steps. |

They run on 14 tasks, in two groups. What each task evaluates, its exact
prompt and its checks: [`tasks/README.md`](tasks/README.md).

- **Simple tasks** (8), where the skill costs more than it adds: `no-skill`,
  `baseline` and `scripts-only`. Do the scripts alone pass the skill's
  checks without its cost?
- **Complex tasks** (6), where the skill is needed: `baseline` and
  `baseline-scripts`. How much of the skill's cost do the scripts remove
  while passing the same checks?

## How "quality kept" is decided

This evaluation doesn't verify code quality in general. It decides that a
variant kept the skill's quality when it passes the same fixed checks, which
were written for this experiment:

- **Functional checks**: did the user get what they asked for, and does it
  work? The app must run without an exception, and each task's `check.py`
  drives it the way a user would (with AppTest, or in Chromium for the
  restyle task) and tests what the prompt asks for: a deleted report is gone,
  a shared link reopens the same view, a slow report answers within a time
  limit. These checks don't care how the agent built it.
- **Guidance checks**: does the code follow specific recommendations from
  the skill? Each one is a regex or a call check over the final code, such as
  "uses `st.echarts_chart`", "every chart has `alt=`", "no `<style>`", "the
  theme is in `.streamlit/config.toml`", plus `ty` passing. They detect
  whether a pattern is present, not whether it was the right choice or used
  well.

Some guidance checks test exactly what a `lint_app.py` rule enforces
(**codified**), so a variant with the lint is expected to pass them. The
rest (**held out**) test recommendations the lint doesn't cover, and show
whether following the skill goes beyond what the scripts encode.

So "the scripts keep the skill's quality" means: on these tasks, they pass
about as many of these functional and guidance checks as the skill does. It
doesn't mean the code was reviewed and found as good or better. No person or
independent model reviewed the results, and the checks were written by the
same author as the scripts. Every check, task by task, is listed in
[`tasks/README.md`](tasks/README.md).

Cost is measured in **tokens**: pi's `totalTokens` per request, summed over
the session (input, cached or not, and output).

Each task runs three times per variant on two models through OpenRouter,
`qwen/qwen4-35b-a3b` and `deepseek/deepseek-v4.1-flash-1214`, in a fresh
sandbox: 216 runs. The checks run outside the sandbox, so the agent never
sees them. How runs are made and verified, and how to reproduce them:
[`harness/README.md`](harness/README.md).

## Results

The goal was to cut the skill's cost while keeping its quality, so quality
comes first: cost only counts on the tasks where quality held. Both models
showed the same pattern.

**Complex tasks: quality held, and cost went down on every task.**
`baseline-scripts` passed every functional check in every run, as
`baseline` did on all but two runs. Guidance checks stayed within one or
two of `baseline`'s, with one exception worth naming: with Qwen, it left
custom CSS in `legacy-multipage` in 3 of 3 runs, against 1 of 3 for
`baseline`. It used fewer tokens on all 6 tasks with both models: from
0.18× to 0.88× of `baseline`'s median, depending on the task.

**Simple tasks: quality held on most tasks, not all.** `scripts-only`
matched `baseline` except on two tasks, where it lost something the
skill's text provides:

- `many-customers`, a selectbox with 37,729 options: the page stayed
  slow in 2 of 3 runs (DeepSeek) and 3 of 3 (Qwen), as with `no-skill`.
  `baseline` fixed it every time. This one is functional: the user didn't
  get what they asked for.
- `add-feature-legacy`: it used a multiselect where the skill recommends
  `st.pills` in 2 of 3 and 3 of 3 runs, as `no-skill` did. `baseline`
  never did. This is a held-out guidance check.

Elsewhere the scripts gave what they were built for. `no-skill`'s app
crashed in `lost-items` (5 of 6 runs over both models), and `scripts-only`'s
never did. `ty` passed in every run, and the codified practices were
followed about as often as with `baseline`. On the other six tasks,
`scripts-only` used 0.13× to 0.92× of `baseline`'s median tokens with
DeepSeek, and 0.06× to 0.40× with Qwen.

Each cell is 3 runs, so a difference of one run is noise; the differences
named above repeat across runs and models.

Tables per task group and model, including where each difference comes
from: [`report/results.md`](report/results.md). Every run, task by task:
[`report/runs.md`](report/runs.md), also as CSV in
[`report/runs.csv`](report/runs.csv). Every run, with its session,
workspace and checks: [`runs/`](runs/README.md).

## License

Apache-2.0 ([`LICENSE`](LICENSE)). The skill variants include Streamlit's
`developing-with-streamlit` skill, also Apache-2.0; attribution and what was
changed are in [`NOTICE`](NOTICE).
