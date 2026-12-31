---
description: Explain what an agent did in one run, find the root cause, and propose a fix in code. Use when a run went wrong.
argument-hint: "<trace id, trace file, or pasted events>"
---
What I typed after the command: "$ARGUMENTS"

If those quotes are empty, do not start. Show me the usage block below as it is, then ask me for a trace ID, a trace file, or the pasted trace events.

Usage: `/sarathi-trace <trace id, trace file, or pasted events>`

Use it when a run did something unexpected and you want to know why.

Examples:
- `/sarathi-trace 9f2c41aa07be`
- `/sarathi-trace trace.jsonl`

Otherwise, do this:

Use the sarathi skill, routes P9 and P1.

Trace or trace_id: $ARGUMENTS

Explain the run step by step using the event names in P9. Then find the root cause: ask these
in order and stop at the first yes.

1. Did a tool fail or report an error? Tool or subagent: repair it, give it a fallback, or stop honestly.
2. Is the needed fact missing from every tool result? Retrieval: the query, index, filter, or source.
3. Is the fact there, and the answer says something else? Invented, or lost in a long context: ask
   for a quote behind each claim, shorten the context, add a verifier.
4. Was the instruction missing, vague, or in conflict with another? The prompt: change it, and
   compare old and new on the eval cases.
5. Is all of that right, and does a stronger model pass the same case several times? The model: route it.

If `config` differs from an earlier good run, the agent was changed in between: look there first.
Fix the layer that failed. A rule that must always hold belongs in code, not in the prompt. Add an
EvalCase that reproduces the failure. Say what the trace cannot show, such as text that was cut off.
