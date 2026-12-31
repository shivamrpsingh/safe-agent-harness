---
description: Review a change to agent code and say what must be fixed before merging. Use on a pull request or your current diff.
argument-hint: "[pull request, branch, or path; default is the current change]"
context: fork
disallowed-tools: Edit Write NotebookEdit
---
What I typed after the command: "$ARGUMENTS"

If those quotes are empty, use the default and say so in one line.

Usage: `/sarathi-review [pull request, branch, or path; default is the current change]`

Use it when someone, or you, changed an agent or its tools and you want a second look before it merges.

Examples:
- `/sarathi-review`
- `/sarathi-review 42`
- `/sarathi-review src/agents/tools.py`

Use the sarathi skill, P-all section of references/pointers.md.

Review: $ARGUMENTS (or the current diff if empty)

List blocking issues first, then non-blocking. For each: file, line, pointer, concrete fix.
