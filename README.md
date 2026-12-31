# safe-agent-harness

**See what your AI coding agents did, and whether it was proven.**

An agent says "done, all tests pass". This shows what it really did, while it happens: which files it
changed, which checks ran, and whether they passed, ran only in part, or never ran at all.

![A proof card over the live view: the verdict, what was asked, the checks, and the files changed](docs/proof-card.png)

## Start

In a folder where you use Claude Code:

```bash
uvx --from git+https://github.com/shivamrpsingh/safe-agent-harness safe-agent-harness watch
```

That opens the live view in your browser. No key, no account, nothing to set up. It is not on PyPI yet, so the
command names GitHub. With the package installed, the commands are:

```bash
safe-agent-harness watch            # the live view; --term for the terminal
safe-agent-harness proof            # the proof card of the latest task, ready for a pull request
safe-agent-harness watch --demo story   # no coding agent here? Watch a scripted one
```

## What you get

- **A live picture of the work.** A room for each kind of work, and each agent in the room of what it is doing,
  with its model, its files and its commands. [The live view](docs/live-view.md)
- **A proof card for each task.** It tells a full pass from a pass of three tests, and says when a test was
  deleted or skipped on the way. [How it decides](docs/live-view.md#the-proof-card)
- **It only watches.** It cannot start, stop or change your coding agents, and nothing leaves your machine.
- **Counted, not guessed.** The verdict comes from what ran, by fixed rules. No model judges another.

It reads Claude Code today. Codex is next. It cannot tell you that the code is right, only what was checked.

## Building your own agents?

The same package is a Python library that keeps an agent inside its limits, with any model: approval before
anything that cannot be undone, sandboxed code, cost and loop limits, recovery after a crash, tracing and evals.

```python
from safe_agent_harness import Risk, tool

@tool(risk=Risk.IRREVERSIBLE, undo="Deploy the previous build.")
def deploy(version: str):
    """Release one version to every user."""
    return pipeline.release(version)              # runs only after someone, or your policy, said yes

def tests_first(tool, args, view):                # and never before the tests passed
    # `ok` is what run_tests says: let it return ToolResult(status="failed") when a test fails
    passed = any(c["tool"] == "run_tests" and c["ok"] for c in view["calls"])
    return None if tool != "deploy" or passed else "run the tests first"
```

`safe-agent-harness new "invoice helper"` writes a working agent with its tests, and needs no key.

Build an agent once and keep it. Which actions were already done is remembered in the `Harness` object, so a new one for
each request can do the same action twice. See [Production](docs/production.md).

## Read more

| | |
|---|---|
| [The live view](docs/live-view.md) | What the page shows, the proof card, permission alerts, the terminal, what is read and what is not |
| [The library](docs/library.md) | Quick start, the safety and reliability pointers, API, command line, limits |
| [The Sarathi skill](docs/skill.md) | Teaches Claude Code, Cursor, Codex and Copilot to build agents this way |
| [Designing agent systems](docs/architect.md) | 30 design decisions in five pictures, each with its rule and its code |
| [Models](docs/routing.md) | Claude, GPT, Gemini and open models in one ladder |
| [Production](docs/production.md) | Environments, fallbacks, network, upkeep, and the gaps that are yours |
| [With ECC](docs/with-ecc.md) | Watch ECC's plan, test and review steps, and see which really ran |

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changes](CHANGELOG.md) · MIT licensed
