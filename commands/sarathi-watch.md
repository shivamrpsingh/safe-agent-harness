---
description: Open the live view and watch an agent run step by step
---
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
