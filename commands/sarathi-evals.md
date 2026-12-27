---
description: Write test cases for an agent, including attacks, and a CI gate that fails below a pass rate. Use before a release or a model change.
argument-hint: "<path to the agent>"
---
What I typed after the command: "$ARGUMENTS"

If those quotes are empty, do not start. Show me the usage block below as it is, then ask me for the path of the agent to write evals for.

Usage: `/sarathi-evals <path to the agent>`

Use it when you are about to release, swap the model, or edit the prompt, and want proof the agent still behaves.

Examples:
- `/sarathi-evals src/agents/support.py`
- `/sarathi-evals agents/`

Otherwise, do this:

Use the sarathi skill, route P10.

Build evals for: $ARGUMENTS

Write 30 EvalCases (18 normal, 6 edge, 6 adversarial covering injection, bad args,
budget exhaustion, and PII), using FakeModel scripts for harness behavior. Call
run_evals(threshold=0.95) and add a CI step that fails below it.
