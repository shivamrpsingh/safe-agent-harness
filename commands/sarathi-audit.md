---
description: Score an agent's code against all 22 pointers and list what to fix first. Use to find out where an agent stands.
argument-hint: "<path to the agent code>"
context: fork
disallowed-tools: Edit Write NotebookEdit
---
What I typed after the command: "$ARGUMENTS"

If those quotes are empty, do not start. Show me the usage block below as it is, then ask me for the path of the agent code to audit.

Usage: `/sarathi-audit <path to the agent code>`

Use it when you inherited an agent, or want a report card before deciding what to work on. It changes nothing.

Examples:
- `/sarathi-audit src/agents/`
- `/sarathi-audit agents/support_agent.py`

Otherwise, do this:

Use the sarathi skill, all routes.

Audit: $ARGUMENTS

First run `safe-agent-harness audit <path>` and use its findings as evidence. It reads the
configuration only, so also read the tool functions. Then score each pointer P1–P10, R1–R7, and O1–O5 as done, partial, or missing with file and line evidence.
Then give a prioritized fix list in SKILL.md build order.
