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

Explain the run step by step using the event names in P9, find the root cause, and
propose a harness rule in code (not a prompt change) plus an EvalCase that reproduces it.
