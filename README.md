# safe-agent-harness

**Build LLM agents that can't quietly do damage.** A small Python library plus an AI-coding
skill that gives any agent risk-tiered tools, human approval for irreversible actions,
sandboxed code execution, cost and loop limits, prompt-injection signals, PII redaction,
full tracing, and an eval harness.

> Agent = Model + Harness. The model proposes. The harness decides what runs.

![A 55-second tour: the code for a refund tool, then three runs in the live view](docs/demo.gif)

The same tour as a [video file](docs/demo.mp4). It is built by `python docs/make_demo.py`
from the real live view and needs no API key.

It covers three things. **Safety:** the agent cannot take an action it was not allowed to
take. **Reliability:** on long tasks you can see why a result is acceptable, what is
unresolved when a run fails, and where to pick up when it resumes. **Operations:** in
production it knows its environment, says when a backup served a run, keeps its network
closed, and is evaluated and corrected live, with a person approving each correction.

- **Library:** `pip install safe-agent-harness`, works with Claude, GPT, Gemini and open models (`safe-agent-harness[openai]`), Ollama (`safe-agent-harness[ollama]`), or any model
- **Sarathi:** the skill that teaches Claude Code, Cursor, Codex, Copilot, and other AI dev tools to build agents this way. It is a mode you switch on, off, or to a stricter level
- **Setup:** `uvx safe-agent-harness init` wires it into Claude Code, Cursor, or AGENTS.md in one step
- **Start:** `safe-agent-harness new "invoice helper"` writes a working agent and its tests
- **Check:** `safe-agent-harness audit my_agent.py` says what is unsafe or unfinished, with the fix
- **Live view:** `safe-agent-harness watch` shows every agent around the harness, and what each is about to do. Approve actions and corrections on the page
- **Production:** [docs/production.md](docs/production.md): environments, fallbacks, network, live evaluation, upkeep, and the gaps that are still yours
- **Commands:** `/sarathi`, `/sarathi-new`, `/sarathi-tool`, `/sarathi-harden`, `/sarathi-audit`, `/sarathi-review`, `/sarathi-evals`, `/sarathi-trace`, `/sarathi-watch`, `/sarathi-deploy`, `/sarathi-optimize`, `/sarathi-help`

Only dependency: Pydantic. MIT licensed.

---

## Why

Most agent failures aren't model failures. They're harness failures: a tool with admin
credentials, a refund with no approval, generated code on the host, a loop with no cap,
a web page that says "ignore previous instructions". This library puts those controls in
code, where a prompt can't talk its way around them.

## The 10 safety pointers

These keep the agent from doing damage. Each one is enforced by library code.

| # | Pointer | What the library gives you |
|---|---|---|
| 1 | Harness engineering | `Harness` with retries, tool fallbacks, model fallbacks, honest degradation |
| 2 | Narrow scope | `system=` purpose and never-do list; small `ToolRegistry` |
| 3 | Least privilege | Strict Pydantic args per tool, validated before anything runs |
| 4 | Risk tiers | `Risk.READ / WRITE / IRREVERSIBLE`, approvers that fail closed |
| 5 | Input distrust | `untrusted_output=True` wraps content as data and flags injection |
| 6 | Sandboxing | `run_in_sandbox()` in Docker: no network, read-only, capped |
| 7 | Hard limits | `CostBudget` (dollars and GPU-minutes), `RateLimiter`, `AGENT_KILL_SWITCH` |
| 8 | Output validation | `OutputValidator`: schema, PII redaction, secret blocking |
| 9 | Observability | `Tracer` JSON events, `FailureLog` feedback loop |
| 10 | Evals | `EvalCase`, `run_evals(threshold=...)` as a CI gate |

## The 7 reliability pointers

These keep long work correct. An agent can pass its tests and still miss the task, answer
from stale information, or repeat an action that already succeeded after a timeout. The
skill teaches the practice for each, and since 0.3.0 the library backs most of them with
code. Where it has no API yet, the practice lives in your own code, and the table says so.

| # | Pointer | The question it answers | In the library today |
|---|---|---|---|
| R1 | Task contract | What must be true when the agent is done? | Your own file or Pydantic model; acceptance conditions go to `verifier=` |
| R2 | Observable tool results | Did the fix fail, or did the test database never start? | `ToolResult(status=, resource_id=, log_ref=)` |
| R3 | Context, memory, state, history | Where does each kind of information live? | `TaskRecord`, `MemoryStore`, `checkpoint=`, `Tracer` |
| R4 | Evidence loops and honest stops | Why did the run stop, and what is unresolved? | `RunResult.stop_reason`, `.unresolved`, `stall_after=` |
| R5 | Recovery as reconciliation | After a crash, what actually happened? | `checkpoint=`, `resume()`, `reconcile=`, `NotExecuted` |
| R6 | Verification and approval | Who checked the result, and against what? | `verifier=`, `Verdict`, `ApprovalRequest` |
| R7 | Handoffs and targeted returns | How do several agents share work without redoing it? | One `Harness` per worker; no orchestration yet |

## The 5 operations pointers

These keep an agent running once other people depend on it. All of it is off until you set
it, so an existing agent behaves as before.

| # | Pointer | The question it answers | In the library |
|---|---|---|---|
| O1 | Environment awareness | Is this dev, staging, or production, and do the rules know? | `AGENT_ENV`, `Harness(env=)`, `Tool(envs=)`, the production preflight audit |
| O2 | Service health and fallbacks | A model is down. Who answered, and are we still calling it? | `CircuitBreaker`, `RunResult.fallbacks`, `truncated` and `empty_reply` stops, kill switch mid-run |
| O3 | Network boundary | What can the agent reach, and what can reach its controls? | `check_url`, sandbox with no network, live view token and Host check |
| O4 | Live evaluation and corrections | Is the run going well, and who approves a change of course? | `monitor=`, `reviewer=`, `Judge`, `Lessons`, `LiveView(store=)`, `view.approver` |
| O5 | Maintenance | What do last week's runs say to fix first? | `FailureLog`, `safe-agent-harness report`, `process_report` |

Full write-ups, with a checklist and a common mistake for each, are in
[pointers.md](skills/sarathi/references/pointers.md). The deployment guide is
[docs/production.md](docs/production.md).

---

## Quick start (library)

The fastest start is the scaffold. It writes an agent you can run, watch, audit, and test
before you change a line:

```bash
pip install safe-agent-harness
safe-agent-harness new "invoice helper"      # invoice_helper_agent.py and its tests
python invoice_helper_agent.py               # runs with a scripted model, no API key
safe-agent-harness audit invoice_helper_agent.py
```

A tool is a typed function with a docstring. The name, the description, and the argument
checks all come from the function:

```python
from typing import Annotated
from pydantic import Field
from safe_agent_harness import Risk, tool

OrderId = Annotated[str, Field(pattern=r"^[A-Z]\d{1,6}$")]

@tool                                        # a read tool
def lookup_order(order_id: OrderId):
    """Look up an order by ID."""
    return orders.get(order_id)

@tool(risk=Risk.IRREVERSIBLE, undo="Finance can claw it back within 30 days.")
def refund(order_id: OrderId, amount: Annotated[float, Field(gt=0, le=1000)]):
    """Refund an order."""
    return payments.refund(order_id, amount)
```

An irreversible tool needs an idempotency key. The harness adds it to the tool's schema, so
the model knows to send one. The longer form below, with an explicit argument model, works
the same way.

```bash
pip install safe-agent-harness            # core
pip install "safe-agent-harness[anthropic]"  # + Claude adapter
```

```python
from pydantic import BaseModel, Field
from safe_agent_harness import (Harness, ToolRegistry, tool, Risk, Budget,
                                policy_approver, cli_approver, OutputValidator,
                                AnthropicClient)

class RefundArgs(BaseModel):
    order_id: str = Field(pattern=r"^[A-Z]\d{1,6}$")
    amount: float = Field(gt=0, le=1000)
    idempotency_key: str = Field(min_length=8)       # required on irreversible tools

@tool("refund", "Refund an order", RefundArgs, risk=Risk.IRREVERSIBLE)
def refund(a: RefundArgs):
    return payments.refund(a.order_id, a.amount)      # your scoped client

agent = Harness(
    models=[AnthropicClient("claude-sonnet-5"), AnthropicClient("claude-haiku-4-5-20251001")],
    tools=ToolRegistry([refund]),
    system="You handle refunds for damaged orders. Never change prices.",
    approver=policy_approver({"refund": lambda a: a["amount"] <= 50}, escalate=cli_approver),
    output_validator=OutputValidator(),
    budget=lambda: Budget(max_steps=6),
)

print(agent.run(user_id="u1", session_id="s1", task="Order A1 arrived broken, refund it"))
```

**Limits.** `budget=` is the stop for a run that will not end by itself: a model that keeps
calling tools, or a task that costs more than it is worth. Leave it out and a run may take
100 model turns and one hour of its own time, with no cap on tokens or money, so ordinary
work does not reach it. Time spent waiting for a person to approve is not counted. Set it
tighter where a run should be short or cheap, as above. A run stopped at a limit says which
one, keeps the work so far, and reports `stop_reason == "budget"`.

Refunds of $50 or less run automatically. Larger ones ask a human. If anything fails,
the agent says what happened and returns a trace ID instead of inventing a result. A
refund sent twice with the same `idempotency_key` runs once.

For a long task, save progress and get a structured result:

```python
result = agent.run("u1", "s1", task, checkpoint="run.json", structured=True)
print(result.status, result.stop_reason)   # "ok" "completed", or "degraded" "budget", ...
print(result.unresolved)                   # what was denied, unknown, or failed a check

agent.resume("run.json")      # after a crash or restart, continue from the last saved step
```

If the run died while an irreversible tool was in flight, `resume()` does not send it again.
Give the tool a `reconcile=` function that asks the external system whether the action
happened; without one, the outcome is reported as unknown and listed in `unresolved`.

### Watch it live

```bash
safe-agent-harness watch                # your coding agents in this folder; a demo if there are none
safe-agent-harness watch --term         # the same in this terminal: no browser, no server
safe-agent-harness watch --demo story   # a scripted demo, no API key
python examples/live_view.py            # the support agent, step by step
```

#### Your coding agents, with nothing to set up

Run `safe-agent-harness watch` in a repository where you use Claude Code and the view shows
where each agent is and what it is working on, from the session files the tool already
writes. No hook, no wrapper, no key.

- **Each session is an agent**, named by the session's title. A sub-agent, or an agent of a
  workflow, is an agent of its own, under the one that started it.
- **Each prompt you typed is a run**, and its task is that prompt.
- **Each file read, edit, search and command is a step**, named by what it touches:
  "Running Read: auth/login.py", "Running Bash: Run the tests". A command is told by its
  description; its text is shown only when it has none. A command that pushes, publishes,
  deploys or deletes is drawn as one that cannot be undone.
- **Each agent says which model it is on**, taken from the model named on its latest reply:
  on its node in the diagram, on its lane in the timeline, and in the terminal. The diagram
  lists the models in use with how many agents each has and how many of those are working;
  click a model to pick out its agents.
- **A swarm is drawn as a tree.** A sub-agent sits under the agent that started it, in the
  diagram, the timeline and the terminal.
- **A lane says what its agent is doing now**, and how the turn ended: answered,
  interrupted by you, or gone quiet (no new line for 30 minutes).

`--code FOLDER` names another folder. Sessions of worktrees under the folder are included.
On opening it shows the latest three prompts of each session used in the last eight hours,
then follows what is new.

The files stay where they are. Nothing is copied, saved or sent; the page is served to this
machine only. File contents, the model's thinking and what a tool printed are never read
into the view: a failed step says that it failed, not what it printed. What a test, lint or
build command printed is looked at once, on your machine, for whether it says it passed. After a
shell command, git is asked for the names of the repository's files, and those written while the
command ran count as changed; two commands at work at once in one repository both name them. Only
names are asked for, so nothing in that repository's settings is run. A line you ran in
shell mode and its output are not shown. Prompts, the first lines of an agent's closing
answer, file names and commands are shown with
known shapes of secret masked (keys, tokens, passwords, an `Authorization` header, a
password in an address, emails) and then trimmed. The masking is a guess from the shape of
the text, so a secret typed into a prompt in a shape it does not know would be shown.

**Permission prompts, if you want them.** An open prompt is not in the session files, so it looks
like a step still running (a call open for more than 20 seconds says for how long). To be told:

```bash
safe-agent-harness alerts on               # this folder; --everywhere for all of them
safe-agent-harness alerts off
```

This adds two hooks to Claude Code's settings: `.claude/settings.local.json` in the folder, or your
own `~/.claude/settings.json` with `--everywhere`. They run in the background, so they cannot answer
a prompt, change it or hold it up. They write down which session asked, for which tool and when, in
`~/.safe-agent-harness/waiting`, never the command. You still answer where the agent runs. Claude
Code does not say when a prompt was answered, so a long command you allowed counts as waiting until
it ends.

What it cannot show: money is shown as $0 because a subscription does not bill by the token. Only Claude Code is
read. Codex, Gemini CLI and Cursor keep sessions in other formats, and none of them was on
the machine this was built on, so they are not read rather than read wrongly. An agent you
build with `Harness` shows the same way through `tracer=Tracer(view)`, with any model.

![The live view: five layers, from who asks down to the tools of the run in focus](docs/live-view.png)

The page opens with a diagram of the work in five layers, top to bottom:

1. **Who asks.** Where runs come from (your code, an eval suite, this page) and the
   environment they run in.
2. **Harness, or the coding tool.** For agents run by the harness: the harness and its
   guards (limits, approvals, checks, trace). A guard lights up when it has acted, and
   "Approvals" jumps to the question that is waiting. For coding sessions that are only
   watched: the coding tool and one node for each model in use, with how many agents are on
   it and how many of those are working. Click a model to dim the agents that are not on it.
3. **Agents.** A tree. An agent nobody started is on the top row; the agents it started sit
   in one frame under it, those on the same model side by side. Each says what it is doing
   now and which model it is on, with a dot in that model's colour. What does not fit is
   counted in "+N more"; the agent in focus and those at work keep their place.
4. **Loop.** The loop of the run in focus: model, gate, tool, checks, then back to the
   model, with the turn it is on, and the step it is at or waiting at. A coding tool's
   session file records no gate and no checks, so for a watched session the loop is model,
   tool, answer.
5. **Tools.** The tools of that run. A tool it has called is solid and coloured by risk; a
   tool it is allowed to use but has not called is dashed. For a watched session only the
   tools it has used are known, with how often.

Click an agent to bring its loop into focus; click it again, or a step, to open it.

The work is shown moving in its real order and direction. Each event is a few hops along
the links, played one after another: down from who asked, through the harness and the agent,
round the loop to the tool, and back up with the answer. A run that took ten milliseconds
still takes a few seconds to watch. Every link carries an arrowhead, so the direction is
there when nothing moves.

Between events, the run in focus is played again as far as it has got, with hollow dots and
a note beside the diagram ("Replaying the last run of ...", or "... so far" for a run that is
still working or waiting for you), so a replay is not taken for live work.
Only what happened is played: a call stopped at the gate turns back there, and a run that
was stopped never reaches Answer. The 3D scene plays the same hop at the same moment.

"Pause motion" stops everything that moves by itself; so do "Detail: lite" and the system's
reduced-motion setting. A hidden tab, or a diagram scrolled out of sight, plays nothing. One
dot moves at a time, by transform only: a replay measured about 1.5% of one core in the
browser (about 5% with the 3D scene open, which redraws about 19 times a second), and
nothing on the machine that runs your agents.

Under the diagram the page has three levels, and a trail at the top to move between them:

- **All agents.** One card for each agent: its latest runs as a strip of marks, how many
  runs went well, tokens, cost, and how its checks came out. Twenty runs of one agent are
  one card, not twenty agents.
- **One agent.** Its runs as rows you can filter (running, stopped early, waiting for you,
  flagged by a check), and the tools it may use. A tool it is allowed to use but has not
  called has a dashed label, so an irreversible tool is red only once it is used. A run
  started by another agent's tool is shown as called by that agent.
- **One run.** Each turn of the loop as a row that opens into its steps, what the agent
  is about to do, how much of the budget is used, and why it stopped. A failed check links
  to the turn it is about.

"View as" changes what is open first: an operator starts at all agents, a developer at the
latest run with every turn open and the raw events, and a product manager sees outcomes and
cost with the steps closed. "Detail" is lite, standard, or full; lite turns motion off. A
question that waits for a person is shown at every level.

#### Two pictures of the same work

The "3D scene" button opens and closes a card with a picture of one task and everyone at work on
it, drawn by hand on a canvas with no library. Pick the picture you like; the page remembers it.

![The base: one room for each kind of work, agents standing in the room of what they are doing](docs/live-base.png)

- **Base** (the first one shown): a room for each kind of work, and where an agent stands is what it
  is doing. A file is a block that grows when it was changed and gets a tick when a check that
  began after the change passed. A command shows passed, failed, or a grey "?" when it ended
  without saying.
- **Wheel**: one agent on stage with its latest steps around it. See below.

Around the base:

- **What was asked, and how far it has got**: Asked, Finding out, Changing, Checking, Finished.
- **Each agent by name**, with its model and how many tokens are in its context. The size of the
  window is not in the session files, so no percentage is shown. Choose an agent to see its steps.
- **Needs you.** An agent that asks you a question, or waits for an approval, is named in a bar
  and in the tab's title, also while the tab is in the background. "Sound" adds two soft notes for
  that and for a finished task; it is off until you turn it on.
- **Replay this task** plays the task from your prompt on in about a minute, long silences cut.
- **A task is finished when its helpers are.** A lead that ended its turn while sub-agents still
  run is shown as waiting for them.

#### The wheel

![The 3D scene: a lead agent at the front with its latest steps around it, and the agents it started on the rim behind](docs/live-scene.png)

What runs the agents (your coding tool, or the harness) is the hub of a wheel, with who asked
above it. On the rim there is one sphere for each agent.

- **One agent is on stage.** It stands at the front, large, with what it is doing now written
  under it. Its latest steps ride a dial around it, the newest at the right front and the older
  ones round to the left and fading; each new step turns the dial by one place. Its tools stand
  on both sides, those it used first. A filled step went well, needs a look or went wrong; an
  outlined one is routine; a number marks where a turn begins. A call that went well is one
  step, not a call and an answer. The row under the picture has every step.
- **The others stay small and quiet**, with room between them. A solid sphere is at work, a pale
  one has finished, and a thick piece of rim is a step that needs a look or went wrong. A dot
  beside the name is the colour of the agent's model, when more than one is in use. A line joins
  an agent to whoever started it.
- **Turn the wheel, and whoever comes to the front gets the room.** The others move along the
  rim to make it, so spheres do not cover each other. Let go, and the agent nearest the front
  takes the stage. The left and right arrow keys bring the next agent forward.
- **Up to eight agents are shown**: the one on stage, any that waits for a person, the one that
  started it, any that failed in the last ten minutes, those at work, then the newest. An agent keeps its seat when it starts another run. When there are more, the
  picture says so.
- **Under the picture, a timeline: every agent on one clock.** Each agent is a lane, and
  time runs from left to right for all of them alike, so agents that work at the same time
  sit under each other. An agent's runs follow each other on its lane; an agent handed work
  by another sits under it and starts where it was called. The clock is marked at round
  steps back from "now", and a key says what each mark is. **15 s, 1 min, 5 min, 30 min,
  All** set how much time fills the width: a short range spreads live work out step by
  step, a long one shows the whole session. **Earlier** and **Later** move along it, and
  the view stops following; **Back to live** follows again. A lane says what its agent is
  doing now. Click a lane to tell that run.
- **Then the run in focus, as a developer reads it.** A few plain sentences say who
  asked, what it ran, what was flagged or refused, and how it ended. Then its flow, stage by
  stage: Asked, Model, Gate, Tools, Checks, Outcome, each with what happened there and a
  color for how it went. Choose a stage to pick out its steps on the dial and in the row.
  Both are counted from the run's own recorded steps: a tool that was asked for and has not
  run is not counted as a call, a paused tool that was skipped is not a failed call, and a
  run that waits is never told as finished. When a stage is colored for trouble the counts do
  not cover, it says what happened in the event's own words.
- **A run's face says where it is**, and its rim how it stands: at the model, at the gate, in
  a tool, waiting for you, stopped, or answered.
- **Point at anything** for what it is: a run's task, turn, tokens and cost; a tool's risk and
  how often it ran; a step's text. The other agents step back while you do.
- **Click an agent to bring it forward.** It stays in focus, here and in the layer diagram,
  until you click the hub or "Follow the latest work". Click it again, or any step, to open its
  run. Drag to turn and tilt, pinch or use the buttons to zoom.
- **The steps are also a row of buttons** under the picture, grouped by turn, for a keyboard or
  a screen reader. A step and its mark light each other up, and during a replay the row and
  the dial show how far it has played. With the pointer on the picture every step is shown in
  full.

The page opens once with the harness bursting and every part of the diagram flying out from
it to its place, and the scene, which is on from the start except at "Lite" detail, opens the
same way when it first comes into view: the hub bursts and each run flies out to its seat in the
order it started. That takes under a second, holds nothing up, and any press or key ends it. After
that the scene sways a little about the run in focus while something happens, and holds still
under the pointer. It draws on every frame only while a run is at work; a replay, or a run
that only waits for a person, is drawn about 19 times a second. "Pause motion" and the
system's reduced-motion setting stop everything that moves by itself, and nothing is drawn
while the scene is out of view.

Give each agent a name with `Harness(..., name="billing")`. To watch your own agent, pass a
`LiveView` to the tracer:

```python
from safe_agent_harness import LiveView, Tracer

view = LiveView()
print(view.serve())                                  # http://127.0.0.1:8765/
agent = Harness(models, tools, tracer=Tracer(view))
```

Already sending traces somewhere? `Tracer(view.tee(your_sink))` feeds both. For an agent in
another process, write events with `Tracer(FileSink("trace.jsonl"))` and run
`safe-agent-harness watch trace.jsonl`. The server listens on this machine only. Trace
events are redacted (emails, card numbers, keys) before they reach any sink, but they still
contain tool arguments and results, so do not expose the page publicly.

### In a terminal

```bash
safe-agent-harness watch --term                 # your coding agents in this folder, or the demo
safe-agent-harness watch --term trace.jsonl     # an agent in another process
```

```text
✦ Sarathi  6 at work · 0 waiting for approval · 4 ended   coding sessions in shop
  models  haiku-5-5 5 agents, 2 at work · opus-5-6 3 agents, 2 at work · fable-5-2 1 agent, 1 at work · +1 more

  fix tax rounding          fable-5-2   ✓──○──○───✓──○───○───○──○───○✓──✓───✓───────◇  ─ Bash: Look at what the team changed
  └ Map the checkout code   haiku-5-5      ✓○✓✓───●                                    ● completed
  └ Trace the tax roundin…  opus-5-6          ▸✓✓○✓○─────────────────────────────────  ─ Read: cart/tax.py
  └ Write the failing test  sonnet-5-6            ◇✓✓✓◇✓◇────────────────────────────  ─ Edit: tests/test_tax.py
  └ Fix rounding in tax.py  opus-5-6                  ✓◇✓◇───────────────────────────  ─ Edit: cart/tax.py
  └ Run the cart test sui…  haiku-5-5                    ▸✓✓◇✓◇──────────────────────  ─ Bash: Run the cart tests
  └ Review the fix          opus-5-6                         ○✓✓✓○✓✓●                  ● completed
  └ Check the docs mentio…  haiku-5-5                            ✓○✓✓───●              ● completed
  └ Update the changelog    haiku-5-5                               ▸✓✓◇✓✓──●          ● completed
  └ Search for other call…  haiku-5-5                                   ○✓✓✓○✓○──────  ─ Grep: round_tax
                                        ─ -4 min ┬───────── -2 min ┬────── ──── now

  Search for other callers  haiku-5-5 · turn 5 · 22,900 tokens  “Search for other callers”
  Asked fix tax rounding › Model 5 turns › Tools 5 calls (Grep 5) › Outcome not yet

  ▸ start  ✦ model  ○ ◇ ◆ tool: reads, writes, cannot be undone  ✓ went well  ✗ failed or refused  ‖ waits for a person  !
  needs a look  ↻ correction  ⇄ backup  ● answer  ■ stopped  ─ at work

  + - zoom the clock · 0 everything · q quit      showing the last 5 min
```

Each agent is a lane, and time runs from left to right for every lane alike. Agents that work
at the same time sit under each other, an agent's runs follow each other on its lane, and an
agent handed work by another sits under it and starts where it was called. The clock under the
lanes is marked at round steps back from now. `+` and `-` zoom it (15 s, 1 min, 5 min, 15 min,
1 h, everything), `0` shows everything, `q` leaves. A lane that is at work says what it is
doing. Beside each name is the model that agent is on, and the line under the title totals
the models: how many agents each has, and how many of those are at work. When the window is
too short for every lane, the lead agent, the agents at work and then the newest are shown,
and a line says how many are not. A mark is the most serious thing that happened in that slice of
time: a model step, a tool by what it can do, a wait for a person, a failure, a check, a stop.
Under the lanes, the run that most needs a reader is told stage by stage, as in the browser
view. In a small terminal the legend goes first, then the stage line; the lanes stay.

It needs no browser, no server and no dependency. It draws only when an event arrives, and once
a second while a run is at work. The mark itself says how a step went, so it reads without
color; `NO_COLOR` turns color off, and a terminal without UTF-8 gets plain characters. When the
output is not a terminal, or with `--once`, it prints one frame and stops, which suits a log or
a CI job. `--window 120` sets how many seconds the lanes cover (0 for the whole trace).
Approving an action is done in the browser view or by your approver, not here, so a run that
waits is shown as "waiting for approval".

### Approve and correct from the page

```bash
python examples/live_review.py          # stops twice and waits for you; no API key
```

![The live view waiting for approval of a refund, after an edited correction](docs/live-review.png)

```python
view = LiveView(store="runs.jsonl")                  # every event kept, and loaded on restart
agent = Harness(models, tools, tracer=Tracer(view),
                approver=view.approver,              # irreversible actions wait for a click
                monitor=check, reviewer=view.reviewer,   # so does each suggested correction
                lessons=Lessons("lessons.jsonl"))    # approved corrections reach later runs
view.attach(agent)                                   # a task box on the page starts runs
```

The bar at the top adds up every run on the page: runs, running now, stopped early, tokens
used, dollars spent, and how many are waiting for you. Each run shows its own tokens, cost,
steps, and the model that answered. With `FakeModel` those figures are placeholders; with a
real model they are what the provider reported.

`monitor(run)` runs after each tool step and returns a `Verdict`. A failed one with a
`suggestion` shows on the page with Approve, edit, and Reject. Nothing is given to the agent
until someone approves it, and no answer within `decide_timeout` seconds is a no.
`Judge(model, level="result" | "process" | "design")` is a model-backed check you can pass as
`monitor=` or `verifier=`; its cost is charged to the run's budget.

### Choose the model for each step

By default the first model takes every step and the others are backups for when it fails.
With `route=` the harness asks before each step which model should take it:

```python
from safe_agent_harness import AnthropicClient, CostBudget, Harness, RouteMemory, ladder

agent = Harness(
    [AnthropicClient("claude-haiku-5-5"),                   # cheapest first
     AnthropicClient("claude-sonnet-5-6", effort="medium"),
     AnthropicClient("claude-opus-5-6", effort="high")],    # a rung is any model client
    tools,
    route=ladder(memory=RouteMemory("routes.json")),
    monitor=check, verifier=verify, verify_retries=1,       # where "trouble" comes from
    budget=lambda: CostBudget(max_steps=12, max_dollars=2))
```

The rungs need not come from one vendor. The harness keeps one history for every provider,
so a run can start on a local open model, move up to a hosted one, and come back:

```python
[OpenAIClient("your-local-model", base_url="http://127.0.0.1:8000/v1", api_key="unused", price=(0, 0)),
 OpenAIClient("your-gpt-model", responses=True, effort="low", price=(INPUT, OUTPUT)),   # dollars per million tokens
 AnthropicClient("claude-sonnet-5-6", effort="medium")]
```

`OpenAIClient` speaks Chat Completions, which is also what Gemini's compatible endpoint,
OpenRouter, DeepSeek, vLLM, llama.cpp and LM Studio serve; `responses=True` switches it to
OpenAI's Responses API, which their current reasoning models need for tools. What each
vendor needs set is in [docs/routing.md](docs/routing.md#any-model-any-vendor-any-version).

`ladder()` is the default policy:

- **Start cheap.** The run starts on the first model.
- **Scale up on trouble.** It moves up one rung after a failed check, an answer the verifier
  sent back, two calls in a row that were not valid, or the same call giving the same result
  twice.
- **Scale down on cost.** When 80% of the dollar limit is spent it moves down one rung,
  once, and does not move up again in that run. A cheaper model saves money, not steps or
  tokens, so only a dollar limit triggers this.
- **Learn the starting point.** With `RouteMemory`, once the cheap model has mostly failed
  one kind of task (tasks that differ only in numbers or quoted text are one kind), that
  kind starts one rung higher. Every tenth time it tries the cheaper model again, and
  changing a model in the list starts the learning over.

Every move is a `model_routed` event with its reason, a row on the live view, and an entry
in `RunResult.routes`. A route is a plain function, so you can write your own: it gets the
task, the step, the trouble so far, and how much of each limit is used, and returns a rung.
A route that raises changes nothing. The limits of this, and where it goes next, are in
[docs/routing.md](docs/routing.md).

### Try it without an API key

```bash
git clone https://github.com/shivamrpsingh/safe-agent-harness && cd safe-agent-harness
pip install -e ".[dev]"
python examples/support_agent.py        # scripted run, prints every trace event
cd examples && python eval_suite.py     # 6 eval cases incl. attacks, CI-style exit code
pytest -q                               # the full test suite, offline
```

The support agent demonstrates a DB outage falling back to a cache, a planted prompt
injection being flagged, sandboxed arithmetic, an auto-approved refund, and a customer
email redacted from the answer.

Live with Claude: `export ANTHROPIC_API_KEY=...` then
`python examples/support_agent.py --live "Refund order A1, it arrived broken"`.

---

## Sarathi: use it as a skill in your AI coding tool

The skill teaches your assistant to build agents with this library and these rules.
It activates automatically on agent-related work, or you can call it directly.

### One command (recommended)

Run this in the root of the repo where you're building an agent:

```bash
uvx safe-agent-harness init            # asks which tools you use
uvx safe-agent-harness init --all      # Claude Code + Cursor + AGENTS.md
uvx safe-agent-harness init --cursor   # or --claude, --agents
```

Before the PyPI release, install straight from GitHub:
`uvx --from git+https://github.com/shivamrpsingh/safe-agent-harness safe-agent-harness init`

No `uv`? Use `pipx run safe-agent-harness init`, or `pip install safe-agent-harness`
and then `safe-agent-harness init`. Safe to rerun: it won't duplicate entries.

### Guide and slides

- [Applying the skill](docs/applying-the-skill.md) — when to use it, how it applies while you build an agent, and a walkthrough of the support agent
- [Slide deck](slides/safe-agent-harness.pptx) — the same material, with speaker notes on every slide

### Manual install

<details><summary>Claude Code</summary>

```bash
mkdir -p .claude/skills .claude/commands
cp -r skills/sarathi .claude/skills/
cp commands/*.md .claude/commands/
cat adapters/CLAUDE.md.snippet >> CLAUDE.md
```

Call it:
```
/sarathi-new a support agent that looks up orders and issues refunds
/sarathi-tool send_invoice that emails an invoice through SendGrid
/sarathi-audit src/agents/
/sarathi strict
```
Or just ask: "Use the sarathi skill to add a web search tool."
</details>

<details><summary>Cursor</summary>


```bash
mkdir -p .cursor/rules .cursor/commands
cp adapters/cursor-rule.mdc .cursor/rules/sarathi.mdc
cp commands/*.md .cursor/commands/
```
Keep `skills/sarathi/` in the repo root; the rule points there. The rule
auto-attaches when you edit agent or tool files. Type `/` in chat for the commands, or
mention `@sarathi`.
</details>

<details><summary>Codex, GitHub Copilot, Windsurf, Gemini CLI, others</summary>

```bash
cat adapters/AGENTS.md.snippet >> AGENTS.md
# Copilot without AGENTS.md support:
# cat adapters/AGENTS.md.snippet >> .github/copilot-instructions.md
```
Then prompt: "Using sarathi, harden src/agent.py."
</details>

Copy-paste prompts for every task are in `skills/sarathi/references/prompts.md`.

### Sarathi mode

A sarathi is a charioteer: one driver, many horses, every rein in hand. The skill is named
for that. Once invoked it stays on for the session, for agent work only, at one of three
levels.

| Level | Command | What it does |
|---|---|---|
| advise | `/sarathi advise` | Builds what you asked, then lists the harness gaps it saw |
| guard | `/sarathi` | Applies the pointers as it builds and ends with the exit checklist. Default |
| strict | `/sarathi strict` | Guard, and nothing is finished without a contract, a verifier, attack evals, and traces |
| off | `/sarathi off` | Stops applying the skill. "stop sarathi" and "normal mode" also work |

To set a default for a project, ask for it: the level is kept on the first line of a
`.sarathi` file in the repo root. With no file the level is guard.

The same file switches the live working view on or off:

```
safe-agent-harness live on      # or: off, or nothing to see the setting
```

```python
from safe_agent_harness import live
view = live(agent)              # None when the switch is off, so the line can stay
```

Switched on, every run goes to the page and to `runs.jsonl`, each tool step and each
finished run gets a free check (`step_check`, no model call), and corrections wait on the
page for a person. `SARATHI_LIVE=on` or `off` overrides the file for one run. The approver
is not changed for you: pass `approver=view.approver` to approve on the page.

How much is watched, traced, and checked is yours to set, and every setting has a default:

```
safe-agent-harness live --detail lite            # lite, standard (default), or full: sets all three
safe-agent-harness live --eval full --checks task system
```

| Setting | lite | standard | full |
|---|---|---|---|
| `watch`: what the page opens with | no motion, short lists | the default | every check, raw events, the 3D scene |
| `trace`: what each event keeps | no tool arguments, tool results, tool error text, or answers | 300 characters of a result | 2,000 characters of a result |
| `eval`: when a run is checked | once, when it ends | also after each tool step | also a model judge on each step, which costs tokens |

A question that waits for approval shows its arguments at every level, because a person has
to see what they approve. The page's own "Detail" choice is kept in the browser until the
project's `watch` setting changes.

Each check says what it is about: the **task** (was the work done, which includes stopping
early on a budget), the **model** (did it call tools sensibly), or the **system** (did a
tool or a service fail, or was the agent switched off). `--checks`
picks which of them run. A case in `run_evals(make, cases, sink=view)` is shown as a
**release test** on its run, and the environment (`dev`, `staging`, `production`) is the
stage every check is labelled with. Pass `sink=view` or wire the agent to the view, not both.

### Commands

| Command | Does | Pointers |
|---|---|---|
| `/sarathi [advise\|guard\|strict\|off]` | Turns the mode on at a level, or off | all |
| `/sarathi-new <description>` | Scaffolds a complete safe agent plus tests | 1, 2, 4 → all |
| `/sarathi-tool <description>` | Adds a validated, risk-tiered tool plus eval cases | 3, 4, 5 |
| `/sarathi-harden <path>` | Adds injection handling, sandbox, limits, output validation | 5, 6, 7, 8 |
| `/sarathi-audit <path>` | Scores code against P1–P10 and R1–R7 with evidence and a fix list | all |
| `/sarathi-review [diff]` | Blocking and non-blocking findings per the review checklist | all |
| `/sarathi-evals <agent>` | Generates 30 eval cases incl. attacks and a CI gate | 10 |
| `/sarathi-trace <trace>` | Explains a run and proposes a code-level fix | 9, 1 |
| `/sarathi-watch [agent]` | Opens the live view of a run | 9 |
| `/sarathi-help` | Shows the levels, commands, and library switches | |

### How the skill routes a request

```
your prompt or /command
        │
        ▼
adapter (CLAUDE.md / .cursor rule / AGENTS.md) ──► SKILL.md routing table
        │
        ├─► references/pointers.md  (only the matching P# and R# sections)
        ├─► safe_agent_harness API   (classes to use)
        └─► exit checklist           (proof it's done)
```

---

## API reference

| Object | Purpose |
|---|---|
| `Harness(models, tools, *, approver, system, output_validator, budget, rate_limiter, memory, tracer, failures, stall_after, verifier, verify_retries, record, name, env, breaker, monitor, reviewer, max_corrections, lessons, preflight_ignore)` | The agent loop with every control applied |
| `Harness.run(user_id, session_id, task) -> str` | Run one task; never raises, degrades honestly |
| `Harness.run(..., checkpoint=path, structured=True) -> RunResult` | Save progress; return `answer`, `trace_id`, `steps`, `cost`, `gpu_minutes`, `status`, `stop_reason`, `unresolved`, `verified`, `artifact`, `fallbacks`, `corrections`, `env` |
| `Harness.resume(path)` | Continue a checkpointed run. An irreversible call that was in flight is reconciled, not resent |
| `@tool(name, description, ArgsModel, risk=, fallback=, untrusted_output=, dollars=, gpu_minutes=, reconcile=, undo=, envs=)` | Define a tool. `envs=("dev",)` keeps it out of other environments |
| `ToolResult(status, summary, resource_id, log_ref, data)` | A structured tool result; `status` is `ok`, `failed`, or `environment_failure` |
| `NotExecuted` | Raise from a tool when the action definitely did not happen |
| `@tool` or `@tool(risk=...)` on a typed function | The name, description, and argument schema come from the function and its docstring |
| `Risk.READ / WRITE / IRREVERSIBLE` | Action tiers; irreversible needs approval and an `idempotency_key` argument |
| `deny_all`, `allow_all`, `cli_approver`, `policy_approver(rules, escalate)` | Approvers (fail closed) |
| `ApprovalRequest` | Passed to an approver that takes a third argument: task, description, recent steps, undo |
| `Verdict(passed, reasons, artifact, score, suggestion, tokens, dollars)` | What a `verifier(answer, run)` or `monitor(run)` returns |
| `current_env()`, `AGENT_ENV` | `dev`, `staging`, or `production`; anything else is an error |
| `CircuitBreaker(threshold, cooldown)` | Skips a model or tool that keeps failing, then tests it again |
| `route=ladder(start, up_after, down_at, memory)` | Picks the model for each step: up on trouble, down on cost |
| `RouteMemory(path)` | Remembers which model finished each kind of task, for `ladder(memory=)` |
| `check_url(url, allowed_hosts)` | Raises `EgressDenied` unless the host is listed and resolves to a public address |
| `Judge(model, level, rubric)` | A model that scores a run at `result`, `process`, or `design` level |
| `Correction`, `Lessons(path)` | A suggested change of course; approved ones kept for later runs |
| `process_report(trace)` | Counts across traced runs, and what to look at first |
| `run_in_sandbox(code, use_docker=True, ...)` | Isolated code execution |
| `Budget(max_steps, max_tokens, max_seconds, max_dollars, max_gpu_minutes)`, also exported as `CostBudget` | Limits; a breach raises `BudgetExceeded` |
| `RateLimiter(limit, window)` | Requests per user per window |
| `OutputValidator(schema, redact_kinds, block_on, max_chars)` | Output checks |
| `scan_injection(text)`, `redact(text)`, `wrap_tool_output(name, text)` | Guard helpers |
| `Tracer(sink, redact=True)`, `MemorySink`, `FailureLog(path)` | Observability. Events are redacted before they reach the sink |
| `agent.audit(ignore=[...])` → `AuditReport` | What is unsafe (`blocking`) or unfinished (`advice`) in an agent's configuration; `report.ok`, `report.summary()` |
| `LiveView(store=, decide_timeout=).serve()`, `FileSink(path)` | The live page, and a JSONL sink it can follow. `view.approver` and `view.reviewer` put decisions on the page |
| `TaskRecord(path)`, `MemoryStore(root, session_id, transcript_id)` | What a task has learned; tiered long-term memory |
| `EvalCase`, `run_evals(make_harness, cases, threshold)` | Evals; the report has steps, cost, and stop reason per case |
| `draft_cases_from_failures(log_or_path)` | Draft eval cases from a `FailureLog` |
| `AnthropicClient(model)`, `OpenAIClient(model, base_url=, responses=, price=)`, `OllamaClient(model, options=)`, `FakeModel(script)` | Model adapters. `OpenAIClient` covers OpenAI (Chat Completions or Responses) and every server in the same format: Gemini's compatible endpoint, OpenRouter, DeepSeek, vLLM, llama.cpp, LM Studio |

**Other providers:** implement one method.
```python
class MyModel:
    name = "my-model"
    def step(self, system, messages, tools) -> dict:
        return {"text": "...", "tool_calls": [{"id": "...", "name": "...", "input": {...}}],
                "tokens": 123, "raw": None}
```

---

## Command line

| Command | Does |
|---|---|
| `safe-agent-harness new "name"` | Writes `<name>_agent.py` and `test_<name>_agent.py`: a working agent that passes its own audit |
| `safe-agent-harness audit file.py[:name]` | Reports findings against the pointers. Exits 1 on a blocking finding, so it can gate CI. `--ignore ID` accepts a finding; `--env production` checks it as production will |
| `safe-agent-harness selfeval` | Plays 46 scripted runs, with and without problems, and says how many the live view's checks judge correctly. `--min 0.95` fails below a score; `--json` for machines |
| `safe-agent-harness report trace.jsonl` | Counts stops, failures, fallbacks, denials, and corrections across runs, and says what to look at first. `--json` for machines |
| `safe-agent-harness watch [trace.jsonl]` | Opens the live view on your coding agents in this folder, or on a trace file another process is writing. `--code FOLDER` names the folder; `--demo story` or `--demo endings` plays a scripted demo |
| `safe-agent-harness watch --term [...]` | The same as lanes in the terminal; `--once` prints one frame |
| `safe-agent-harness evals-from-failures failures.jsonl` | Drafts eval cases from logged failures |
| `safe-agent-harness init` | Installs the Sarathi skill and commands into a repo |

## Production checklist

The full guide is [docs/production.md](docs/production.md), including the gaps the library
does not close.

- `AGENT_ENV=production` set by the deploy config. The agent then runs its own audit before
  the first run and will not start on a blocking finding.
- `safe-agent-harness audit agent.py --env production` reports no blocking findings, and the advice has been read.
- `breaker=CircuitBreaker()`, and the caller reads `RunResult.fallbacks`.
- Every tool that fetches a URL calls `check_url`, and egress is also limited by the network.
- The live view is behind your own TLS and sign-in if anyone outside the machine opens it.
- `safe-agent-harness report` is read on a schedule.
- `approver` wired to a real human channel (Slack, UI). It denies by default.
- `run_in_sandbox(use_docker=True)`. The subprocess mode is for development only.
- Redis-backed `RateLimiter` and `SessionMemory` when running more than one instance.
- `Tracer(sink=...)` sending to Langfuse, LangSmith, or OpenTelemetry.
- `run_evals(threshold=...)` in CI.

## Limitations

`scan_injection` and `redact` are regex heuristics. They catch common patterns and give
you trace signals; they are not complete defenses. Real protection comes from least
privilege (P3) and approvals (P4): an injected instruction can't do damage if the agent
lacks the permission.

Idempotency keys, session memory, rate limits, and breaker state live in the process. With
more than one instance, read "Gaps that are still yours" in
[docs/production.md](docs/production.md) first.

## Repo layout

```
src/safe_agent_harness/   library (core, guards, sandbox, approvers, models, evals, memory, viz, cli)
docs/                     applying-the-skill.md, production.md, demo.gif, demo.mp4, make_demo.py
slides/                   safe-agent-harness.pptx
skills/sarathi/           SKILL.md + references/ (pointers, prompts)
commands/                 the sarathi-* slash commands for Claude Code and Cursor
adapters/                 CLAUDE.md, Cursor rule, AGENTS.md snippets
examples/                 support_agent.py, eval_suite.py, live_view.py, live_review.py
tests/                    pytest suite
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security reports: see [SECURITY.md](SECURITY.md).

## License

MIT
