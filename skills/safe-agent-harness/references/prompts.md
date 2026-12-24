# Developer prompts

Copy a prompt, fill the `<angle brackets>`, and paste it into Cursor, Claude Code, or any
AI coding tool that has this skill loaded. Each prompt names the pointers it triggers so the
assistant reads the right reference sections.

---

## 1. Start a new agent (P1, P2, P4, R1)

```
Using the safe-agent-harness skill, scaffold a new agent.
Purpose: <one sentence>
Never do: <list>
Tools it needs: <tool: what it does>
Done means: <what must be true when it finishes>
Write the task contract first (R1). Use the safe_agent_harness library. Tag each
tool with a risk tier, add Pydantic args models, and end with the exit checklist.
```

## 2. Add a tool (P3, P4, P5, R2)

```
Using safe-agent-harness, add a tool named <name> that <does X> via <API/DB>.
Decide its risk tier using the "can it be undone" rule and explain why.
Use a scoped credential from env var <NAME>. Wrap its output as data (P5).
Return a structured result with a status that separates a real failure from an
environment failure (R2). Add one normal and one adversarial eval case for it.
```

## 3. Gate an irreversible action (P4)

```
Using safe-agent-harness P4, make <tool> require human approval.
Implement the approver as <Slack button / web UI confirm / CLI prompt>.
Default to deny on timeout after <N> seconds. Add an idempotency key.
```

## 4. Protect against prompt injection (P5)

```
Using safe-agent-harness P5, harden this agent against prompt injection from
<web pages / uploaded files / emails / RAG results>. Delimit tool output as data,
confirm no content can change tool permissions, and write 5 injection eval cases.
```

## 5. Sandbox code execution (P6)

```
Using safe-agent-harness P6, route all code execution through safe_agent_harness.run_in_sandbox
with Docker. Needed packages: <list>. Network access: <none / allowlist of hosts>.
Show the Dockerfile for the sandbox image.
```

## 6. Set limits and a kill switch (P7)

```
Using safe-agent-harness P7, set Budget and RateLimiter values for this agent.
Expected task: ~<N> steps, ~<N> tokens, <N>s. Users: <N> per minute peak.
Move RateLimiter and SessionMemory to Redis. Show how to test the kill switch.
```

## 7. Validate outputs (P8)

```
Using safe-agent-harness P8, add output validation to Harness.run().
Output format: <schema or description>. Must redact: <PII types / secrets>.
On failure: retry once, then degrade().
```

## 8. Wire observability (P9)

```
Using safe-agent-harness P9, set the Tracer sink with <Langfuse /
LangSmith / OpenTelemetry>. Add alerts for cost spikes, tool failure rate over
<N>%, and approval denials. Keep secrets and raw PII out of traces.
```

## 9. Build the eval suite (P10)

```
Using safe-agent-harness P10, create an eval suite for this agent with
30 cases: 18 normal, 6 edge, 6 adversarial (injection, out-of-scope, budget
exhaustion). Use EvalCase, run_evals, and FakeModel. Add a CI job that
blocks merge below <N>% pass rate.
```

## 10. Review a PR (all)

```
Using safe-agent-harness, review this diff against the P-all review checklist
in references/pointers.md. List blocking issues first, then non-blocking,
each with the file, line, pointer number, and a concrete fix.
```

## 11. Debug an agent run (P9, P1)

```
Using safe-agent-harness P9, here is the trace for run <trace_id>:
<paste JSON events>
Explain what happened step by step, identify the root cause, and propose a
code-level harness rule (not a prompt change) that prevents it.
```

## 12. Audit an existing agent (all)

```
Using safe-agent-harness, audit <path/to/agent>. Score each of the 10 safety
pointers and 7 reliability pointers as done, partial, or missing, with evidence
from the code. Then give a prioritized fix list in the build order from SKILL.md.
```

## 13. Write a task contract (R1)

```
Using safe-agent-harness R1, write the task contract for this agent.
Request as given: <the original ask>
Must not change: <behavior, schema, API>
Produce objective, constraints, acceptance conditions, and delivery. Keep
requirements apart from working hypotheses. List which constraints need to be
enforced in code and where (tool registry, args model, approver).
```

## 14. Make tool results observable (R2)

```
Using safe-agent-harness R2, rework the results of <tool or all tools> in
<path>. Each result is JSON with a status that separates ok, a real failure,
and an environment failure. Create tools return the resource ID. Check tools
keep the exit code and failing output. Store full logs at <location> and
return a short summary with a reference.
```

## 15. Add a task record and memory (R3)

```
Using safe-agent-harness R3, add a durable task record to this agent with
confirmed facts, rejected hypotheses and their evidence, next steps, and
unverified items. Store it at <path / table>. Say which facts are looked up
live by a tool instead of remembered. Give each memory entry a scope, a
source, a date, and an expiry.
```

## 16. Stop honestly (R4)

```
Using safe-agent-harness R4, make this agent end every run in one named
outcome: success, blocked, budget, or stalled. Derive budget and error stops
from the degraded trace event and FailureLog. Add stall detection: stop after
<N> repeated identical tool calls or <N> checks with no change. Feedback after
a failed check must say what passed and what broke.
```

## 17. Make recovery safe (R5)

```
Using safe-agent-harness R5, make <tool> safe to retry and this agent safe to
resume. Pass the idempotency key through to <external system>, or look up
earlier attempts by <stable identifier> before acting. Run with checkpoint=
and show the resume path. Before the next action after a resume, re-check
<branch / version / credentials / acceptance conditions>.
```

## 18. Verify independently (R6)

```
Using safe-agent-harness R6, add a verification step for this agent. The
verifier is a separate Harness with read-only tools. It gets the contract at
<path> and the artifact reference, and returns a verdict per acceptance
condition, evidence references, and what it could not verify. The executor's
tools must not be able to edit <acceptance checks path>. Record the artifact
version the verdict applies to.
```

## 19. Split work across agents (R7)

```
Using safe-agent-harness R7, split <task> across workers only where a named
failure justifies it. For each pair of parallel tasks, list what they read,
what they change, and what must stay still. Define the work package for each
handoff, the merge rule, and how a single failed unit is sent back without
touching the verified ones.
```
