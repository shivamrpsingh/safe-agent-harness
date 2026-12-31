# Developer prompts

Copy a prompt, fill the `<angle brackets>`, and paste it into Cursor, Claude Code, or any
AI coding tool that has this skill loaded. Each prompt names the pointers it triggers so the
assistant reads the right reference sections.

---

## 1. Start a new agent (P1, P2, P4, R1)

```
Using the sarathi skill, scaffold a new agent.
Purpose: <one sentence>
Never do: <list>
Tools it needs: <tool: what it does>
Done means: <what must be true when it finishes>
Write the task contract first (R1). Use the safe_agent_harness library. Tag each
tool with a risk tier, add Pydantic args models, and end with the exit checklist.
```

## 2. Add a tool (P3, P4, P5, R2)

```
Using sarathi, add a tool named <name> that <does X> via <API/DB>.
Decide its risk tier using the "can it be undone" rule and explain why.
Use a scoped credential from env var <NAME>. Wrap its output as data (P5).
Return a structured result with a status that separates a real failure from an
environment failure (R2). Add one normal and one adversarial eval case for it.
```

## 3. Gate an irreversible action (P4)

```
Using sarathi P4, make <tool> require human approval.
Implement the approver as <Slack button / web UI confirm / CLI prompt>.
Default to deny on timeout after <N> seconds. Add an idempotency key.
```

## 4. Protect against prompt injection (P5)

```
Using sarathi P5, harden this agent against prompt injection from
<web pages / uploaded files / emails / RAG results>. Delimit tool output as data,
confirm no content can change tool permissions, and write 5 injection eval cases.
```

## 5. Sandbox code execution (P6)

```
Using sarathi P6, route all code execution through safe_agent_harness.run_in_sandbox
with Docker. Needed packages: <list>. Network access: <none / allowlist of hosts>.
Show the Dockerfile for the sandbox image.
```

## 6. Set limits and a kill switch (P7)

```
Using sarathi P7, set Budget and RateLimiter values for this agent.
Expected task: ~<N> steps, ~<N> tokens, <N>s. Users: <N> per minute peak.
Move RateLimiter and SessionMemory to Redis. Show how to test the kill switch.
```

## 7. Validate outputs (P8)

```
Using sarathi P8, add output validation to Harness.run().
Output format: <schema or description>. Must redact: <PII types / secrets>.
On a wrong format: verify_retries=1, so the exact error goes back once. On a leaked secret: stop.
```

## 8. Wire observability (P9)

```
Using sarathi P9, set the Tracer sink with <Langfuse /
LangSmith / OpenTelemetry>, and tee it to a LiveView for local runs. Add alerts for cost spikes, tool failure rate over
<N>%, and approval denials. Keep secrets and raw PII out of traces.
```

## 9. Build the eval suite (P10)

```
Using sarathi P10, create two eval suites for this agent. Guards: FakeModel
scripts for injection, bad arguments, budget and private data, on every commit.
Behaviour: at least 20 cases on the real model, mixed like real traffic, each with
a known right answer, run three times before a model or prompt change and
judged with compare_evals. The decision it is for: <commit, change, release>.
```

## 10. Review a PR (all)

```
Using sarathi, review this diff against the P-all review checklist
in references/pointers.md. List blocking issues first, then non-blocking,
each with the file, line, pointer number, and a concrete fix.
```

## 11. Debug an agent run (P9, P1)

```
Using sarathi P9, here is the trace for run <trace_id>:
<paste JSON events>
Explain what happened step by step. Then say which layer failed first: a tool, retrieval,
an invented answer, the prompt, or the model. Fix that layer, and add a case that reproduces it.
```

## 12. Audit an existing agent (all)

```
Using sarathi, audit <path/to/agent>. Score each of the 10 safety
pointers and 7 reliability pointers as done, partial, or missing, with evidence
from the code. Then give a prioritized fix list in the build order from SKILL.md.
```

## 13. Write a task contract (R1)

```
Using sarathi R1, write the task contract for this agent.
Request as given: <the original ask>
Must not change: <behavior, schema, API>
Produce objective, constraints, acceptance conditions, and delivery. Keep
requirements apart from working hypotheses. List which constraints need to be
enforced in code and where (tool registry, args model, approver).
```

## 14. Make tool results observable (R2)

```
Using sarathi R2, rework the results of <tool or all tools> in
<path> to return ToolResult. status separates ok, a real failure, and an
environment failure. Create tools set resource_id. Check tools keep the exit
code and failing output in data. Store full logs at <location> and set
log_ref.
```

## 15. Add a task record and memory (R3)

```
Using sarathi R3, add a TaskRecord at <path> to this agent, pass it
as Harness(record=...), and register record.tools(). For knowledge that
outlasts a task, add a MemoryStore at <path> and give each entry a source and
an expires date. Say which facts are looked up live by a tool instead of
remembered.
```

## 16. Stop honestly (R4)

```
Using sarathi R4, make the caller of this agent run it with
structured=True and report RunResult.stop_reason and RunResult.unresolved, not
just the answer text. Set stall_after=<N> on the Harness. Feedback after a
failed check must say what passed and what broke.
```

## 17. Make recovery safe (R5)

```
Using sarathi R5, make <tool> safe to retry and this agent safe to
resume. Add a reconcile= function that looks up earlier attempts in
<external system> by <stable identifier>, and pass the idempotency key through
to it. Raise NotExecuted where the action definitely did not happen. Set undo=.
Run with checkpoint= and show the resume path. Before the next action after a
resume, re-check <branch / version / credentials / acceptance conditions>.
```

## 18. Verify independently (R6)

```
Using sarathi R6, add Harness(verifier=...) to this agent. The
verifier checks the contract at <path> by <running a command / a separate
read-only Harness> and returns a Verdict with a reason for each failed
acceptance condition and the artifact version it checked. Set verify_retries
to <N>. The executor's tools must not be able to edit <acceptance checks path>.
```

## 19. Split work across agents (R7)

```
Using sarathi R7, split <task> across workers only where a named
failure justifies it. For each pair of parallel tasks, list what they read,
what they change, and what must stay still. Define the work package for each
handoff, the merge rule, and how a single failed unit is sent back without
touching the verified ones.
```

## 20. Make an agent environment-aware (O1)

```
Using sarathi O1, make <agent path> aware of its environment. AGENT_ENV is set
by <deploy config>. Limit <tools> to <dev/staging> with envs=. Run the audit
with --env production and fix every blocking finding; list any you want to
accept with preflight_ignore and why.
```

## 21. Make outages visible (O2)

```
Using sarathi O2, add a CircuitBreaker to <agent path>, check that every
fallback tool has the same or a lower risk tier, and make the caller at <path>
report RunResult.fallbacks and the truncated and empty_reply stops. Add a test
for each with FakeModel.
```

## 22. Close the network boundary (O3)

```
Using sarathi O3, list every tool in <agent path> that makes a network call,
and the hosts each one needs. Add check_url with that allow-list to the ones
that take a URL from the model or a document. Say what an egress proxy for
<platform> must allow.
```

## 23. Evaluate live and approve corrections (O4)

```
Using sarathi O4, connect <agent path> to the live view: LiveView(store=<file>),
approver=view.approver, monitor=<a deterministic check, or Judge at level
result/process/design with this rubric: ...>, reviewer=view.reviewer, and
Lessons(<file>). Corrections must not reach the agent without approval. Show me
the address and what I will be asked to decide.
```

## 24. Set up maintenance (O5)

```
Using sarathi O5, set up upkeep for <agent path>: FailureLog and traces
written to <where>, `safe-agent-harness report` run <how often>, and a
checklist for a model change (limits, max_tokens, prices, eval suite). Turn
the current failure log into draft eval cases.
```
