# The library

Build your own agents with safety, recovery and evaluation in code.

## Why

Most agent failures aren't model failures. They're harness failures: a tool with admin
credentials, a refund with no approval, generated code on the host, a loop with no cap,
a web page that says "ignore previous instructions". This library puts those controls in
code, where a prompt can't talk its way around them.

## The 10 safety pointers

These keep the agent from doing damage. Each one is enforced by library code.

| # | Pointer | What the library gives you |
|---|---|---|
| 1 | Harness engineering | `Harness` with retries, tool fallbacks, model fallbacks, honest degradation |
| 2 | Narrow scope | `system=` purpose and never-do list; small `ToolRegistry` |
| 3 | Least privilege | Strict Pydantic args per tool, validated before anything runs |
| 4 | Risk tiers | `Risk.READ / WRITE / IRREVERSIBLE`, approvers that fail closed |
| 5 | Input distrust | `untrusted_output=True` wraps content as data and flags injection |
| 6 | Sandboxing | `run_in_sandbox()` in Docker: no network, read-only, capped |
| 7 | Hard limits | `CostBudget` (dollars and GPU-minutes), `RateLimiter`, `AGENT_KILL_SWITCH` |
| 8 | Output validation | `OutputValidator`: schema, PII redaction, secret blocking |
| 9 | Observability | `Tracer` JSON events, `FailureLog` feedback loop |
| 10 | Evals | `EvalCase`, `run_evals(threshold=...)` as a CI gate |

## The 7 reliability pointers

These keep long work correct. An agent can pass its tests and still miss the task, answer
from stale information, or repeat an action that already succeeded after a timeout. The
skill teaches the practice for each, and since 0.3.0 the library backs most of them with
code. Where it has no API yet, the practice lives in your own code, and the table says so.

| # | Pointer | The question it answers | In the library today |
|---|---|---|---|
| R1 | Task contract | What must be true when the agent is done? | Your own file or Pydantic model; acceptance conditions go to `verifier=` |
| R2 | Observable tool results | Did the fix fail, or did the test database never start? | `ToolResult(status=, resource_id=, log_ref=)` |
| R3 | Context, memory, state, history | Where does each kind of information live? | `TaskRecord`, `MemoryStore`, `checkpoint=`, `Tracer` |
| R4 | Evidence loops and honest stops | Why did the run stop, and what is unresolved? | `RunResult.stop_reason`, `.unresolved`, `stall_after=` |
| R5 | Recovery as reconciliation | After a crash, what actually happened? | `checkpoint=`, `resume()`, `reconcile=`, `NotExecuted` |
| R6 | Verification and approval | Who checked the result, and against what? | `verifier=`, `Verdict`, `ApprovalRequest` |
| R7 | Handoffs and targeted returns | How do several agents share work without redoing it? | One `Harness` per worker; no orchestration yet |

## The 5 operations pointers

These keep an agent running once other people depend on it. All of it is off until you set
it, so an existing agent behaves as before.

| # | Pointer | The question it answers | In the library |
|---|---|---|---|
| O1 | Environment awareness | Is this dev, staging, or production, and do the rules know? | `AGENT_ENV`, `Harness(env=)`, `Tool(envs=)`, the production preflight audit |
| O2 | Service health and fallbacks | A model is down. Who answered, and are we still calling it? | `CircuitBreaker`, `RunResult.fallbacks`, `truncated` and `empty_reply` stops, kill switch mid-run |
| O3 | Network boundary | What can the agent reach, and what can reach its controls? | `check_url`, sandbox with no network, live view token and Host check |
| O4 | Live evaluation and corrections | Is the run going well, and who approves a change of course? | `monitor=`, `reviewer=`, `Judge`, `Lessons`, `LiveView(store=)`, `view.approver` |
| O5 | Maintenance | What do last week's runs say to fix first? | `FailureLog`, `safe-agent-harness report`, `process_report` |

Full write-ups, with a checklist and a common mistake for each, are in
[pointers.md](../skills/sarathi/references/pointers.md). The deployment guide is
[docs/production.md](production.md).

---

## Quick start (library)

The fastest start is the scaffold. It writes an agent you can run, watch, audit, and test
before you change a line:

```bash
pip install safe-agent-harness
safe-agent-harness new "invoice helper"      # invoice_helper_agent.py and its tests
python invoice_helper_agent.py               # runs with a scripted model, no API key
safe-agent-harness audit invoice_helper_agent.py
```

A tool is a typed function with a docstring. The name, the description, and the argument
checks all come from the function:

```python
from typing import Annotated
from pydantic import Field
from safe_agent_harness import Risk, tool

OrderId = Annotated[str, Field(pattern=r"^[A-Z]\d{1,6}$")]

@tool                                        # a read tool
def lookup_order(order_id: OrderId):
    """Look up an order by ID."""
    return orders.get(order_id) or "No order has this ID."      # found nothing: an answer, not an error

@tool(risk=Risk.IRREVERSIBLE, undo="Finance can claw it back within 30 days.")
def refund(order_id: OrderId, amount: Annotated[float, Field(gt=0, le=1000)]):
    """Refund an order."""
    return payments.refund(order_id, amount)
```

An irreversible tool needs an idempotency key. The harness adds it to the tool's schema, so
the model knows to send one. The longer form below, with an explicit argument model, works
the same way.

```bash
pip install safe-agent-harness            # core
pip install "safe-agent-harness[anthropic]"  # + Claude adapter
```

```python
from pydantic import BaseModel, Field
from safe_agent_harness import (Harness, ToolRegistry, tool, Risk, Budget,
                                policy_approver, cli_approver, OutputValidator,
                                AnthropicClient)

class RefundArgs(BaseModel):
    order_id: str = Field(pattern=r"^[A-Z]\d{1,6}$")
    amount: float = Field(gt=0, le=1000)
    idempotency_key: str = Field(min_length=8)       # required on irreversible tools

@tool("refund", "Refund an order", RefundArgs, risk=Risk.IRREVERSIBLE)
def refund(a: RefundArgs):
    return payments.refund(a.order_id, a.amount)      # your scoped client

agent = Harness(
    models=[AnthropicClient("claude-sonnet-5"), AnthropicClient("claude-haiku-4-5-20251001")],
    tools=ToolRegistry([refund]),
    system="You handle refunds for damaged orders. Never change prices.",
    approver=policy_approver({"refund": lambda a: a["amount"] <= 50}, escalate=cli_approver),
    output_validator=OutputValidator(),
    budget=lambda: Budget(max_steps=6),
)

print(agent.run(user_id="u1", session_id="s1", task="Order A1 arrived broken, refund it"))
```

**Limits.** `budget=` is the stop for a run that will not end by itself: a model that keeps
calling tools, or a task that costs more than it is worth. Leave it out and a run may take
100 model turns and one hour of its own time, with no cap on tokens or money, so ordinary
work does not reach it. Time spent waiting for a person to approve is not counted. Set it
tighter where a run should be short or cheap, as above. A run stopped at a limit says which
one, keeps the work so far, and reports `stop_reason == "budget"`.

Refunds of $50 or less run automatically. Larger ones ask a human. If anything fails,
the agent says what happened and returns a trace ID instead of inventing a result. A
refund sent twice with the same `idempotency_key` runs once for that customer: in every
conversation, from two threads, and when a helper agent sends it. The keys live in the `Harness`
object, so make one and keep it; do not build a new one for each request. Two objects or two
processes do not know of each other: hand the key to the payment service as well.

For a long task, save progress and get a structured result:

```python
result = agent.run("u1", "s1", task, checkpoint="run.json", structured=True)
print(result.status, result.stop_reason)   # "ok" "completed", or "degraded" "budget", ...
print(result.unresolved)                   # what was denied, unknown, or failed a check

agent.resume("run.json")      # after a crash or restart, continue from the last saved step
```

If the run died while an irreversible tool was in flight, `resume()` does not send it again.
Give the tool a `reconcile=` function that asks the external system whether the action
happened; without one, the outcome is reported as unknown and listed in `unresolved`.

A payment needs three things from you:

- **Take the key and pass it on.** Name `idempotency_key` as an argument of the tool, hand it to the payment
  service, and look the payment up by it. An order can have two refunds, and a payment can arrive after
  `reconcile` has already said no. Only the service can refuse the second one.
- **Read `unresolved`, not only the answer.** Every irreversible call that did not happen is named there, also
  when the model says "all paid".
- **Use one checkpoint file for each job.** `run()` on a file that exists starts over. It knows the keys that
  are saved there, so a payment with the same key is not sent again, but it does repeat other writes. To go on, use `resume()`.

`RateLimiter` lets one user start 10 runs a minute unless you pass your own. A `before_tool` rule holds for the
agent it is given to: give a helper its own.

To see runs as they happen, read [The live view](live-view.md).

### Choose the model for each step

By default the first model takes every step and the others are backups for when it fails.
With `route=` the harness asks before each step which model should take it:

```python
from safe_agent_harness import AnthropicClient, CostBudget, Harness, RouteMemory, ladder

agent = Harness(
    [AnthropicClient("claude-haiku-5-5"),                   # cheapest first
     AnthropicClient("claude-sonnet-5-6", effort="medium"),
     AnthropicClient("claude-opus-5-6", effort="high")],    # a rung is any model client
    tools,
    route=ladder(memory=RouteMemory("routes.json")),
    monitor=check, verifier=verify, verify_retries=1,       # where "trouble" comes from
    budget=lambda: CostBudget(max_steps=12, max_dollars=2))
```

The rungs need not come from one vendor. The harness keeps one history for every provider,
so a run can start on a local open model, move up to a hosted one, and come back:

```python
[OpenAIClient("your-local-model", base_url="http://127.0.0.1:8000/v1", api_key="unused", price=(0, 0)),
 OpenAIClient("your-gpt-model", responses=True, effort="low", price=(INPUT, OUTPUT)),   # dollars per million tokens
 AnthropicClient("claude-sonnet-5-6", effort="medium")]
```

`OpenAIClient` speaks Chat Completions, which is also what Gemini's compatible endpoint,
OpenRouter, DeepSeek, vLLM, llama.cpp and LM Studio serve; `responses=True` switches it to
OpenAI's Responses API, which their current reasoning models need for tools. What each
vendor needs set is in [docs/routing.md](routing.md#any-model-any-vendor-any-version).

`ladder()` is the default policy:

- **Start cheap.** The run starts on the first model.
- **Scale up on trouble.** It moves up one rung after a failed check, an answer the verifier
  sent back, two calls in a row that were not valid, or the same call giving the same result
  twice.
- **Scale down on cost.** When 80% of the dollar limit is spent it moves down one rung,
  once, and does not move up again in that run. A cheaper model saves money, not steps or
  tokens, so only a dollar limit triggers this.
- **Learn the starting point.** With `RouteMemory`, once the cheap model has mostly failed
  one kind of task (tasks that differ only in numbers or quoted text are one kind), that
  kind starts one rung higher. Every tenth time it tries the cheaper model again, and
  changing a model in the list starts the learning over.

Every move is a `model_routed` event with its reason, a row on the live view, and an entry
in `RunResult.routes`. A route is a plain function, so you can write your own: it gets the
task, the step, the trouble so far, and how much of each limit is used, and returns a rung.
A route that raises changes nothing. The limits of this, and where it goes next, are in
[docs/routing.md](routing.md).

### Try it without an API key

```bash
git clone https://github.com/shivamrpsingh/safe-agent-harness && cd safe-agent-harness
pip install -e ".[dev]"
python examples/support_agent.py        # scripted run, prints every trace event
cd examples && python eval_suite.py     # 6 eval cases incl. attacks, CI-style exit code
pytest -q                               # the full test suite, offline
```

The support agent demonstrates a DB outage falling back to a cache, a planted prompt
injection being flagged, sandboxed arithmetic, an auto-approved refund, and a customer
email redacted from the answer.

Live with Claude: `export ANTHROPIC_API_KEY=...` then
`python examples/support_agent.py --live "Refund order A1, it arrived broken"`.

---

## API reference

| Object | Purpose |
|---|---|
| `Harness(models, tools, *, approver, system, output_validator, budget, rate_limiter, memory, tracer, failures, stall_after, verifier, verify_retries, record, name, env, breaker, monitor, reviewer, max_corrections, lessons, preflight_ignore)` | The agent loop with every control applied |
| `Harness.run(user_id, session_id, task) -> str` | Run one task; never raises, degrades honestly |
| `Harness.run(..., checkpoint=path, structured=True) -> RunResult` | Save progress; return `answer`, `trace_id`, `steps`, `cost`, `gpu_minutes`, `status`, `stop_reason`, `unresolved`, `verified`, `artifact`, `fallbacks`, `corrections`, `env` |
| `Harness.resume(path)` | Continue a checkpointed run. An irreversible call that was in flight is reconciled, not resent |
| `@tool(name, description, ArgsModel, risk=, fallback=, untrusted_output=, dollars=, gpu_minutes=, reconcile=, undo=, envs=)` | Define a tool. `envs=("dev",)` keeps it out of other environments |
| `ToolResult(status, summary, resource_id, log_ref, data)` | A structured tool result; `status` is `ok`, `failed`, or `environment_failure` |
| `NotExecuted` | Raise from a tool when the action definitely did not happen |
| `@tool` or `@tool(risk=...)` on a typed function | The name, description, and argument schema come from the function and its docstring |
| `Risk.READ / WRITE / IRREVERSIBLE` | Action tiers; irreversible needs approval and an `idempotency_key` argument |
| `deny_all`, `allow_all`, `cli_approver`, `policy_approver(rules, escalate)` | Approvers (fail closed) |
| `ApprovalRequest` | Passed to an approver that takes a third argument: task, description, recent steps, undo |
| `Verdict(passed, reasons, artifact, score, suggestion, tokens, dollars)` | What a `verifier(answer, run)` or `monitor(run)` returns |
| `current_env()`, `AGENT_ENV` | `dev`, `staging`, or `production`; anything else is an error |
| `CircuitBreaker(threshold, cooldown)` | Skips a model or tool that keeps failing, then tests it again |
| `route=ladder(start, up_after, down_at, memory)` | Picks the model for each step: up on trouble, down on cost |
| `RouteMemory(path)` | Remembers which model finished each kind of task, for `ladder(memory=)` |
| `check_url(url, allowed_hosts)` | Raises `EgressDenied` unless the host is listed and resolves to a public address |
| `Judge(model, level, rubric)` | A model that scores a run at `result`, `process`, or `design` level |
| `Correction`, `Lessons(path)` | A suggested change of course; approved ones kept for later runs |
| `process_report(trace)` | Counts across traced runs, and what to look at first |
| `run_in_sandbox(code, use_docker=True, ...)` | Isolated code execution |
| `Budget(max_steps, max_tokens, max_seconds, max_dollars, max_gpu_minutes)`, also exported as `CostBudget` | Limits; a breach raises `BudgetExceeded` |
| `RateLimiter(limit, window)` | Requests per user per window |
| `OutputValidator(schema, redact_kinds, block_on, max_chars)` | Output checks |
| `scan_injection(text)`, `redact(text)`, `wrap_tool_output(name, text)` | Guard helpers |
| `Tracer(sink, redact=True)`, `MemorySink`, `FailureLog(path)` | Observability. Events are redacted before they reach the sink |
| `agent.audit(ignore=[...])` → `AuditReport` | What is unsafe (`blocking`) or unfinished (`advice`) in an agent's configuration; `report.ok`, `report.summary()` |
| `LiveView(store=, decide_timeout=).serve()`, `FileSink(path)` | The live page, and a JSONL sink it can follow. `view.approver` and `view.reviewer` put decisions on the page |
| `TaskRecord(path)`, `MemoryStore(root, session_id, transcript_id)` | What a task has learned; tiered long-term memory |
| `EvalCase`, `run_evals(make_harness, cases, threshold)` | Evals; the report has steps, cost, and stop reason per case, and says what it does not measure. A case about an outage says so with `EvalCase(expects="error")`; any other in which the model never answered is lost. `max_cost=` and `max_seconds=` fail a case over the limit |
| `compare_evals(old, new)` | Whether a changed prompt or model is better, worse, not worse, or cannot be told apart, on the same cases |
| `judge_agreement(judge, labelled)` | How often a `Judge` agrees with people, and what it wrongly passes |
| `draft_cases_from_failures(log_or_path)` | Draft eval cases from a `FailureLog` |
| `AnthropicClient(model)`, `OpenAIClient(model, base_url=, responses=, price=)`, `OllamaClient(model, options=)`, `FakeModel(script)` | Model adapters. `OpenAIClient` covers OpenAI (Chat Completions or Responses) and every server in the same format: Gemini's compatible endpoint, OpenRouter, DeepSeek, vLLM, llama.cpp, LM Studio |

**Other providers:** implement one method.
```python
class MyModel:
    name = "my-model"
    def step(self, system, messages, tools) -> dict:
        return {"text": "...", "tool_calls": [{"id": "...", "name": "...", "input": {...}}],
                "tokens": 123, "raw": None}
```

---

## Command line

| Command | Does |
|---|---|
| `safe-agent-harness new "name"` | Writes `<name>_agent.py` and `test_<name>_agent.py`: a working agent that passes its own audit |
| `safe-agent-harness handoff file.py[:name] -o HANDOFF.md` | Writes the page a new team needs from the agent's configuration: models, tools and who decides, limits, what happens when a part is down, each way a run can end. Lines only people can fill stay yours. `--check` fails in CI when the page is out of date or a line is open |
| `safe-agent-harness audit file.py[:name]` | Reports findings against the pointers. Exits 1 on a blocking finding, so it can gate CI. `--ignore ID` accepts a finding; `--env production` checks it as production will |
| `safe-agent-harness selfeval` | Plays 46 scripted runs, with and without problems, and says how many the live view's checks judge correctly. `--min 0.95` fails below a score; `--json` for machines |
| `safe-agent-harness report trace.jsonl` | Counts stops, failures, fallbacks, denials, and corrections across runs, and says what to look at first. `--json` for machines |
| `safe-agent-harness watch [trace.jsonl]` | Opens the live view on your coding agents in this folder, or on a trace file another process is writing. `--code FOLDER` names the folder; `--demo story` or `--demo endings` plays a scripted demo |
| `safe-agent-harness proof` | Prints the proof card of your coding agents' latest task: what was asked, what changed, which checks passed. `--back N`, `--trace FILE`, `--json` |
| `safe-agent-harness watch --term [...]` | The same as lanes in the terminal; `--once` prints one frame |
| `safe-agent-harness evals-from-failures failures.jsonl` | Drafts eval cases from logged failures |
| `safe-agent-harness init` | Installs the Sarathi skill and commands into a repo |

## Production checklist

The full guide is [docs/production.md](production.md), including the gaps the library
does not close.

- `AGENT_ENV=production` set by the deploy config. The agent then runs its own audit before
  the first run and will not start on a blocking finding.
- `safe-agent-harness audit agent.py --env production` reports no blocking findings, and the advice has been read.
- `breaker=CircuitBreaker()`, and the caller reads `RunResult.fallbacks`.
- Every tool that fetches a URL calls `check_url`, and egress is also limited by the network.
- The live view is behind your own TLS and sign-in if anyone outside the machine opens it.
- `safe-agent-harness report` is read on a schedule.
- `approver` wired to a real human channel (Slack, UI). It denies by default.
- `run_in_sandbox(use_docker=True)`. The subprocess mode is for development only.
- Redis-backed `RateLimiter` and `SessionMemory` when running more than one instance.
- `Tracer(sink=...)` sending to Langfuse, LangSmith, or OpenTelemetry.
- `run_evals(threshold=...)` in CI.

## Limitations

`scan_injection` and `redact` are regex heuristics. They catch common patterns and give
you trace signals; they are not complete defenses. Real protection comes from least
privilege (P3) and approvals (P4): an injected instruction can't do damage if the agent
lacks the permission.

Idempotency keys, session memory, rate limits, and breaker state live in the `Harness` object. With
more than one object or instance, read "Gaps that are still yours" in
[docs/production.md](production.md) first.
