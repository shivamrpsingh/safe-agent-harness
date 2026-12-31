# Contributing

## Set up

```bash
git clone https://github.com/shivamrpsingh/safe-agent-harness
cd safe-agent-harness
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q                                   # offline, a few seconds
safe-agent-harness selfeval                 # does the live view notice what goes wrong?
(cd examples && python eval_suite.py)       # the example evals; CI runs these and pytest
```

Python 3.10 or newer. No API key is needed: tests and examples use `FakeModel`.

## Where things are

| Path | What |
|---|---|
| `src/safe_agent_harness/core.py` | The loop, tools, budgets, tracing, recovery, corrections |
| `guards.py`, `approvers.py`, `sandbox.py` | Input and output checks, approvals, code execution |
| `evals.py`, `audit.py` | Eval runner, model judge, trace report; the configuration audit |
| `viz.py`, `_live_page.py` | The live view server and its single page |
| `sessions.py`, `checks.py`, `proof.py` | Reads the coding tool's sessions; reads what a shell command checked; decides what that proves |
| `skills/sarathi/` | The skill: `SKILL.md` and `references/` |
| `commands/` | One Markdown file per `/sarathi-*` command |
| `tests/` | One file per release; add yours to the newest |

## Rules for a change

1. A feature maps to a pointer (P1–P10, R1–R7, O1–O5). Update
   `skills/sarathi/references/pointers.md`, and the routing table in `SKILL.md` if it adds a
   switch.
2. A bug fix starts with a test that fails.
3. New options are off by default. An existing `Harness(...)` call must behave as before.
4. Controls fail closed: an approver, verifier, or reviewer that raises means no.
5. The core depends on Pydantic only. Provider SDKs go in optional extras.
6. The live page writes event text with `textContent`, never as HTML, and loads nothing from
   another origin.
7. Add the change to `CHANGELOG.md`.

## Pull requests

Branch from `main`, keep one topic per PR, and say what you tested. CI runs the tests on
Python 3.10 to 3.13.

## Licence

What you contribute is published under the project's [MIT licence](LICENSE), like the rest. Paid products, also
those of the maintainer, may be built on it.

## Security

Report vulnerabilities privately. See [SECURITY.md](SECURITY.md).
