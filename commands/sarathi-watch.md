---
description: Open a live page that shows an agent run step by step. Use to see, debug, or demo what an agent is doing.
argument-hint: "[path to the agent; default plays the built-in demo]"
---
What I typed after the command: "$ARGUMENTS"

If those quotes are empty, use the default and say so in one line.

Usage: `/sarathi-watch [path to the agent; default plays the built-in demo]`

Use it when you want to watch an agent work, or show someone else.

Examples:
- `/sarathi-watch`
- `/sarathi-watch src/agents/support.py`

Use the sarathi skill, route P9.

Watch: $ARGUMENTS

If no agent is named, run `safe-agent-harness watch` and give me the address it prints. It
plays six demo runs and needs no API key.

For an agent in this repo, add a `LiveView` to its tracer, start the agent, and give me the
address:

    view = LiveView()
    print(view.serve())                      # http://127.0.0.1:8765/
    agent = Harness(models, tools, tracer=Tracer(view))

If the agent already sends traces somewhere, keep that and use `Tracer(view.tee(existing_sink))`.
Leave the server on 127.0.0.1: trace events contain tool arguments and results.
