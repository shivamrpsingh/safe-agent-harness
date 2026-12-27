---
description: Add one tool to an agent, with a strict argument schema, a risk tier, and test cases. Use when the agent needs a new action.
argument-hint: "<tool name and what it does>"
---
What I typed after the command: "$ARGUMENTS"

If those quotes are empty, do not start. Show me the usage block below as it is, then ask me for the tool's name, what it does, and which API or database it calls.

Usage: `/sarathi-tool <tool name and what it does>`

Use it when an existing agent needs to do something new, such as send an email or query a database.

Examples:
- `/sarathi-tool send_invoice that emails an invoice through SendGrid`
- `/sarathi-tool search_docs that reads our internal wiki`

Otherwise, do this:

Use the sarathi skill, routes P3, P4, P5.

Add this tool: $ARGUMENTS

Decide the risk tier with the "can it be undone without contacting anyone" rule and say why.
Constrain every argument in the Pydantic model. Set untrusted_output=True if it returns
external content. Add one normal and one adversarial EvalCase. End with the exit checklist.
