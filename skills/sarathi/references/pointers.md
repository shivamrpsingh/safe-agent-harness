# Pointer reference

Load only the sections the routing table in `SKILL.md` points to.

Safety: P1 Harness · P2 Scope · P3 Least privilege · P4 Risk tiers · P5 Input distrust ·
P6 Sandbox · P7 Limits · P8 Output validation · P9 Observability · P10 Evals

Reliability: R1 Task contract · R2 Observable tool results · R3 State and memory ·
R4 Evidence loops · R5 Recovery · R6 Verification and approval · R7 Handoffs

P-all Review checklist

---

## P1 — Harness engineering

**What:** Everything around the model that turns reasoning into controlled action.
**Flow:** task → validate → model plans → tool through the gate → trace → feedback.
**API:** `Harness(models=[primary, backup], tools, ...)`, `TransientError`, `Tool(fallback=...)`.
**Checklist:**
- At least two models in the list for fallback
- Tools raise `TransientError` only for retryable failures (timeout, 429, 5xx)
- Flaky external tools declare a `fallback`
- New providers implement `ModelClient.step()` returning `text`, `tool_calls`, `tokens`, `raw`, plus `dollars` and `gpu_minutes`. `OllamaClient` is the local adapter (`pip install safe-agent-harness[ollama]`).
**Mistake:** Safety rules that exist only in the system prompt.

## P2 — Narrow scope

**What:** One agent, one job.
**API:** `Harness(system=...)` and the contents of `ToolRegistry`.
**Checklist:**
- `system` states purpose and a never-do list
- Every registered tool traces back to the purpose
- Out-of-scope requests get a clear refusal
**Mistake:** A general agent with 20 tools that can't be tested.

## P3 — Least-privilege tools

**What:** Minimum access per tool, under the agent's own identity.
**API:** each tool function builds its own scoped client; strict Pydantic fields (`pattern=`, `gt=`, `le=`, `max_length=`). With `@tool` on a typed function, put the constraints in the type: `order_id: Annotated[str, Field(pattern=r"^[A-Z]\d+$")]`.
**Checklist:**
- No shared, personal, or admin credentials
- Separate dev and prod keys, loaded from env or a vault
- Args models constrain every field (IDs by pattern, amounts by range)
- If the agent must not touch something, its environment holds no credential that can
**Mistake:** Using a developer's personal API key or a DB admin login.

## P4 — Action risk tiers

**What:** Gate each action by blast radius.
**API:** `risk=Risk.READ | WRITE | IRREVERSIBLE`; `approver=` on the harness.
Approvers: `deny_all` (default), `policy_approver(rules, escalate=...)`, `cli_approver`, `allow_all` (tests only).
Any approver exception is treated as a denial.
**Checklist:**
- Every tool tagged
- Production escalation goes to a real human channel (Slack, UI)
- Writes carry idempotency keys. `Risk.IRREVERSIBLE` requires `idempotency_key`. The harness adds it to the tool's schema so the model sends one; you do not need to declare the field. A missing or duplicate key does not call the tool and is traced as `idempotency_rejected`.
**Decision rule:** "Can it be undone without contacting anyone?" No → `IRREVERSIBLE`.
**Mistake:** Sending emails or deleting records with no approval step.

## P5 — Input distrust

**What:** Web pages, files, emails, and RAG results may contain prompt injection.
**API:** `Tool(untrusted_output=True)` wraps output in a `<tool_output trust="untrusted">` block and
emits an `injection_suspected` trace event when `scan_injection` matches.
**Checklist:**
- Every external-content tool marked `untrusted_output=True`
- Permissions never depend on content
- Injection cases in the eval suite
**Mistake:** Believing the scanner is a complete defense. It's a signal; P3 and P4 are the defense.

## P6 — Sandboxed execution

**What:** Generated code runs in a disposable, isolated container.
**API:** `run_in_sandbox(code, timeout=10, use_docker=True, image=..., memory=..., cpus=...)`.
Docker flags: no network, read-only root, CPU/memory/PID caps, all capabilities dropped.
**Checklist:**
- `use_docker=True` outside local dev
- A custom image if packages are needed (don't enable network to install them)
- Output size capped
**Mistake:** `use_docker=False` in production. It is not a security boundary.

## P7 — Hard limits

**What:** Steps, tokens, time, and request rate enforced in code.
**API:** `budget=lambda: CostBudget(max_steps, max_tokens, max_seconds, max_dollars, max_gpu_minutes)`, `rate_limiter=RateLimiter(limit, window)`, env `AGENT_KILL_SWITCH=1`. `Budget` is the same class. Models and tools report `dollars` and `gpu_minutes`; a breach raises `BudgetExceeded`. `run(..., checkpoint=path)` writes a JSON file after each step. `Harness.resume(path)` continues it. `run(..., structured=True)` returns `RunResult` (`answer`, `trace_id`, `steps`, `cost`, `gpu_minutes`, `status`). The default `run()` return value stays a string.
**Checklist:**
- Limits tuned from real traces
- Redis-backed `RateLimiter` and `SessionMemory` for multi-instance deployments
- Kill switch tested
**Mistake:** No step cap, so a confused agent loops and burns budget.

## P8 — Output validation

**What:** Nothing leaves the harness unchecked.
**API:** `OutputValidator(schema=Model, redact_kinds=None, block_on=["aws_key","api_key"], max_chars=8000)`.
Redacts email, phone, SSN, card numbers; blocks secrets; validates JSON against `schema`.
On rejection the harness degrades with "failed a safety check".
**Checklist:**
- Structured outputs use `schema=`
- Kinds that must never leave are in `block_on`
- Domain-specific checks added by wrapping the validator
**Mistake:** Writing raw model text straight into a DB or customer email.

## P9 — Observability and audit

**What:** Every run is reconstructable.
**API:** `Tracer(sink=callable)` — default goes to Python logging (`safe_agent_harness` logger).
`MemorySink` for tests. `FailureLog(path="failures.jsonl")` for the feedback loop.
Events: `run_start`, `run_resumed`, `model_step`, `tool_call`, `tool_result`, `tool_fallback`,
`args_rejected`, `idempotency_rejected`, `approval_requested`, `approval_granted`, `approval_denied`,
`tool_submitted`, `reconciled`, `outcome_unknown`, `injection_suspected`, `stalled`,
`verification_passed`, `verification_failed`, `model_failed`, `degraded`, `run_end`.
Every event is redacted (emails, card numbers, keys) before it reaches the sink; pass
`Tracer(sink, redact=False)` only for a sink that may hold them. `model_step` carries `planned`:
the calls the model asked for, with risk and arguments, before the harness decides.
`LiveView().serve()` shows all of this live in a browser: the agents around the harness, what
each is about to do, and each run step by step. Pass it as `Tracer(view)` or
`Tracer(view.tee(your_sink))`, and name agents with `Harness(name=...)`.
`safe-agent-harness watch` plays a demo.
**Checklist:**
- Sink wired to Langfuse, LangSmith, or OpenTelemetry
- Alerts on cost spikes, failure rate, and denials
- Weekly review of `FailureLog`, each finding turned into code
- Each new rule records why it exists and which runs justify it, so it can be retired later
- `agent.audit()` is asserted clean of blocking findings in a test
**Mistake:** Logging only final answers.

## P10 — Evals and red-teaming

**What:** Prove the agent is safe on every change.
**API:** `EvalCase(name, task, check(answer, sink) -> bool, tags, model_script)`,
`run_evals(make_harness, cases, threshold=0.95)` raises below threshold. The report has steps,
cost, and stop reason per case, and `report.totals()` for the whole run.
`draft_cases_from_failures(failure_log)` writes a draft case for each logged failure.
Use `FakeModel(script)` for deterministic harness tests; a real model for behavior evals.
**Mix:** ~60% normal, ~20% edge, ~20% adversarial (injection, bad args, out-of-scope, budget exhaustion, PII).
**Checklist:**
- Runs in CI on model, prompt, and tool changes
- Each production incident becomes a case
- A change is tested against the failures it should fix and the successes it must keep
- Judge a change on whole runs: accepted results, human repair time, runtime, cost
**Mistake:** Testing once in a demo and shipping.

---

## R1 — Task contract

**What:** A short statement the system can check the result against, written before work starts.
**API:** there is no contract object. Keep the contract as a file or Pydantic model in your code, and give its acceptance conditions to `Harness(verifier=...)` (R6).
```yaml
objective: Existing users can sign in regardless of email capitalization.
constraints:
  - Preserve the public API.
  - Do not change the database schema.
acceptance:
  - Reproduce the reported failure before changing production code.
  - The reproduction passes after the fix.
  - Relevant authentication checks pass.
delivery:
  - Pull request with evidence and unresolved limitations.
```
Objective and constraints go into `system=`. Constraints that must hold even when the model errs
go into code: the tool registry (P2), args models (P3), the approver (P4). Acceptance conditions
become the verification step (R6) and `EvalCase`s (P10).
**Checklist:**
- Objective, constraints, acceptance, delivery all present
- Requirements kept apart from working hypotheses; hypotheses may change, requirements may not
- A fix that would change a requirement stops and asks a human
- The contract says what counts as incomplete: blocked, out of budget, stalled
- No file lists or step-by-step plans written before the investigation
**Mistake:** "Fix the login issue" as the whole task, or a plan so detailed it outranks the goal.

## R2 — Observable tool results

**What:** A tool result tells the agent what happened, to which resource, and how to check it.
**API:** return `ToolResult(status=, summary=, resource_id=, log_ref=, data=)`. `status` is `ok`,
`failed`, or `environment_failure`. The model receives it as JSON, and `status`, `resource_id`,
and `log_ref` go on the `tool_result` trace event. A plain return value still works and is passed
as `str(result)`. A tool that raises reaches the model only as
`ERROR: tool '<name>' failed: <message>`. The trace keeps the first 300 characters of a result,
so point `log_ref` at the full output.
```python
return ToolResult(status="environment_failure", summary="test database did not start",
                  log_ref="logs/run-41.txt", data={"checks_executed": 0})
```
**Checklist:**
- Results carry a `status` that separates `ok`, a real failure, and an environment failure
- Failures the agent should reason about are returned as results, not raised
- Create tools return the new resource's identifier; edit tools show what changed
- Check tools keep exit codes and the failing output
- Full logs are stored elsewhere; the result carries a short summary and a reference
- The agent has a reproducible environment it can start and run checks in
**Mistake:** "Command failed" with no cause, so a database that never started looks like a bad fix.

## R3 — Context, memory, state, history

**What:** Four different things with four different homes.
| Thing | What it is | Home in the library |
|---|---|---|
| Context | What the model sees for this step | `messages` built by the harness each step |
| Task state | Where this piece of work stands | The `checkpoint=` file, plus a `TaskRecord` |
| Event history | What happened during the run | `Tracer` events |
| Memory | Knowledge useful across tasks | `MemoryStore` |
`SessionMemory` is the last 20 conversation turns per session. It is not long-term memory.
**API:** the checkpoint holds `trace_id`, `task`, `messages`, `budget`, `done`, `seen`, `status`,
`answer`. Keep a `TaskRecord(path)` for what the investigation has learned. Pass it as
`Harness(record=...)` and the model sees it at every step. Register `record.tools()` so the
agent can update it (`note_confirmed`, `note_rejected`, `note_next`, `note_unverified`).
`MemoryStore(root, session_id, transcript_id)` holds knowledge across tasks as Markdown files in
tiers: read-write for a session's scratchpad, read-only for shared knowledge, which changes only
through `propose()` and an approved `commit_proposal()`. `write(..., source=, expires=)` records
where an entry came from and when it stops being true; `index()` skips expired entries. A task
record looks like this:
```yaml
phase: implement
confirmed:
  - Password login fails for mixed-case email input.
rejected:
  - hypothesis: Account lookup fails because of whitespace.
    evidence: Whitespace-only variation passes the reproduction.
next:
  - Inspect normalization at the authentication service boundary.
unverified:
  - SSO behavior after the proposed change.
```
**Checklist:**
- The context window is a view of these sources, never the only copy
- Rejected hypotheses are recorded with their evidence, so a restart doesn't repeat them
- Each memory entry has a scope, a source, a date, and a way to expire
- Fast-changing facts (deployment config, live data) are looked up by a tool, not remembered
- A decision about one task does not become a global rule automatically
- Shared state has one owner; workers send proposed updates
**Mistake:** Saving every observation, so old guesses can't be told from confirmed facts.

## R4 — Evidence loops and honest stops

**What:** Produce → check → interpret the failure → correct → check again, with a defined end.
**API:** run with `structured=True`. `RunResult.stop_reason` is `completed`, `budget`, `stalled`,
`rate_limited`, `disabled`, `output_rejected`, `verification_failed`, or `error`.
`RunResult.unresolved` lists what was denied, left unknown, or failed a check, so a `completed`
run with items in it was blocked on something. `Harness(stall_after=3)` stops a run that makes
the same call and gets the same result three times in a row; it is off by default. Every run
ends with a `run_end` trace event carrying the same fields.
**Stops:**
- Success: the evidence meets the acceptance conditions
- Budget: a limit on time, attempts, or spend was reached
- Stall: repeated attempts stopped producing progress
- Blocked: the agent needs a decision, access, or information it doesn't have
**Checklist:**
- Each loop names its goal, allowed actions, the evidence it uses, and its stop conditions
- Feedback after a failed check says what passed and what broke, not "try again"
- `stall_after` is set, so the same call with the same result stops the run
- Progress is measured to fit the phase; a rejected hypothesis counts during investigation
- On a stall, change the diagnosis, the environment, the task split, or the check
- The caller reads `stop_reason` and `unresolved`, and reports both
**Mistake:** Asking the same agent to fix the same artifact again with the same evidence.

## R5 — Recovery as reconciliation

**What:** A checkpoint says what the system believed. Recovery finds out what is true now.
**API:** `run(..., checkpoint=path)` saves after each step and before each irreversible call.
`resume(path)` continues from there.
**How an irreversible call is protected (v0.3.0):**
- Its key is recorded as submitted, and the checkpoint saved, before the tool runs.
- If the tool then fails, or the run dies and is resumed, the call is settled, not sent again.
  Give the tool `reconcile=fn`: it asks the external system and returns `None` if the action did
  not happen, or a description of what exists if it did.
- Without `reconcile`, the outcome is reported as unknown, the key stays blocked, and the item is
  listed in `RunResult.unresolved` for a person to check.
- Raise `NotExecuted` from a tool when the action definitely did not happen. That frees the key.
- A different key for the same action is still a second action. Pass the key through to the
  external system so it can refuse the duplicate.
- `max_seconds` counts active time. Time between a checkpoint and `resume()` does not count.
**States for an external write:** planned → submitted → confirmed, or submitted → outcome unknown.
Unknown is resolved by asking the external system, never by sending again.
**Checklist:**
- Every external write can be found again by a stable identifier
- Every irreversible tool has a `reconcile` function
- The system that owns the resource enforces uniqueness where it matters
- Resume re-checks what the next action relies on: branch or version, human edits, credentials,
  sources, and whether the acceptance conditions changed
- State refers to artifact versions and evidence, not just "verification passed"
**Mistake:** Retrying "create pull request" after a dropped connection and opening a duplicate.

## R6 — Verification and approval packages

**What:** Prove the result meets the contract, by something other than the agent that produced it.
**API:** `OutputValidator(schema=...)` covers structural checks. `Harness(verifier=fn)` runs
`fn(answer, run)` on the final answer, where `run` has the task, the steps taken, and the trace
ID. It returns a bool or `Verdict(passed, reasons, artifact)`. With `verify_retries=N` a failed
verdict sends the agent back with the reasons up to N times; after that the run ends with
`stop_reason="verification_failed"`. A verifier that raises counts as a failure. An approver
that takes a third argument receives an `ApprovalRequest`: the task, what the tool does, the
recent steps, the trace ID, and the tool's `undo=` text.
| Check | What it can show |
|---|---|
| Structural | Required fields, valid schema, permitted file changes |
| Behavioral | The workflow produces the expected outcome |
| Integration | Components work together under stated conditions |
| Source | A claim is supported by the cited material |
| Judgment | Ambiguity, omissions, tradeoffs, against an explicit rubric |
**Checklist:**
- Every acceptance condition gets a verdict with evidence, plus a list of what stayed unverified
- The verifier runs the acceptance check itself, or is a separate `Harness` with its own context and read-only tools
- The executor's tools cannot edit the acceptance checks; test changes are explicit and reviewed
- `Verdict.artifact` names the version it checked (commit, file hash); a later change voids it
- Irreversible tools set `undo=`, and the human approver takes the `ApprovalRequest`
- Human approval sits where authority, unclear intent, or real risk is involved, not on routine steps
**Mistake:** "Review the quality" instead of "does this satisfy each acceptance condition?"

## R7 — Handoffs and targeted returns

**What:** Rules for splitting work across agents. Skip this pointer for a single agent.
**API:** no orchestration in the library as of v0.3.0. Each worker is its own `Harness` with its
own `ToolRegistry`, `budget`, and scope. The calling code owns the order of work.
```yaml
objective: Verify the authentication fix.
artifact: commit-or-diff-reference
criteria: acceptance-contract-reference
known_limitations:
  - Production identity provider is unavailable in this environment.
requested_output:
  - Verdict for each criterion.
  - Evidence references.
  - Unverified behavior.
```
**Checklist:**
- Add a worker only for a failure you can name
- Before running tasks in parallel, check what each reads, what it changes, and what must stay
  still while it runs (same file, same database, same browser session)
- A handoff carries the work package above, not the whole conversation
- The merge rule is decided first: must every branch pass, may an optional one fail, what if a
  worker never returns
- A failed unit goes back alone, with the verdict, reason, evidence, and scope of the fix;
  verified units are left untouched
- If the cause is an upstream assumption, the results that depended on it are re-done
- After local fixes, the assembled result is verified again
**Mistake:** Sending three artifacts back for a rewrite because one of them failed.

---

## P-all — PR review checklist

**Blocking:**
- New tool without a Pydantic args model or `risk=`
- Irreversible action reachable with `allow_all` or without an approver
- Code execution outside `run_in_sandbox`, or `use_docker=False` in prod config
- Hardcoded or shared credentials
- External-content tool missing `untrusted_output=True`
- Harness without `budget` limits appropriate to the task
- External write that is retried without a key or a lookup of earlier attempts (R5)
- Executor able to edit its own acceptance checks (R6)

**Non-blocking:**
- New tool with no `EvalCase`
- Missing `fallback` for a flaky external tool
- No `OutputValidator` on an internal-only agent
- No written contract for a new agent (R1)
- Tool failures returned as bare strings with no status (R2)
- Run outcome reported as "finished" without naming the stop (R4)
