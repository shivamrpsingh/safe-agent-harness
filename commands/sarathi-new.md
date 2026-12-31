---
description: Create a new AI agent with scoped tools, approvals, limits, and offline tests. Use when starting an agent from scratch.
argument-hint: "<what the agent should do>"
---
What I typed after the command: "$ARGUMENTS"

If those quotes are empty, do not start. Show me the usage block below as it is, then ask me for what the agent should do, what it must never do, and which tools it needs.

Usage: `/sarathi-new <what the agent should do>`

Use it when you are starting a new agent and want it safe from the first commit.

Examples:
- `/sarathi-new a support agent that looks up orders and issues refunds`
- `/sarathi-new an agent that triages GitHub issues and labels them`

Otherwise, do this:

Use the sarathi skill.

Scaffold a new agent for: $ARGUMENTS

First, one check: if every step is already known, an agent is the wrong shape. Say so, and offer plain
code with one model call where judgement is needed. Go on with an agent if I still want one.

Start by running `safe-agent-harness new "<name>"` to write a working agent and its tests, then
replace its sample tools and contract. Follow the SKILL.md build order. Ask me for the purpose, never-do list, and tools
if they aren't given, and up to three more questions where the answer would change the design:
what happens when a tool is down, which facts go stale, who approves. If any tool is irreversible,
show me the contract and the tool list and wait for a yes before writing code. Use @tool with strict Pydantic args and a risk tier on each tool,
a policy_approver for irreversible tools, Budget limits, OutputValidator, and a
FakeModel-based test. End with the exit checklist.
