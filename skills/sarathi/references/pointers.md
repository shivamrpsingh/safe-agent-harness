# Pointer reference

Load only the sections the routing table in `SKILL.md` points to.

Safety: P1 Harness · P2 Scope · P3 Least privilege · P4 Risk tiers · P5 Input distrust ·
P6 Sandbox · P7 Limits · P8 Output validation · P9 Observability · P10 Evals

Reliability: R1 Task contract · R2 Observable tool results · R3 State and memory ·
R4 Evidence loops · R5 Recovery · R6 Verification and approval · R7 Handoffs

Operations: O1 Environment · O2 Service health and fallbacks · O3 Network boundary ·
O4 Live evaluation and corrections · O5 Maintenance

P-all Review checklist

---

## P1 — Harness engineering

**What:** Everything around the model that turns reasoning into controlled action.
**Flow:** task → validate → model plans → tool through the gate → trace → feedback.
**API:** `Harness(models=[primary, backup], tools, ...)`, `TransientError`, `Tool(fallback=...)`.
**Checklist:**
- At least two models in the list for fallback
- A tool that only reads raises `TransientError` for a timeout, 429 or 5xx, and is tried again
- A tool that changes something is never tried again by the harness: a timeout does not say whether the change happened. It raises `NotExecuted` when it surely did not (refused, 429, could not connect); then the model or the fallback may go on
- Flaky external tools declare a `fallback`
- New providers implement `ModelClient.step()` returning `text`, `tool_calls`, `tokens`, `raw`, plus `dollars` and `gpu_minutes`. A client that sets `api` receives one history that is the same for every provider, so a run can move between vendors; `OpenAIClient` covers every server in the OpenAI format. `OllamaClient` is the local adapter (`pip install safe-agent-harness[ollama]`).
**Mistake:** Safety rules that exist only in the system prompt.

## P2 — Narrow scope

**What:** One agent, one job.
**API:** `Harness(system=...)` and the contents of `ToolRegistry`.
**Checklist:**
- `system` states purpose and a never-do list
- Every registered tool traces back to the purpose
- Out-of-scope requests get a clear refusal
- `system` holds what every task needs. Procedures only some tasks need go in files or skills the agent reads when it needs them, not in the prompt
- Many rarely used tools are loaded on demand, not sent with every request
**Mistake:** A general agent with 20 tools that can't be tested.

## P3 — Least-privilege tools

**What:** Minimum access per tool, under the agent's own identity.
**API:** each tool function builds its own scoped client; strict Pydantic fields (`pattern=`, `gt=`, `le=`, `max_length=`). With `@tool` on a typed function, put the constraints in the type: `order_id: Annotated[str, Field(pattern=r"^[A-Z]\d+$")]`.
**Checklist:**
- No shared, personal, or admin credentials
- Separate dev and prod keys, loaded from env or a vault
- Args models constrain every field (IDs by pattern, amounts by range)
- If the agent must not touch something, its environment holds no credential that can
- An action that needs a boundary, a person's answer, or an audit record is its own typed tool, not a shell command: the harness can gate and log arguments, not a command string
- A tool that overwrites something checks that it has not changed since the agent last read it
**Mistake:** Using a developer's personal API key or a DB admin login.

## P4 — Action risk tiers

**What:** Gate each action by blast radius.
**API:** `risk=Risk.READ | WRITE | IRREVERSIBLE`; `approver=` on the harness.
Approvers: `deny_all` (default), `policy_approver(rules, escalate=...)`, `cli_approver`, `allow_all` (tests only).
Any approver exception is treated as a denial. An approver that returns text says no, and the
agent is told why. `before_tool=rule` refuses a call before anyone is asked: `rule(tool, args, view)`
returns the reason, or None to go on, and `view["calls"]` lists every finished call, so "no deploy
before the tests passed" is five lines of code. A rule that breaks refuses. `view["user_id"]` is who
the work is for: "only this user's own orders" compares with it, never with an id the model sent.
`view["untrusted"]`, and `request.untrusted` for an approver, say that the run has read outside text.
An approver sees the checked arguments, defaults included.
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
- An agent that reads outside text and can also send, pay or delete has a `before_tool` rule that narrows those tools once `view["untrusted"]` is true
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
Events: `run_start`, `run_resumed`, `model_step`, `tool_call`, `tool_result`, `tool_failed`, `tool_fallback`,
`args_rejected`, `idempotency_rejected`, `tool_blocked`, `approval_requested`, `approval_granted`, `approval_denied`,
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
`run_evals(min_by_tag={"migration": 1.0})` holds one kind of case to its own rate, because a good
average hides it. `stratified_sample(items, key, per_group)` picks results for people to check.
**Two suites:** `FakeModel` scripts test the guards on every commit, and cannot notice a bad
prompt or a worse model. Real-model cases test the behaviour, before a model or prompt change.
**Compare:** `compare_evals(old, new)` on the same 20 or more cases, each run three times
(`cases * 3`), says better, worse, not worse, or cannot tell. More cases help more than more runs.
Set the number before the first run, change one thing, and keep some cases that tuning never sees.
**What is missing:** `report.not_measured()` names the kinds nobody tests (accuracy, groundedness,
safety, security, cost, latency). `max_cost=` and `max_seconds=` fail a case that is right but dear or slow.
**A model as judge:** not the agent's own model, one question per judge, "cannot tell" allowed.
`judge_agreement(judge, labelled)` shows how much of what people failed it lets through: run it
before trusting the judge, and again when scores move.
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
`Harness(record=...)` and every run starts with it in the prompt; what changes during a run the
model sees in its tool results, and after a pause it is told. Register `record.tools()` so the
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
- The stable part of each request comes first (system prompt, tool list) and stays byte-identical, so it is served from the prompt cache; new facts are appended, never edited into the prompt. The harness fixes the system prompt, record and lessons when a run starts
- On Claude, `AnthropicClient(cache=True)` reuses the growing history too; `process_report` shows `cache_hit_rate`, and a rate of 0 over many steps means something in the prompt changes
- Long runs use the provider's compaction or context editing, and a file the agent writes its own notes to, before anyone builds retrieval around the model
- Large tool results are filtered by code the agent runs, so only what matters enters the context
**Mistake:** Saving every observation, so old guesses can't be told from confirmed facts.

## R4 — Evidence loops and honest stops

**What:** Produce → check → interpret the failure → correct → check again, with a defined end.
**API:** run with `structured=True`. `RunResult.stop_reason` is `completed`, `budget`, `stalled`,
`rate_limited`, `disabled`, `output_rejected`, `verification_failed`, `truncated` (the reply was
cut off, paused, or never matched its schema), `empty_reply`, `preflight`, or `error`.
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
`resume(path)` continues from there. `resume(path, note="a.py changed")` tells it what is new;
`fork_to=` starts a second approach from the same point and leaves the first as it is.
**How an irreversible call is protected (v0.3.0):**
- Its key is recorded as submitted, and the checkpoint saved, before the tool runs.
- If the tool then fails, or the run dies and is resumed, the call is settled, not sent again.
  Give the tool `reconcile=fn`: it asks the external system and returns `None` if the action did
  not happen, or a description of what exists if it did. Look it up by `idempotency_key`, which a tool gets
  when it names it as an argument: by the order alone, an earlier refund looks like this one.
- Without `reconcile`, the outcome is reported as unknown, the key stays blocked, and the item is
  listed in `RunResult.unresolved` for a person to check.
- Raise `NotExecuted` from a tool when the action definitely did not happen. That frees the key.
- A timeout is a timeout, raised or returned: `ToolResult(status="environment_failure")` from an irreversible
  tool is settled in the same way. `status="failed"` means that it did not happen, such as a declined card. If
  `reconcile` then finds the action all the same, the outcome is unknown.
- A key counts for one user, in every conversation and for every helper agent, in one `Harness` object.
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
**API:** each worker is its own `Harness` with its own `ToolRegistry`, `budget`, and scope.
`worker.as_tool(name, description)` hands it to a lead: each call is a fresh run that sees only its
work package, its failure and open points land in the lead's `unresolved`, and its cost counts
towards the lead's limits. For a fixed order, call the workers from your own code and run
independent ones at the same time: `examples/review_team.py`.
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
- A worker exists for a reason you can name: fresh context for a side task, parallel work, or narrower permissions. Work that fits one context stays in one loop
- A cheaper model is used as a worker with its own context, not by switching model mid-run, which throws the cache away
- The scope list is written before the split: every item has one owner, and the merged result is checked against the list
**Mistake:** Sending three artifacts back for a rewrite because one of them failed.

---

## O1 — Environment awareness

**What:** The agent and its harness know whether they are in dev, staging, or production, and the rules tighten in code as the stakes rise.
**API:** `AGENT_ENV=dev|staging|production` or `Harness(env=...)`; `current_env()`. An unknown value is an error. `Tool(envs=("dev", "staging"))` keeps a tool out of every other environment: it is not offered to the model and is refused if called. The environment is in `run_start`, `RunResult.env`, and every `FailureLog` item, and the model is told it when it was stated.
In production: `allow_all` cannot be constructed into a harness; `run_in_sandbox(use_docker=False)` raises; no dollar cap, no output validator, a logging-only trace sink, and an in-memory failure log become blocking; and the harness runs its own audit before the first run and ends with `stop_reason="preflight"` on a blocking finding (`preflight_ignore=[ids]` accepts one).
**Checklist:**
- `AGENT_ENV` is set by the deploy config, never by the agent's own code
- `safe-agent-harness audit agent.py --env production` runs in CI
- Tools that seed, wipe, or mock data are limited with `envs=`
- Each environment has its own credentials, and production's are not on a developer machine
**Mistake:** One configuration for every environment, with the production differences kept in someone's head.

## O2 — Service health and fallbacks

**What:** When a model or tool is down, the agent degrades in a way you can see, and stops hammering the service.
**API:** `Harness(breaker=CircuitBreaker(threshold=5, cooldown=30))` skips a model or tool after repeated failures and tests it again after the cooldown. `RunResult.fallbacks` and the `model_fallback` and `tool_fallback` events name every backup that served a run. `AGENT_KILL_SWITCH=1` stops new runs and, between steps, runs already going. A reply cut off at `max_tokens` ends as `truncated` and an empty one as `empty_reply`: neither is reported as an answer.
**Checklist:**
- A fallback tool has the same or a lower risk tier than the tool it replaces
- The caller reads `fallbacks`: a backup model's answer may need a second look
- Alert when the fallback rate rises; a fallback that serves most runs is the real primary
- Breaker state is per process: with several instances, expect each to learn on its own
- `max_tokens` on each model is sized from real replies, with `truncated` stops counted
**Mistake:** A fallback that silently hides an outage for a week.

## O3 — Network boundary

**What:** The agent reaches only the hosts it needs, and nothing reaches its controls from outside.
**API:** `check_url(url, allowed_hosts)` raises `EgressDenied` unless the host is on the list and resolves to a public address; call it in every tool that fetches a URL the model or a document supplied. `run_in_sandbox(use_docker=True)` runs with no network. `LiveView` serves on this machine, refuses a foreign Host header, and takes a decision only with its token; on another address every request needs the token.
**Checklist:**
- Fetch tools call `check_url`, and production traffic also leaves through an egress proxy with the same list
- Credentials come from a vault or the platform, are scoped to one agent, and never appear in a prompt or tool result
- The live view is behind your own TLS and sign-in before anyone outside the machine can open it
- Inbound webhooks that start runs are authenticated and rate limited per caller
**Mistake:** A fetch tool that will read `http://169.254.169.254/` because a web page asked it to.

## O4 — Live evaluation and approved corrections

**What:** The run is checked while it happens, and a change of course reaches the agent only after a person approves it.
**Loop:** model → gate → tool → monitor → (suggest → review → apply) → model … → verifier → answer. Each arrow is a trace event, so the live view shows it as it happens.
**API:** `Harness(monitor=fn, reviewer=fn, max_corrections=2, lessons=Lessons(path))`. `monitor(run)` runs after each tool step and returns a `Verdict`; a failed one with a `suggestion` becomes a `Correction`. `reviewer(correction)` returns `True`, an edited text, or `False`. With no reviewer nothing is applied. `Lessons` keeps approved corrections and shows them to the model in later runs. `Judge(model, level="result"|"process"|"design", rubric=...)` is a model-backed check for `verifier=` or `monitor=`; what it costs is charged to the run's budget.
`LiveView(store="runs.jsonl")` keeps every event; `view.approver` and `view.reviewer` put the decision on the page; `view.attach(agent)` lets the page start a run. The page totals tokens and dollars across runs. Events: `eval`, `correction_suggested`, `correction_applied`, `correction_rejected`, `decision_requested`, `decision_made`.
**Checklist:**
- The monitor is deterministic where it can be; a `Judge` is for what code cannot check
- The judge model is at least as capable as the agent's and reads the run as data
- A reviewer is set wherever a monitor is, and someone is there to answer: no answer is a no
- Each approved correction that keeps recurring becomes code or an eval case, then leaves `Lessons`
- Level `design` and `process` are run on request or on a sample, not on every step
**Mistake:** Letting an evaluator rewrite the agent's instructions with nobody reading the change.

## O5 — Maintenance

**What:** The agent stays correct as models, tools, and traffic change.
**API:** `FailureLog(path)` items carry a time and the environment. `safe-agent-harness report trace.jsonl` (or `process_report(source)`) counts stops, failures, fallbacks, denials, and corrections across runs and says what to look at first. `draft_cases_from_failures()` turns logged failures into eval cases. A crash inside the loop is traced as `run_error` with its type.
**Checklist:**
- The report is read on a schedule, and each "look at first" line becomes a change or an accepted risk
- Limits, `max_tokens`, and effort are re-measured at every model change; the price table in `models.py` is checked against the provider's
- The eval suite runs before a model, prompt, or tool change ships, and after a provider incident
- Trace and failure files are rotated or shipped to a backend with a retention period
- The library version is pinned, and `CHANGELOG.md` is read before an upgrade
- At every model change, ask of each guard, reminder, review stage, and reset: which failure was this added for, and does it still happen? Remove one at a time, with the eval that would catch its failure in place first
- Never on the removal list: approvals, argument validation, limits, sandboxing, output checks, traces. Those are boundaries, not compensation for a weak model
**A new model version:** pin the full model name, find the retirement date, and compare old with new:

| Result | Do |
|---|---|
| Not worse | Move in steps; keep the old one as the backup until it retires |
| Worse on some cases, time left | Change the prompt for those, compare again on cases you did not tune on |
| Better, but old cases fail on wording | Correct the cases, then take new baselines |
| Worse, cause unknown, time left | Wait, with a date |
| Worse, little time left | Another active model that passes, or a narrower task |

**Mistake:** Tuning limits once, on the model you launched with. Swapping the model name and watching what happens.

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
- A tool that fetches a model-supplied URL without `check_url` or an equivalent (O3)
- A fallback tool with a higher risk tier than the tool it replaces (O2)
- A correction path that reaches the model with no reviewer (O4)

**Non-blocking:**
- New tool with no `EvalCase`
- Missing `fallback` for a flaky external tool
- No `OutputValidator` on an internal-only agent
- No written contract for a new agent (R1)
- Tool failures returned as bare strings with no status (R2)
- Run outcome reported as "finished" without naming the stop (R4)
- No `breaker=` on an agent that calls a rate-limited or flaky service (O2)
- `AGENT_ENV` set in code instead of by the deploy config (O1)
