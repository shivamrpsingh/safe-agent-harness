---
description: Show the Sarathi levels, commands, and switches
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
to a `.sarathi` file in the repo root. With no file the level is guard.

## Commands

| Command | Does |
|---|---|
| `/sarathi-new <description>` | Scaffolds a complete agent plus offline tests |
| `/sarathi-tool <description>` | Adds a validated, risk-tiered tool plus eval cases |
| `/sarathi-harden <path>` | Adds injection handling, sandbox, limits, output validation |
| `/sarathi-audit <path>` | Scores code against all 17 pointers with evidence |
| `/sarathi-review [diff]` | Blocking and non-blocking findings on a change |
| `/sarathi-evals <agent>` | Generates eval cases, including attacks, and a CI gate |
| `/sarathi-trace <trace>` | Explains a run and proposes a code-level fix |
| `/sarathi-watch [agent]` | Opens the live view of a run |
| `/sarathi-help` | This card |

## Library switches

Each is off until you set it on the `Harness`.

| Switch | Turns on |
|---|---|
| `checkpoint="run.json"` on `run()` | Saving progress, so `resume()` can continue |
| `stall_after=3` | Stopping a run that repeats itself |
| `verifier=fn`, `verify_retries=1` | Checking the answer, and sending the agent back once |
| `record=TaskRecord("task.json")` | Showing the model what the task has already learned |
| `tracer=Tracer(LiveView())` | The live view |
| `reconcile=fn` on a tool | Checking whether an irreversible action already happened |

Emergency stop for every agent on the machine: set the environment variable
`AGENT_KILL_SWITCH=1`.
