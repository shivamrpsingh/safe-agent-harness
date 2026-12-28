---
description: Show what Sarathi is, its levels, and every command with when to use it and an example.
---
Show this card as it is. Do not change the level or write any file.

# Sarathi

One driver, every rein in hand. Sarathi makes an AI agent safe and reliable by putting the
rules in code, using the `safe_agent_harness` library.

## Levels

| Level | Command | What changes |
|---|---|---|
| advise | `/sarathi advise` | Builds what you asked. Ends with a short list of harness gaps. |
| guard | `/sarathi` | Applies the pointers as it builds, and ends with the exit checklist. Default. |
| strict | `/sarathi strict` | Guard, and nothing is finished without a contract, a verifier, attack evals, and traces. |
| off | `/sarathi off` | Stops applying the skill. "stop sarathi" and "normal mode" also work. |

The level holds for the session. To set a project default, ask for it: the level is written
to the first line of a `.sarathi` file in the repo root. With no file the level is guard.

The live working view has its own switch in that file. `/sarathi live on` shows every run,
its trace, and its checks on a page as the agent works. `/sarathi live off` stops it.
`safe-agent-harness live --detail lite|standard|full` sets how much is watched, traced, and
checked.

## Commands

| Command | Use it when | Example |
|---|---|---|
| `/sarathi-new` | You are starting an agent | `/sarathi-new a support agent that looks up orders and issues refunds` |
| `/sarathi-tool` | An agent needs a new action | `/sarathi-tool send_invoice that emails an invoice through SendGrid` |
| `/sarathi-harden` | An agent works and is about to go live | `/sarathi-harden src/agents/support.py` |
| `/sarathi-audit` | You want a report card and a fix list | `/sarathi-audit src/agents/` |
| `/sarathi-review` | A change to an agent is about to merge | `/sarathi-review` |
| `/sarathi-evals` | You are releasing, or changing the model or prompt | `/sarathi-evals src/agents/support.py` |
| `/sarathi-trace` | A run went wrong and you want to know why | `/sarathi-trace trace.jsonl` |
| `/sarathi-watch` | You want to see or show a run live | `/sarathi-watch` |
| `/sarathi-deploy` | An agent is about to go to staging or production | `/sarathi-deploy agents/support_agent.py production` |
| `/sarathi-optimize` | An agent works but is slow, costly, or often corrected | `/sarathi-optimize runs.jsonl process` |
| `/sarathi-help` | You want this card | `/sarathi-help` |

Not sure which one? Type `/sarathi` and say what you want in plain words, such as
"make the refund tool safe to retry".

## Library switches

Each is off until you set it on the `Harness`.

| Switch | Turns on |
|---|---|
| `checkpoint="run.json"` on `run()` | Saving progress, so `resume()` can continue |
| `stall_after=3` | Stopping a run that repeats itself |
| `verifier=fn`, `verify_retries=1` | Checking the answer, and sending the agent back once |
| `record=TaskRecord("task.json")` | Showing the model what the task has already learned |
| `tracer=Tracer(LiveView())` | The live view |
| `name="billing"` | A label for the agent in traces and the live view |
| `reconcile=fn` on a tool | Checking whether an irreversible action already happened |
| `env="production"` or `AGENT_ENV` | Production rules, and the agent's own audit before the first run |
| `envs=("dev",)` on a tool | Keeping a tool out of every other environment |
| `breaker=CircuitBreaker()` | Skipping a model or tool that keeps failing |
| `approver=view.approver` | Approving irreversible actions on the live page |
| `monitor=fn`, `reviewer=view.reviewer` | Checking each step, and approving corrections on the live page |
| `lessons=Lessons("lessons.jsonl")` | Keeping approved corrections for later runs |
| `LiveView(store="runs.jsonl")` | Keeping every event, so the page survives a restart |

From a terminal: `safe-agent-harness new "name"` writes a starter agent, `safe-agent-harness audit
file.py` checks one (`--env production` checks it as production will), `safe-agent-harness
report runs.jsonl` sums up traced runs, and `safe-agent-harness watch` opens the live view.

Emergency stop for every agent on the machine: set the environment variable
`AGENT_KILL_SWITCH=1`. New runs do not start, and a run already going stops before its next step.
