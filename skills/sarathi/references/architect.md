# Designing agent systems: 30 decisions

Read the section that matches the work. Each entry says what to do, when not to, and what holds
it in code. The numbers follow the task statements of the public Claude Certified Architect
(Foundations) exam guide, v1.2. This is our own text: it is not endorsed by Anthropic, and using
it certifies nothing. Rules marked *Claude* are for Claude only; the rest hold for any model.

Three habits run through all of it. What must always hold goes in code, not in a prompt. What was
not finished, not found or not allowed is said, never smoothed over. The smallest fix that removes
the cause comes before a new component.

## 1. Agents and orchestration

**1.1 The loop.** Continue while the reply asks for tools; stop when it ends its turn. Decide from
the stop signal, never from the text ("done" in prose means nothing) and never from a fixed number
of turns, which is only a safety net. Run every tool call of a reply, and return every result in
one message, each under its call's id, failures included. A reply that was cut off, paused or
refused is not an answer: do not run half a tool call. `Harness` does this; read `stop_reason`.

**1.2 Lead and workers.** One lead splits the work, hands it out, checks the merged result against
the full scope, and sends back only the gaps. Write the scope list first and give each item one
owner: a split that is too narrow is the usual cause of missing coverage, not a weak worker. Send
a simple question to one worker or none. Workers report to the lead, not to each other.
`worker.as_tool(name, description)` brings failure, open points and cost back to the lead.

**1.3 Context for a worker.** A fresh worker knows only what its prompt says. Give the goal, the
quality bar, the scope, what earlier workers found (as data with sources, not a retelling), and the
shape of the reply. State goals, not steps. Independent workers start together: several calls in
one reply. *Claude:* the lead needs the `Agent` tool (older name `Task`).

**1.4 Order and handoff.** If B may never run before A, a prompt is not enough: block B in code
until A's result is on record (`before_tool=`). A prompt is enough for a preference. Split a
request with several concerns, work them on shared facts, answer once. A handoff to a person stands
alone: what was asked, what is confirmed and by what, likely cause, what was tried, the
recommended next step, what is unknown. They will not have the conversation.

**1.5 Hooks.** Before a call: refuse what policy forbids and name the allowed route. After a call:
turn dates, codes and units from different tools into one form before the model reads them.
`before_tool=` fails closed; `after_tool=` keeps the original if it breaks. Match every route to
an action: a rule on the git tool does not cover the shell. *Claude Code:* a hook blocks with exit
code 2 or a deny decision; other failures let the call through unless it is set to block.

**1.6 Splitting work.** Same steps every time: a fixed chain in code. The next step depends on what
is found: map first, rank, act, plan again. A large review: one pass per file, then one pass over
how the files fit. A bigger model or window does not repair divided attention.

**1.7 Sessions.** Earlier context still true: resume. A few files changed: resume and name them
(`resume(path, note=...)`). Much changed, or old tool results are stale: start fresh with a short
written summary. Two approaches from one point: fork (`fork_to=`), each in its own worktree, since
a fork copies the conversation and not the files.

## 2. Tools and MCP

**2.1 Descriptions.** The description is how the model chooses. Say what the tool does, what goes
in with an example, what comes out, and when to use its neighbour instead. Two tools confused:
rewrite both descriptions, rename them, or split one that does several jobs, before adding
examples, a router or a classifier. Look for words in the system prompt that pull towards the wrong
tool. `audit` names thin and look-alike descriptions.

**2.2 Errors.** Return a failure as a failure (`isError` in MCP) with its kind (transient,
validation, business rule, permission), whether the same call could work later, what was tried, and
a sentence for a person. A search that worked and found nothing is a success with an empty list.
Retry transient errors inside the tool; send the rest up. `ToolResult(status=, category=,
retryable=)`.

**2.3 Who gets which tool.** Give an agent the four or five tools of its role. If it often needs
one small thing from another role, add a narrow tool for that one thing. Replace a general tool
with a bounded one (`load_document` that checks its URL, not `fetch_url`). To make a step happen
first, call it in your code, or offer only that tool. `tool_choice`: `auto` may answer in text;
`any` guarantees a call and lets the model pick the tool; a named tool guarantees that one. Asking
for a call in the prompt guarantees nothing. *Claude:* models from the 5.5 generation on reject
`any` and named with a 400, so there use a schema on the answer; on earlier ones they are right.

**2.4 MCP servers.** Shared with the team: `.mcp.json` in the repository, with secrets as
`${NAME}`. Personal or a trial: user or local scope. Use an existing server for a common service
and build one for what is yours. Offer catalogs, such as a schema or a list of issues, as resources,
so the model need not explore with calls. If the model prefers a built-in tool, the MCP tool's
description is too weak. Wrap only the tools you need, give each a risk tier, and treat what they
return as untrusted: `examples/mcp_tools.py`.

**2.5 Built-in tools.** Search file contents to find uses; match paths to find files; then read
only the hits and follow imports. For callers behind a wrapper, list its exported names and search
each. An edit whose text is not unique: use a longer piece of text; replace all if every match
should change; otherwise read and rewrite the file. An empty search is not proof: ignored files and
re-exports hide.

## 3. Configuring the coding tool

**3.1 Instruction files.** Team rules live in the repository (`CLAUDE.md` or `AGENTS.md`), personal
taste in the home folder. "It works for me but not for my teammate" means the rule is in someone's
home folder. Keep the root file short, import or split by topic, and put a folder's rules in that
folder. Check what loaded (`/memory`) before rewriting a rule. A rule that must never be broken
belongs in a deny rule, hook or CI check.

**3.2 Commands and skills.** For the team: `.claude/commands/` or `.claude/skills/`; for you: the
same under `~`. A skill is for a procedure used sometimes; an instruction file is for what is always
true. `context: fork` keeps long output out of the conversation. `argument-hint` asks for what is
missing. `allowed-tools` approves tools in advance and does not remove the others; to remove them,
use `disallowed-tools`. A personal variant needs its own name.

**3.3 Rules by path.** Conventions for a kind of file spread over many folders: `.claude/rules/`
with `paths:` globs, for example `**/*.test.ts`. For one folder, a file in that folder. Test that
the glob matches what you mean, and nothing else.

**3.4 Plan or go.** Plan first when two or more hold: several sound designs, a public interface or
schema changes, many files, costly to undo. Otherwise go. Known to be complex means plan now, not
"if it gets hard". Explore in a subagent when the search output would fill the conversation.

**3.5 Refining.** Prose read two ways: give two or three input and output pairs. Behaviour: write
the tests first and send back the exact failure. Unfamiliar area: let the agent interview you
before it builds. Problems that affect each other go in one message; independent ones, one by one.

**3.6 CI.** *Claude Code:* `-p` for no prompts, `--output-format json` with `--json-schema` for
machine-readable findings. Review in a session that did not write the code. On a new push, give it
the earlier findings and ask only for new or still open ones. Give a test writer the existing
tests. No output, a hit limit or a wrong shape fails the check: `examples/ci/`.

## 4. Prompts and output

**4.1 Criteria.** Name what to report, what to leave out, and what each severity means with an
example. "Be conservative" and "only high confidence" define nothing. If one category is mostly
false alarms, switch it off while you fix it, because it costs trust in the others.

**4.2 Examples.** Use two to five for the cases it gets wrong, with a line on why this answer and
not the other, and one near miss that is fine. Vary their shape. Examples settle judgement; a
schema settles form.

**4.3 Structured output.** Use a tool schema or the provider's structured output, not "reply in
JSON". A schema stops malformed output, not wrong values. A fact the source may lack is nullable,
or the model will invent it. Closed lists get `other` with a detail field, and `unclear`. Several
document types: one tool per type and `tool_choice` `any` where the model takes it. A schema does
not settle how a value is written: give the rule for each source style in the prompt (every date as
YYYY-MM-DD, day first in these sources).

**4.4 Checking and retrying.** Send back the source, the failed output and the exact error. That
fixes form and arithmetic. It cannot supply a fact the source does not have: stop, and report it
missing (`Verdict(fixable=False)`). Ask for the parts as well as the total, and a flag when the
source disagrees with itself. Record which pattern raised each finding, so dismissals teach you.

**4.5 Batches.** Half the price, no promise before 24 hours, and your own tools cannot run in the
middle of a request. Good for overnight reports, wrong for anything a person waits on. Match
results by `custom_id`, never by position. Resend only what failed, split if it was too long. Try
the prompt on a sample first. A document can wait one whole gap before it is sent, so the longest
gap is the deadline minus 24 hours minus handling: 30 hours with 2 for handling leaves 4.

**4.6 Second reviewer.** The session that made the work defends it. Review in a new one that sees
the work and the criteria, not the reasoning. Large change: per file, then across files, then
verify each finding. Do not require several passes to agree: that hides what only one saw.

## 5. Context and reliability

**5.1 What stays in context.** Cut tool output to the fields that matter, at the tool. Keep exact
values (names, numbers, dates, versions) in a record outside the history (`TaskRecord`), because
summaries blur them. Put key findings first and use headings: the middle of a long input is read
least. Send the full history on every call to a stateless API.

**5.2 When to ask a person.** They ask for one: at once. Policy is silent or an exception is
needed: ask. No progress: ask. Two matches: ask for another identifier, never guess. Not because
the person sounds upset or the model feels unsure. Write the criteria with borderline examples.

**5.3 Errors between agents.** A worker retries what is transient, then reports the kind of
failure, what it tried, what it has, and what else might work. The lead goes on with the rest and
marks the gap. Two mistakes: an empty result that hides a failure, and one failure that ends all.

**5.4 Large codebases.** Long sessions start to answer from general patterns instead of your code.
Give side questions to workers that return a summary, write findings to a file, summarize one phase
before starting the next, and compact when output has piled up. Save each worker's state with a list
of what is done, so a restart continues.

**5.5 Human review.** One overall rate hides a bad segment: measure by type and field
(`by_tag()`, `min_by_tag=`) before reducing review. Ask for confidence per field, and set the
threshold from labelled data. Keep sampling what passes, the same number from each kind
(`stratified_sample`).

**5.6 Sources.** Each claim carries where it came from, a short quote and a date, and keeps them
through every summary. Two good sources that disagree: report both with their dates; do not pick or
average. It may be a change over time. Separate what is agreed from what is contested, and list what
could not be read.

## Before you answer a design question

1. What exactly fails, and what is its cause? Fix that, not the symptom next to it.
2. Must it always hold? Then code. Is it judgement? Then criteria and examples.
3. Is there a smaller fix: a description, a scope, a file location? Take it first.
4. Which part is still unknown, and where will the reader see that?
