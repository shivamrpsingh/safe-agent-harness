# The live view

What your coding agents, or agents you built with the library, are doing and what was proven.

## Start it

```bash
safe-agent-harness watch                # your coding agents in this folder; a demo if there are none
safe-agent-harness watch --term         # the same in this terminal: no browser, no server
safe-agent-harness watch --demo story   # a scripted demo, no API key
python examples/live_view.py            # the support agent, step by step
```

## Your coding agents, with nothing to set up

Run `safe-agent-harness watch` in a repository where you use Claude Code and the view shows
where each agent is and what it is working on, from the session files the tool already
writes. No hook, no wrapper, no key.

The view only watches. It has no way to start, stop, answer or change a coding agent, and nothing it reads
leaves your machine. (Agents you build with the library are different: there the page can approve, because you
connect it for that.) No website can show the page inside its own; VS Code can.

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

![The live view: five layers, from who asks down to the tools of the run in focus](live-view.png)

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

## The proof card

"Proof card" on the page, or this in a terminal, answers one question about a task: was it checked?

```bash
safe-agent-harness proof               # the latest task in this folder
safe-agent-harness proof --back 1      # the one before it
```

![A proof card: the verdict, what was asked, the checks, what is still open and the files changed](proof-card.png)

It is Markdown, ready for a pull request. Read it before you paste it: it holds the first 200 characters of
what you asked. The verdict is counted by rules, with no model and no key, and green is the hardest one to get:

| Verdict | When |
|---|---|
| Checks passed, or Tests passed | Every test command passed, ran all its tests, began after the last change, and ran in a folder that holds every changed file. "Checks" when each lint and type check passed too |
| Only part of the tests passed | The command named a file, a folder, a package or a filter (`-k`, `-t`, `--lf`, `-run`, `test:unit`) |
| Passed, but the tests were changed | A test was removed or renamed, a skip was added, there are fewer assertions, or the settings that say which tests run were changed (a script in `package.json`, a `Makefile`, `addopts`) |
| Passed, but not for every changed file | The tests of `api/` passed and a file in `web/` changed |
| Changed since the tests passed | A file was changed, by the agent or by git, after the last pass began |
| Checked, but no tests were seen | Only a lint, type check or build passed |
| Passed, but maybe not all the tests | Everything that ran passed, but the command had an option or a variable that this does not know, such as `make test FILE=...` |
| Checks failed | The last run of a check failed. A part that passes later takes back only its own failure. A full `npm test` settles an earlier `jest cart`, and a full `pytest` settles one in a folder below it |
| Tests passed, but a lint check did not | ESLint, Ruff, Flake8, Pylint, Biome or a script named `lint` failed. A failed type check or build is "Checks failed" |
| Result not shown, or Not every result was shown | A check ran, and neither its exit nor its words said how it went: `pytest > log; echo done` |
| Passed, but something else is still open | The tests passed and the turn died after it (a usage limit, an API error), or an action was left unresolved |
| No check was seen | Files changed and no known check ran |

It also says when the agent's answer claims that checks passed and none was seen passing in that task. When it
is not sure, it says so: expect some honest "not shown" for commands that hide their result behind `| tail` or `;`.
Behind `| tail` a total counts only when no line beside it speaks of trouble. Skipped tests are told beside the pass.

Commands it knows: pytest, unittest, tox, nox, Django's `manage.py test`, Jest, Vitest, Mocha, AVA, `node --test`,
Playwright, Cypress, `test` scripts of npm, pnpm, yarn, bun, turbo, nx and lerna, `react-scripts test`, Go, Cargo,
.NET, Maven (`test`, `verify`, `package`, `install`), Gradle, Swift, Deno, Mix, make, just and rake targets named
`test`, RSpec, `rails test`, PHPUnit, `artisan test`, CTest and Flutter, also inside `docker compose exec`. A
script of your own (`./scripts/run-tests.sh`) is not counted, and the card says so.

A check in a temporary folder (`/tmp`, `$TMPDIR`, a folder made with `mktemp`) is about a copy, so it is not counted.

What it does not know: whether the code is right, or whether the tests are good. An assertion made easier
(`== 5` to `> 0`) is not noticed. A test tool it does not know, or one that is called through an MCP server, is
not counted. Checks that ran in an earlier task, or on GitHub, are not in this task's card. Files that a shell
command changed in another repository than the session's own are seen only while the view is open.

## Two pictures of the same work

The "3D scene" button opens and closes a card with a picture of one task and everyone at work on
it, drawn by hand on a canvas with no library. Pick the picture you like; the page remembers it.

![The base: one room for each kind of work, agents standing in the room of what they are doing](live-base.png)

- **Base** (the first one shown): a room for each kind of work, and where an agent stands is what it
  is doing. A room with several agents in it grows. Nothing moves that did not happen:
  - A paper flies from the agent that hands out work to the one that gets it, and back with the report.
  - Each changed file is a box on the bench. When a check runs, the boxes ride through the scanner.
    They reach the shelf behind it only if the check passed and began after the change. They go back
    to the bench if it failed, or when the file is changed again. Point at a box to see which file it is.
  - The lamp on the scanner is green only when the [proof card](#the-proof-card) is. Amber is a pass that
    says less than it seems, red a failure, and a grey "?" a check that ended without saying. The
    "Proof card" button says the same in words. During a replay the lamp goes by the page's own count
    until the end, because the card knows the whole task.
  - With less motion asked for in your system settings, or motion paused, the same picture stands still.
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

### The wheel

![The 3D scene: a lead agent at the front with its latest steps around it, and the agents it started on the rim behind](live-scene.png)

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

## In a terminal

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

## Approve and correct from the page

```bash
python examples/live_review.py          # stops twice and waits for you; no API key
```

![The live view waiting for approval of a refund, after an edited correction](live-review.png)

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
