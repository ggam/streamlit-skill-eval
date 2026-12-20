# Runs

Every run of the evaluation: 108 per model, all passing
`harness/verify_runs.py`.

```
<model>/<variant>/<task>/r<n>/
    session/*.jsonl       the pi session: every request, tool call and result
    workspace/            the files the agent left
    workspace.diff        diff from the task's fixture
    sandbox.log           OpenShell output for each step of the run
    result.json           the model, settings, metrics and every check result
```

To read a session as a web page, export it with pi:

```bash
pi --export runs/<model>/baseline/lost-items/r1/session/*.jsonl /tmp/session.html
```
