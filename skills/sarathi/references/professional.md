# Taking an agent system to production: 39 decisions

Read the section that matches the work. `architect.md` covers how to build; this covers what to
choose, prove, promise and hand over. The numbers follow the skills in the public Claude Certified
Architect (Professional) exam guide, v1.1. This is our own text: it is not endorsed by Anthropic,
and using it certifies nothing. Prices, limits, regions and features change every few months: look
them up on the provider's page, and write down the date.

Work every decision in this order: name the limit that cannot move, drop each option that breaks
it, compare the rest on one number, and say what is still unknown.

## 1. Solution design

**1.1 Model, code or person.** Decide for each step, not for the process. An exact rule: code. Reading
or judgement where a mistake is cheap to undo: the model. Hard to undo, or somebody answers for it by
law or role: the model prepares, a person decides, code carries it out. The person needs the time, the
facts and the right to say no, or the approval is for show. Do not hand over by how hard the task is,
or by how sure the model says it is. `risk=`, `policy_approver`, `before_tool=`.

**1.2 What fails first.** For one stated load, compare demand with limit for each part: tokens a minute,
workers, *reviewers' decisions an hour*, the other system's quota, and the number of instances if state
lives in the process. The lowest headroom fails first, not the most complex part. More instances do not
help a shared quota. Then ask the same about trust: who can write what the model reads?

**1.3 The shape.** Take the first that fits:

| Shape | When | Who picks the next step |
|---|---|---|
| One call, with retrieval or a tool | One pass is enough | Nobody: there is one |
| Workflow | The steps are known before the start | Code |
| Agent | The next step depends on what is found, and the result can be checked | The model, inside bounds |
| Lead and workers | Parts are independent, or need different access | A lead that checks the whole |

A Skill is not a shape. It packages know-how for several teams, and it is instructions, never a control.

**1.4 Several agents.** Each item has one owner. A failed worker is reported as a gap, not smoothed over.
When something is missing, look at how the lead split the work before you blame the worker.
`worker.as_tool`; `audit` also reads the workers' own settings.

**1.5 Value.** Compare cost per *accepted result*: all spending, failed runs and repair time included,
divided by the results people used. The cheapest call is often not the cheapest result.

**1.6 Where it runs.** In this order, because each step removes options: (1) where may prompts, answers,
history and tool data be processed and stored, and by whom; (2) how long are they kept; (3) which models
and features are left; (4) who runs the loop and so owns its state and its night calls; (5) price and
delay. Not keeping data says nothing about where it goes. A bill from your cloud does not mean your cloud
runs it. **The backup model, the judge and the traces have the same boundary as the main model:**
`Harness(model_hosts=[...])` refuses any other address.

## 2. Models, prompts and context

**2.1 Which model.** List the hard limits (delay, cost, quality, boundary), drop models that miss one,
and compare the rest on your own cases by cost per finished task. Try a lower effort on a strong model
before you add a second model. `ladder()`, `route=`.

**2.2 A prompt that misfires.** Find what it leaves unsaid: scope, format, or what to do at the edge. Add
only that. Not a rule for every incident, and not "be careful".

**2.3 Technique.** Wrong form: a schema. Wrong judgement: examples. Wrong reasoning: more thinking or
effort. Too much in one go: a chain. A model that already thinks does not need "think step by step".

**2.4 What fills the context.** Measure before cutting: it is usually tool results, not instructions. Trim
at the tool, and keep exact facts in a record outside the history. `usage` on each `model_step`.

**2.5 Caching.** Order by how often it changes: tools, system, history, newest message. One changed byte
voids everything after it, so no dates or status in the system prompt. `AnthropicClient(cache=True)`;
`cache_hit_rate` in `process_report`.

**2.6 Effort and long sessions.** Set effort for each route from evals. For length, take the lightest that
works: clear old tool results, keep notes in a file, then compact. Size `max_tokens` with thinking in it.

## 3. Integration

**3.1 Least access.** Remove a tool before you restrict it, and restrict it before you warn about it.

**3.2 Whose authority.** Act with the user's rights, not one account that sees every customer. The user's
id comes from your sign-in (`view["user_id"]`), never from the model. A token issued for one service is
not passed on to another. Secrets stay in a vault or the tool, out of prompts, results and logs.

**3.3 Relieve the right limit.** Slow because calls wait for each other: run them together. Slow answers:
stream, lower effort, or a smaller model. Too many tokens a minute: cache. Wrong passages found: better
search. Change one, and measure. `waits` in `process_report` names the slowest part.

**3.4 What you cannot see.** For each failure that went unnoticed, ask which signal would have shown it.
The worst ones return "ok": a backup that serves most runs, an empty search, a retry storm.
Alert on `fallbacks`, `retries`, `bad_requests`, `outcome_unknown`, and the share not completed.

**3.5 Which retrieval.** Small and stable (up to a few hundred pages): put it all in the prompt and cache it.
Changes often, or exact names and codes: search with tools. Large, and asked in other words: an index with
keyword search beside it, then rank again. Nothing found is said, never filled from memory. Test the
search apart from the answer.

**3.6 Which connection.** One agent and one service: a direct call. A sandbox with a shell: the command
line. A service shared by several clients that sign in: MCP. Work that lasts and needs a conversation with
another team's agent: an agent protocol. A function that would do is never an agent.

**3.7 Load now or on demand.** Small or always used: up front. Many tools or long documents, few needed
each time: an index first, details on request. The extra round trip costs time, so measure it.

**3.8 Failures.** Match the control to the failure. A read that timed out: try again, with a growing wait.
A write that timed out: **find out whether it happened**; never just send it again. Down for long: stop
calling, use a backup that can do no more than the original. Our own bad request: fix it, do not retry.
Out of money: a retry will not help. `reconcile=`, `NotExecuted`, `CircuitBreaker`.

## 4. Evaluation

**4.1 What is not tested.** After a failure, ask which kind of check would have caught it: accuracy,
sources, safety, security, cost, delay. Add that kind, not more of the kind you have. `not_measured()`.

**4.2 Cases from the work.** Start with the decision the suite is for and the outcome the business counts.
Take cases from real traffic and real failures, in real proportions, plus the rare ones that hurt.

**4.3 A model as judge.** For what code cannot check. Another model than the agent's, one question each,
reasons before the verdict, "cannot tell" allowed. It favours long answers, the first option and its own
style, so compare it with people first: `judge_agreement`.

**4.4 Comparing two versions.** Same cases, one change, several runs, and the number that counts as better
written down before the first run. Keep cases that tuning never sees. `compare_evals`.

**4.5 Root cause.** In order: tool, retrieval, invention, prompt, model. Stop at the first that failed.
`/sarathi-trace`.

**4.6 Cheaper or faster.** Free gains first: caching, shorter tool results, no wasted steps. Then effort.
Then a smaller model for the easy part. Check quality after each.

**4.7 A new model version.** Pin the name, know the retirement date, compare old and new on your cases,
then move, re-tune, or wait with a date. The table is in `pointers.md`, O5.

## 5. Governance and safety

**5.1 Where a guard sits.** Input: size, type, who is asking. Before an action: rights, rules, approval.
Output: form, private data, claims without a source. A guard that breaks refuses. Say what each one
misses, so nobody counts on it for that.

**5.2 Planted instructions.** Assume that text from outside will ask for something. What protects you is
what the agent can do after reading it: fewer rights, a rule on `view["untrusted"]`, a person for what
cannot be undone. A scanner and a stern prompt only help a little.

**5.3 Which risk first.** How likely, how bad, how many people, how easy to reach. Outside text next to an
action that cannot be undone comes first. Running out of quota or money is a risk too.

**5.4 Where a person decides.** Only at steps that cannot be undone or are reserved for somebody. People
who are asked about everything stop reading. Show what will happen, why, and how to reverse it.

**5.5 Obligations.** Give each one a control, an owner and a proof:

| Obligation | Control | Proof |
|---|---|---|
| Data stays in a region | Named address for every model, backups too | The region in each reply or cloud log |
| Data is not kept | Retention setting, and a list of features used | The setting, exported |
| Customers are kept apart | Stores and tools keyed by the signed-in user | A test with two users |
| Actions can be traced | User, tool and approver in the trace | The trace |

The law itself is a question for a lawyer. Say which rule you assumed.

**5.6 Unfair results.** Find the source first: old or thin data, a prompt that reacts to a name, cases that
leave out a group, or people who trust the machine more for some than for others. Test with pairs that
differ in one detail. Look at the rate for each group: `by_tag()`, `min_by_tag=`.

## 6. People and lifecycle

**6.1 Promises.** For each: can the design keep it, can we measure it, what if not?

| Asked for | Offer |
|---|---|
| "Always right" | A rate on a named test set, and what happens to the rest |
| "Always the same answer" | A fixed form and checked values; store the answer and reuse it |
| "Always available" | Your own part, measured, and how it works when the model is down |
| "In five seconds", with an approval step | Two clocks: the machine's and the person's |

A hundred clean runs do not show 99%: with n runs and no failure, all you know is less than about 3/n.

**6.2 Decision record.** For what is hard to reverse or will be asked about later:

```
Decision:        one sentence. Status, date, owner.
Constraint:      who set it, and is it fixed or a wish?
Options:         each, with why it was not chosen.
What we give up: cost, risk, and what it takes to go back.
Evidence:        measured (runs, test set), documented (link, date), or assumed.
Remaining risk:  what can still go wrong, who accepts it, which control limits it.
Look again when: a date, a number, or an event.
```

Mark every sentence about how the model behaves as measured, documented or assumed. A new decision
replaces the old record; it does not edit it.

**6.3 Handing over.** Ask what would stop the new team at three in the morning. `safe-agent-harness handoff
agent.py` writes what the configuration knows: models, tools and who decides, limits, what happens when
each part is down, each stop reason with a first action. People fill in the rest: owner, who is on call,
approval hours, how to go back, where secrets and traces live, what was promised, what was assumed.

## 7. Teams and tools

**7.1 Sharing it.** Settle what the company fixes and what a team may change. Pin the version. Know what
happens on a machine where it did not load. A rule that must hold is a deny rule or a CI check, not a Skill.

**7.2 Unattended runs.** Unattended means refuse, not ask: allow a short list and refuse the rest. A limit
that matters is a rule, not a sentence in the chat. Pin versions; load only settings you trust.

**7.3 Who owns the code.** A named person who read the change, can explain it, and accepts it. Another
person than its author approves. A model may review as well, and never instead. `safe-agent-harness proof`
collects what a reviewer should see.
