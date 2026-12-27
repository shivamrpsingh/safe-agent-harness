---
description: Make an existing agent safer by adding injection handling, a sandbox, limits, and output checks. Use before an agent goes live.
argument-hint: "<path to the agent>"
---
What I typed after the command: "$ARGUMENTS"

If those quotes are empty, do not start. Show me the usage block below as it is, then ask me for the path of the agent to harden.

Usage: `/sarathi-harden <path to the agent>`

Use it when an agent already works and you want it safe before real users or real data touch it.

Examples:
- `/sarathi-harden src/agents/support.py`
- `/sarathi-harden agents/`

Otherwise, do this:

Use the sarathi skill, routes P5, P6, P7, P8.

Harden: $ARGUMENTS

Mark external-content tools untrusted, move code execution into run_in_sandbox with Docker,
set Budget and RateLimiter values, and add an OutputValidator. Show a diff and end with the
exit checklist.
