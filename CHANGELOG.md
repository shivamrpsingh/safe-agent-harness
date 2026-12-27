# Changelog

## Unreleased

- `audit()` no longer flags a tool as reading outside content because a longer word contains a trigger word. `get_brand_profile` was flagged because 'profile' contains 'file'. Found by auditing a real agent service.

## 0.4.0

Found by auditing the library and its example agent with Sarathi:

- **Traces could hold PII.** Trace events carried raw tool arguments and results, against the rule that no PII or secrets go into traces. `Tracer` now redacts every event. Pass `Tracer(sink, redact=False)` only for a sink that may hold them. Tools still receive the real values.
- **The model was never told to send an idempotency key.** An irreversible tool requires one, but it was not in the tool's schema unless the developer added the field, so a real model's first call was rejected. The harness now adds `idempotency_key` to the schema of every irreversible tool that does not declare it.
- **The example agent used none of the 0.3.0 reliability features.** It now has a `reconcile`, an `undo` note, a stall stop, a spending cap, and a verifier.

For developers:

- `agent.audit()` returns an `AuditReport`: what is unsafe (`blocking`) or unfinished (`advice`), each with a fix and a stable id that `ignore=[...]` accepts. `safe-agent-harness audit file.py[:name]` prints it and exits 1 on a blocking finding.
- `safe-agent-harness new "name"` writes a working agent and offline tests that pass their own audit.
- `@tool` and `@tool(risk=...)` build a tool from a typed function with a docstring. The name, description, and argument schema come from the function, and it is called with keyword arguments. The explicit form, `@tool(name, description, ArgsModel)`, is unchanged.
- `Harness(name=...)` labels an agent in traces and the live view.
- The package ships `py.typed`.

Live view:

- **A scene of the agents.** Each agent spins up out of the harness and takes a place around it with its tools. A tool's shape is its risk. Calls travel along the link to their tool and stop at a closed gate while waiting for approval. Drag to turn it; click an agent to open it. It is drawn on a canvas with no library, and holds still for people who ask for reduced motion.
- **What an agent is about to do.** The `model_step` event now carries `planned`: each call the model asked for, with its risk and arguments, before the harness decides. The page lists them with their state: waiting its turn, waiting for approval, running, done, or blocked.
- `safe-agent-harness watch` runs the six demo agents side by side.
- The demo video and screenshot are rebuilt from the new page.

## 0.3.0

Two bugs fixed, each reproduced by a failing test first:

- **An irreversible action could run twice.** If the external system acted but the reply was lost, or the process died before the step was saved, nothing recorded the action, so a resume or a same-key retry ran it again. The key is now recorded as submitted, and the checkpoint saved, before the tool runs. Afterwards the call is reconciled, not resent.
  - `Tool(reconcile=fn)` asks the external system. Return `None` if the action did not happen, or a description if it did.
  - Without `reconcile`, the outcome is reported as unknown, the key stays blocked, and the item is listed in `RunResult.unresolved`.
  - A tool can raise `NotExecuted` when the action definitely did not happen. That frees the key.
- **A resumed run could fail at once on the time limit.** `max_seconds` counted from the original start, including time spent paused. It now counts active time only.

Added:

- `RunResult.stop_reason`: `completed`, `budget`, `stalled`, `rate_limited`, `disabled`, `output_rejected`, `verification_failed`, or `error`. `RunResult.unresolved` lists what was denied, unknown, or failed a check. Every run ends with a `run_end` trace event.
- `Harness(stall_after=N)` stops a run that makes the same call and gets the same result N times in a row. Off by default.
- `ToolResult(status, summary, resource_id, log_ref, data)`: a structured tool result that separates a real failure from an environment failure.
- `Harness(verifier=fn, verify_retries=N)`: `fn(answer, run)` returns a bool or a `Verdict`. A failed verdict sends the agent back with the reasons, then ends the run as `verification_failed`.
- An approver that takes a third argument receives an `ApprovalRequest`: the task, what the tool does, recent steps, and `Tool(undo=...)`.
- `MemoryStore`: tiered, hash-verified Markdown memory with proposals, history, rollback, and an audit log. Entries can carry a `source` and an `expires` date. Works on Windows.
- `TaskRecord`: confirmed facts, rejected hypotheses, next steps, and unverified items for one task. `Harness(record=...)` shows it to the model at every step.
- `run_evals` reports steps, cost, time, and stop reason per case, and `EvalReport.totals()` sums them.
- `draft_cases_from_failures()` and `safe-agent-harness evals-from-failures` turn a `FailureLog` into draft eval cases.
- `LiveView`: a local page that shows a run as it happens. `safe-agent-harness watch` plays a demo or follows a JSONL trace file written with `FileSink`.
- New trace events: `model_step`, `run_resumed`, `approval_requested`, `tool_submitted`, `reconciled`, `outcome_unknown`, `stalled`, `verification_passed`, `verification_failed`. `run_start` now lists the tools and the limits.

Changed:

- **The skill is now called Sarathi and works as a mode.** `/sarathi advise`, `/sarathi guard` (the default), `/sarathi strict`, and `/sarathi off` set the level for the session. A `.sarathi` file in the repo root holds a project default. The library, the package, and the `safe-agent-harness` command keep their names.
  - The slash commands are renamed: `/new-agent` is `/sarathi-new`, `/add-tool` is `/sarathi-tool`, `/harden` is `/sarathi-harden`, `/audit` is `/sarathi-audit`, `/review-pr` is `/sarathi-review`, `/evals` is `/sarathi-evals`, `/debug-trace` is `/sarathi-trace`. New: `/sarathi-watch` and `/sarathi-help`.
  - `init` now writes `skills/sarathi/`, `.claude/skills/sarathi/`, and `.cursor/rules/sarathi.mdc`, and marks its block in `CLAUDE.md` and `AGENTS.md` with `<!-- sarathi -->`.
  - Upgrading an installed repo: run `init` again, then delete the old `safe-agent-harness` skill folder and rule file, the old slash command files, and the old `<!-- safe-agent-harness -->` block.
- Every `/sarathi` command now has a short description and an argument hint for the slash menu, and shows how and when to use it if called with nothing after it. The trigger words that tell an assistant when to load the skill moved to `when_to_use`.
- The README opens with a 55-second demo (`docs/demo.gif`, `docs/demo.mp4`), built by `docs/make_demo.py`.
- `FailureLog` items include the task.
- `EvalReport.summary()` adds the per-case numbers and a totals line.

Also in this release:


- The skill gains seven reliability pointers, R1–R7: task contract, observable tool results, state and memory, evidence loops, recovery, verification, and handoffs. They sit beside the ten safety pointers. No library code changed; each pointer says where v0.2.0 has no API and the practice lives in your code.
  - `prompts.md` adds prompts 13–19, one per reliability task.
  - `/audit` scores R1–R7 as well as P1–P10.
  - The README documents `checkpoint=`, `resume()`, `RunResult`, `CostBudget`, and `OllamaClient`, and its quick start passes an `idempotency_key`.
- `AnthropicClient` prices every current Claude model: Fable 5.1/5, Opus 5.5/5/4.8/4.7/4.6, Sonnet 5.5/5/4.6/4.5, and Haiku 4.5.
  - Sonnet 5 was listed at $3/$15; it is $2/$10.
  - Cache reads and writes are billed. Writes cost 1.25x input.
  - The served model sets the price, so a fallback model bills at its own rate.
  - An unknown model is priced at the most expensive known rate, so budgets err on the safe side.
- `AnthropicClient(effort=..., cache_system=True, fallbacks="default")`:
  - `effort` is sent as `output_config.effort`.
  - `cache_system` adds a cache breakpoint on the system prompt.
  - `fallbacks="default"` turns on the server-side refusal fallback (beta endpoint).

  All three are off by default.
- A refusal raises `ModelRefused`, so the harness falls back to its next model instead of returning empty text.

## 0.2.0

- `CostBudget` tracks dollars and GPU-minutes beside steps, tokens, and seconds. Models and tools report a cost per call. A breach raises `BudgetExceeded`. Caps default to unlimited, so existing `Budget(max_steps=...)` calls behave as before.
- Irreversible tools require `idempotency_key`. A missing or duplicate key is not executed and is traced as `idempotency_rejected`.
- `run(..., checkpoint=path)` writes the in-flight step to JSON. `Harness.resume(path)` continues that file, including seen idempotency keys.
- `OllamaClient` implements `ModelClient.step()`. Install it with `safe-agent-harness[ollama]`.
- `run(..., structured=True)` returns `RunResult` (answer, trace id, steps, cost, gpu minutes, status). `run()` without that flag still returns a string.

## 0.1.0

- First release: harness, risk tiers, approvals, sandbox, limits, output checks, tracing, and evals.
