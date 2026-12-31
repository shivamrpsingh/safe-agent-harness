# Running an agent in production

This is the guide for taking an agent built on `safe-agent-harness` from a laptop to a
service that other people depend on. It covers the five operations pointers (O1–O5), says
what the library enforces in code, and ends with the gaps that are still yours to close.

Short version:

```python
from safe_agent_harness import (AnthropicClient, CircuitBreaker, CostBudget, FailureLog,
                                Harness, Judge, Lessons, LiveView, OutputValidator, Tracer)

view = LiveView(store="/var/lib/agent/runs.jsonl")          # every event kept
agent = Harness(
    [AnthropicClient("claude-opus-5-6", max_tokens=16000), backup_model], tools,
    name="support", system=SYSTEM,                           # purpose and never-do list
    breaker=CircuitBreaker(),                                # O2
    tracer=Tracer(view.tee(your_trace_backend)),             # P9
    failures=FailureLog("/var/lib/agent/failures.jsonl"),    # O5
    approver=view.approver,                                  # P4: a person, on the page
    monitor=Judge(judge_model, level="process"),             # O4: checks each step
    reviewer=view.reviewer,                                  # O4: approves each correction
    lessons=Lessons("/var/lib/agent/lessons.jsonl"),
    output_validator=OutputValidator(), budget=lambda: CostBudget(max_steps=12, max_dollars=2),
    stall_after=3, verifier=acceptance_check)
```

with `AGENT_ENV=production` set by the deploy config. The model named here needs 30-day
data retention on your Anthropic account; under zero data retention use `claude-opus-5-5`.

**If data must stay somewhere**, add `model_hosts=["bedrock-runtime.eu-central-1.amazonaws.com"]`. The
agent is then not built when any model, the backup, a judge or a worker's model calls another address, or
does not say which one it calls. It checks the address only: where the provider processes and stores the
data is set by the endpoint, the account, and your contract. On the Claude API the address is the same
everywhere, so the region is a setting there: `params={"inference_geo": "us"}`.

## The loop

One run is a cycle with gates. Every arrow is a trace event, so the live view and your trace
backend show the same thing.

```
            ┌────────────────────────────────────────────────────────────┐
            │                                                            │
task ─► preflight ─► model ─► gate ─► tool ─► monitor ─► (suggest ─► review ─► apply)
  (audit, kill     (fallback, (args,   (retry,   (eval)      a person approves,
   switch, rate     breaker)   risk,    fallback,            edits, or rejects
   limit)                      approval) reconcile)
                      │
                      └─► answer ─► output check ─► verifier ─► result (stop_reason, unresolved,
                                                     │                  fallbacks, corrections)
                                                     └─► back to the model, at most verify_retries times
```

The cycles are bounded in code: `max_steps`, `max_dollars`, `max_seconds`, `stall_after`,
`verify_retries`, and `max_corrections`. Nothing loops until a model decides to stop.

What the run learns goes to three places, each with a gate:

| Where | What goes in | Who lets it in |
|---|---|---|
| `Lessons` | Corrections, shown to the model in later runs | The reviewer, per correction |
| Eval suite | Failures, as regression cases (`draft_cases_from_failures`) | A developer writes the check |
| Code | A limit, a tool description, a fallback, a `reconcile` | Code review |

Nothing a tool returned or a web page said reaches the next run's instructions without a
person reading it.

## O1. Environment

Set `AGENT_ENV` to `dev`, `staging`, or `production` in the deploy config. A value that is
none of these stops the agent at start, so a typo cannot switch production rules off.

| | dev | staging | production |
|---|---|---|---|
| `allow_all` approver | allowed | allowed | refused when the `Harness` is built |
| `run_in_sandbox(use_docker=False)` | allowed | allowed | raises |
| No dollar cap, no output validator, logging-only traces, in-memory failure log | advice | advice | blocking |
| The agent's own audit before the first run | not run | not run | a blocking finding ends the run as `preflight` |
| Tools with `envs=("dev",)` | offered | not offered, refused | not offered, refused |

The model is told the environment when it was stated. Use staging with real integrations and
test accounts; `envs=` keeps seed and wipe tools out of everything but dev.

In CI: `safe-agent-harness audit agents/support.py --env production` exits 1 on a blocking
finding. Accept a finding you have read with `--ignore ID`, and at run time with
`Harness(preflight_ignore=["ID"])`.

## O2. Service health and fallbacks

- **Models.** Pass at least two. A backup that answers is named in `RunResult.fallbacks` and
  a `model_fallback` event. Decide what your caller does with a backup's answer.
- **Route.** `route=ladder()` treats the list as a ladder, cheapest first: it moves a run up
  after trouble and down when the dollar limit is nearly spent. If the chosen model is down,
  a stronger one is tried before a weaker one. See [routing.md](routing.md).
- **Breaker.** `CircuitBreaker(threshold=5, cooldown=30)` stops calling a model or tool after
  five failures in a row, and tests it once after the cooldown. With no model left, runs end
  quickly as `error` instead of each waiting out its retries.
- **Tools.** `fallback=` names another tool. The audit blocks a fallback that is not
  registered and warns about one with a higher risk tier.
- **Honest stops.** A reply cut off at `max_tokens` ends as `truncated`, and none of its tool
  calls run. An empty reply ends as `empty_reply`. Size `max_tokens` from real replies:
  thinking counts toward it on current Claude models.
- **Writes are not repeated.** The harness tries a read again after a `TransientError`, never
  a tool that changes something, and hands a write to a fallback only after `NotExecuted`.
- **Kill switch.** `AGENT_KILL_SWITCH=1` (or `true`, `yes`, `on`) stops new runs and, before the next model step or tool call, running ones. It
  is an environment variable, so it reaches a process only when that process can see the
  change. See the gaps below.

Alert on: the share of runs with a fallback, `truncated` and `empty_reply` stops,
`outcome_unknown` events, and denials.

## O3. Network

**Out.** The harness does not make network calls for tools; your tool functions do. In each
tool that fetches a URL the model or a document supplied:

```python
@tool(untrusted_output=True)
def fetch_page(url: str):
    """Fetch a page from the help centre."""
    return http_get(check_url(url, ["help.example.com"]))     # raises EgressDenied
```

`check_url` requires https, a host on the list, no credentials in the URL, and an address
that is public. It checks the address when called; the HTTP client resolves the name again.
Close that window with an egress proxy or firewall that enforces the same list. Generated
code runs in `run_in_sandbox(use_docker=True)`, which has no network.

**In.** The live view accepts decisions, so treat it as a control surface:

- On `127.0.0.1` it refuses any request whose Host header is not this machine, and a decision
  needs the token the page was served with, sent in a header another site cannot set.
- On any other address every request needs the token (`view.url` carries it). The traffic is
  plain HTTP. Put it behind your own reverse proxy with TLS and sign-in, and keep it off the
  public internet.
- Everyone who can open the page can approve. If approvals need named people or two of them,
  write an `approver` that calls your own system; the page is one implementation of a
  two-line interface.

**Secrets.** Give each agent its own scoped credentials from your platform's secret store.
Trace events are redacted before they reach a sink, by regex: treat that as a second layer,
not the control.

## O4. Live evaluation and corrections

Three levels, set on the `Judge` or checked by your own function:

| Level | Question | Where it runs |
|---|---|---|
| `result` | Does the answer do what was asked, with support in the steps? | `verifier=`, on every run |
| `process` | Wasted steps, ignored failures, cost out of proportion? | `monitor=`, or on a sample of stored runs |
| `design` | Do the tools, limits, and instructions fit the work? | On request: `/sarathi-optimize runs.jsonl design` |

A monitor's suggestion is traced as `correction_suggested` and goes to the reviewer. The
reviewer approves, edits, or rejects it; only then is it appended to the conversation
(`correction_applied`) and stored in `Lessons`. No reviewer, no answer in
`decide_timeout` seconds, or a reviewer that raises all mean no. At most
`max_corrections` are applied per run.

A check on every step costs a model call per step. Prefer a function for anything a function
can check, and keep `Judge` for what needs reading. Give the judge a model at least as
capable as the agent's.

What the free checks catch is measured, not claimed: `safe-agent-harness selfeval` plays 46
scripted runs (tool failures, denials, circles, planted text, bad arguments, and clean runs)
and reports how many the checks judge correctly. A problem is a failed check; something a
guard handled, such as a backup that answered or data removed from the answer, is a note on
a passing check. These checks read trace events and call no model, so they cannot judge
whether an answer is right: use a `Judge` for that.

One switch turns all of this on or off for a project: `safe-agent-harness live on` writes
`live on` to `.sarathi`, and `live(agent)` in the agent's file then wires the page, the
store, a free check after each tool step, and a check when each run ends. Leave it off in
production unless the page sits behind your own sign-in.

The same file sets how much is done. `detail lite|standard|full` sets three things at once,
and `watch`, `trace`, and `eval` set one each: `trace lite` keeps tool arguments, tool
results, tool error text, record ids, a verifier's reasons, and answers out of trace events, which is the setting for a shared
machine (a question waiting for approval still shows its arguments); `eval lite` checks a
run once, when it ends; `eval full` adds a `Judge` on each step and costs tokens. `checks
task model system` picks what the free checks may flag. `settings(root)` reads the file and
`SARATHI_DETAIL` overrides it for one run.

Every check carries `about` (`task`, `model`, `system`, or `sdlc` for a case from
`run_evals(..., sink=view)`) and the turn of the loop it is about, so the page can group
checks by kind and open the turn that failed. A run started inside another run's tool has
that run's `trace_id` as `parent` in its `run_start` event; the page shows which agent
called which. The link follows the calling thread: a tool that starts a run on another thread
or a pool must carry the context over itself (`contextvars.copy_context().run(...)`), or the
run is shown with no parent.

`view.attach(agent)` adds a task box, so an operator can start a run from the page. It goes
through the same token check as a decision, and at most four page-started runs go at once.

On the page (`python examples/live_review.py` shows it with no API key): totals for tokens
and dollars across every run, the run, each check
with its score and reasons, and a "Needs your decision" card with Approve and Deny for an
irreversible action, or Approve, edit, and Reject for a correction.

![The live view waiting for approval of a refund, after an edited correction](live-review.png)

## O5. Maintenance

| When | Do |
|---|---|
| Daily or weekly | `safe-agent-harness report runs.jsonl`. Each "look at first" line becomes a change or an accepted risk |
| After an incident | Add the failing run as an eval case (`safe-agent-harness evals-from-failures failures.jsonl`) |
| Model change | Re-measure `max_steps`, `max_tokens`, effort, and cost per completed task on the eval suite. Check the price table in `models.py`: an unknown model is billed at the most expensive known rate, which is safe but wrong |
| Library upgrade | Pin the version. Read `CHANGELOG.md`. Run the audit and the eval suite |
| Monthly | Read `Lessons`. Turn a correction that keeps applying into code or an eval case, then remove it |

`runs.jsonl`, `failures.jsonl`, and `lessons.jsonl` grow without bound. Rotate them or ship
them to your log platform with a retention period that fits the data in them.

## The live view over a network

The page loads the history in one compressed download and then listens only for what is
new. Measured in headless Chrome with 18,200 events held (close to the default `keep` of
20,000):

| Link | Before 0.7.0 | Now |
|---|---|---|
| This machine | 0.3 s | 0.1 s |
| 5 Mbit/s, 80 ms delay | 6.7 s | 0.5 s |
| 1.5 Mbit/s, 150 ms delay | 22 s | 1.4 s |

The server does less work than before for one page load: one JSON body and one pass of
gzip (about 30 ms) against 18,200 separate messages (about 60 ms before the writes).

What is not built, in the order it would pay off, each with the sign that it is needed:

1. **Send summaries, not history.** The server keeps the reduced state of each finished run
   and sends events only for runs that are open or recent; an older run's events are
   fetched when someone opens it. Needed when `keep` is raised well past 20,000 or the
   first load passes a second again.
2. **List only what fits.** "One agent" draws every run of the agent: about 15 ms for an
   update with 220 runs. Needed when one agent passes a few hundred runs on the page.
3. **Update, not rebuild.** The cards under the diagram are rebuilt on every update; the
   diagram already moves its own elements. Needed when updates arrive faster than the page
   can draw them (it draws at most once a frame, so today events are batched, not lost).
4. **Cache the page.** The page is sent in full on every load because it carries the
   token. Splitting the token out would let the browser keep the rest.

## Gaps that are still yours

The library is honest about these. Each is a real limit for a multi-instance deployment.

| Gap | What happens | What to do today |
|---|---|---|
| Idempotency keys, session memory, rate limits, and breaker state live in the `Harness` object | Two objects or two instances can each accept the same key once; limits are per instance | Build the agent once, not for each request. Run one instance per user (sticky routing), or wrap `RateLimiter` and `SessionMemory` with a shared store. Pass the key on to the external system, so that it refuses a duplicate, and give every irreversible tool a `reconcile=` |
| The kill switch is an environment variable | A running process sees it only if its environment changes | Flip it through your platform's config and restart, or wrap `Harness.run` with a check of your own feature flag |
| No per-tool timeout | A tool that hangs holds the run; `max_seconds` is checked between steps | Set a timeout inside each tool's own client. A read raises `TransientError` and is tried again; a tool that changes something lets the error through, because nobody knows yet whether it happened |
| The live view has one shared token and no user accounts | Anyone with the page can approve | Put it behind sign-in, or write an `approver` and `reviewer` against your own system |
| No async API; an async tool is refused | One run holds one thread, including while it waits for a person | Run agents in a worker pool; use `checkpoint=` and `resume()` for long waits |
| Redaction and injection scans are regex | They miss what they do not know | Least privilege (P3) and approvals (P4) are the control |
| `TaskRecord` and `Lessons` are read into the system prompt when a run starts | A change made from outside while the run is going is seen by the next run. A model fallback mid-run starts a new prompt cache | Keep both short. Send news to a running agent with `resume(note=)` or a tool |
| The loop sends every tool result to the model | A large result is paid for on every later step | Return a summary and a `log_ref` from the tool (`ToolResult`), or let the agent filter results in sandboxed code |
| Traces are JSON lines, not OpenTelemetry | No spans in your APM out of the box | Pass a sink that maps events to spans; `trace_id` is on every event |

The last word on design: boundaries stay, compensation goes. At each model change, re-test
every guard that was added because an older model needed it. See "Keep the harness thin" in
the skill, and Anthropic's [three patterns for harness design](https://claude.com/resources/articles/harnessing-claudes-intelligence).

If you close one of these in a general way, a pull request is welcome. See
[CONTRIBUTING.md](../CONTRIBUTING.md).
