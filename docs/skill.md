# Sarathi: use it as a skill in your AI coding tool

The skill teaches your assistant to build agents with this library and these rules.
It activates automatically on agent-related work, or you can call it directly.

## One command (recommended)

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

## Guide and slides

- [Applying the skill](applying-the-skill.md) — when to use it, how it applies while you build an agent, and a walkthrough of the support agent
- [Slide deck](../slides/safe-agent-harness.pptx) — the same material, with speaker notes on every slide

## Manual install

<details><summary>Claude Code</summary>

```bash
mkdir -p .claude/skills .claude/commands .claude/rules
cp -r skills/sarathi .claude/skills/
cp commands/*.md .claude/commands/
cp adapters/claude-rule.md .claude/rules/sarathi.md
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
mkdir -p .agents/skills .cursor/rules .cursor/commands
cp -r skills/sarathi .agents/skills/
cp adapters/cursor-rule.mdc .cursor/rules/sarathi.mdc
cp commands/*.md .cursor/commands/
```
The rule points at `.agents/skills/sarathi/`. The rule
auto-attaches when you edit agent or tool files. Type `/` in chat for the commands, or
mention `@sarathi`.
</details>

<details><summary>Codex, GitHub Copilot, Windsurf, Gemini CLI, others</summary>

```bash
mkdir -p .agents/skills && cp -r skills/sarathi .agents/skills/
cat adapters/AGENTS.md.snippet >> AGENTS.md
# Copilot without AGENTS.md support:
# cat adapters/AGENTS.md.snippet >> .github/copilot-instructions.md
```
Then prompt: "Using sarathi, harden src/agent.py."
</details>

Copy-paste prompts for every task are in `skills/sarathi/references/prompts.md`.

## Sarathi mode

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

## Commands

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

## How the skill routes a request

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
