---
description: Open a live page that shows an agent run step by step. Use to see, debug, or demo what an agent is doing.
argument-hint: "[on | off | path to the agent; default plays the built-in demo]"
disable-model-invocation: true
---
What I typed after the command: "$ARGUMENTS"

If those quotes are empty, use the default and say so in one line.

Usage: `/sarathi-watch [on | off | path to the agent; default plays the built-in demo]`

Use it when you want to watch an agent work, or show someone else.

Examples:
- `/sarathi-watch`
- `/sarathi-watch src/agents/support.py`
- `/sarathi-watch on`

Use the sarathi skill, route P9.

Watch: $ARGUMENTS

If I wrote `on` or `off`, that is the project's switch: run `safe-agent-harness live on`
(or `off`), make sure the agent's file calls `live(agent)` once the `Harness` is built, and
tell me the setting in one line. With the switch on, every run shows on the page with its
trace, a check after each tool step, and a check when the work ends.

    from safe_agent_harness import live
    view = live(agent)                       # None when the switch is off
    if view:
        print(view.url)

If I ask for more or less detail, run `safe-agent-harness live --detail lite` (or
`standard`, `full`; `--watch`, `--trace`, `--eval`, and `--checks task model system` set
one thing each) and tell me the settings it prints. `--eval full` costs tokens: say so first.

The page opens on all agents. Click an agent for its runs and tools, and a run for its loop,
turn by turn. "View as" suits it to an operator, a developer, or a product manager.

If no agent is named, run `safe-agent-harness watch` and give me the address it prints. In a
repository where Claude Code is used it shows those sessions: each session and sub-agent as
an agent, each prompt as a run, each file read, edit and command as a step. It reads the
session files in place and saves and sends nothing. Where there are none it plays a
scripted demo, which needs no API key; `--demo story` asks for the demo, and `--demo endings`
for one run of each way a run can end.

If I ask for the terminal, or say the page is too heavy, use `safe-agent-harness watch --term`
(with a trace file to follow an agent). It shows one lane for each run on a shared clock and
needs no browser. Tell me that approving an action is still done on the page or by the approver.

For an agent in this repo, add a `LiveView` to its tracer, start the agent, and give me the
address:

    view = LiveView()
    print(view.serve())                      # http://127.0.0.1:8765/
    agent = Harness(models, tools, tracer=Tracer(view))

If the agent already sends traces somewhere, keep that and use `Tracer(view.tee(existing_sink))`.
Leave the server on 127.0.0.1: trace events contain tool arguments and results.
