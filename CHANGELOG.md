# Changelog

## 0.7.0

The harness picks the model for each step, and a run can use any vendor's models: Claude, GPT, Gemini and open models, in one ladder. See [docs/routing.md](docs/routing.md).

Your coding agents, live, with nothing to set up:

- **`safe-agent-harness watch` in a repository shows the coding agents at work there.** It reads the session files Claude Code already writes: each session and sub-agent is an agent, each prompt you typed is a run with that prompt as its task, and each file read, edit, search and command is a step that names what it touches. A lane says what its agent is doing now. `--code FOLDER` names another folder; `--term` shows it in the terminal. The files are read in place and nothing is saved or sent. File contents, thinking and what a tool printed are never read into the view; prompts, file names and commands are shown with known shapes of secret masked, and a command that has a description is told by that. Only Claude Code is read: no other tool's sessions were on hand to check a reader against.
- **Which model each agent is on, and who started whom.** Every agent names its model: on its node in the diagram, on its lane in the timeline, and in the terminal. For watched coding sessions the diagram's second layer is the coding tool and one node for each model in use, with how many agents are on it and how many of those are working; click a model to dim the agents that are not on it. A swarm is a tree: the agents an agent started sit in one frame under it, those on the same model side by side, each saying what it is doing now. A session file records no gate and no checks, so a watched run's loop is model, tool, answer, and its tools say only how often they were used.
- **The terminal view totals the models** under its title, shows the model beside each lane, lists the tools a run used ("5 calls (Grep 5)"), and when the window is too short keeps the lead agent and the agents at work in view and says how many lanes are not shown. Names from a trace can no longer colour the terminal or break a line.
- Two sessions with the same name are told apart ("… 2") instead of being merged into one agent; a notice the coding tool writes itself is no longer taken for the model; a sub-agent is shown on its session's branch.
- **The demo is one change to a codebase**, from plan to release: a planner hands the fix to a coder, who asks a tester; a reviewer, a writer and a releaser work beside them. Nothing in it is made to fail. The older set, one run for each way a run can end, is `watch --demo endings`.

Found by running a real project's evals through the live view:

- **An untrusted tool's error was not marked as untrusted.** An exception can quote the page or file it came from, and its text went to the model as it was. It is now scanned and wrapped like the tool's output.
- **A stopped run's answer showed wrapper markup.** "Completed so far" listed pieces of `<tool_output ...>` and of untrusted text. It now says the tool finished.
- **The live view contradicted the tool.** It said "cannot be undone" above the tool's own undo note. With an `undo=` it now says the call needs a person's approval, and how to reverse it.

Closing gaps against the public Claude Certified Architect exam guide:

- **A reply that is not whole is never taken for the answer.** Besides an output limit, a run now ends as `truncated` when the context window filled, the provider paused or timed out, or the reply never matched its schema. Open models through Ollama say when they were cut off; before, half an answer from one passed as finished.
- **Refused access is reported, not hidden.** A `PermissionError` or an HTTP 401 or 403 no longer switches to the fallback tool, which could answer from older data and end the run as ok. The model is told the access is missing and that repeating the call will not help.
- **Failures say what kind they are.** `ToolResult` takes an optional `category` (transient, validation, business, permission) and `retryable`, and a failed call is marked `is_error` for the model.
- **[Designing agent systems](docs/architect.md)**: 30 design decisions in five pictures, a guide the skill reads when the work calls for it, and three examples about coding work: a small coding agent, a review team, and MCP tools.
- **A rule can hold an order between tools.** `before_tool=` sees every finished call and can refuse the next one with a reason, for example no deploy before the tests passed. A rule that breaks refuses. `after_tool=` puts results from different tools into one form before the model reads them. It can mark a result as failed, never a failure as a success.
- **Agents that work for another agent:** `agent.as_tool(name, description)`. A worker's failure and its open points reach the lead's `unresolved`, and what it spends counts towards the lead's limits. Visible change: this also holds for a harness you call inside a tool today, and `RunResult.cost` now includes it.
- **Failures stay visible at the end.** A tool whose last call failed is listed in `unresolved`, even when the answer sounds complete.
- **`resume(note=, fork_to=)`** tells a stopped or finished run what changed, or starts a second approach from the same point.
- **An answer in the wrong format is sent back** with the exact error while `verify_retries` allows it. A leaked key never is. `Verdict(fixable=False)` stops retries that cannot help.
- **An argument a typed function does not have is refused.** Before, a misspelled one was dropped in silence and the call ran without it.
- **A judge reads what the tools returned**, not the first 60 characters. An approver can say why not by returning text. A recorded fact can hold its source and date.
- **Evals by kind:** `EvalReport.by_tag()`, `run_evals(min_by_tag=)` and `stratified_sample()`, so one weak kind of case cannot hide in the average.
- **The proof card says trouble first:** an open approval question, a test tool run on one file only, a change whose file name was not recorded, and a page that gave the agent orders.
- **The whole docstring describes a tool**, not only its first line. Visible change: if a docstring holds notes that a model should not read, pass `description=`. The audit now names descriptions that are thin or nearly the same.
- **Setup:** `init --claude` keeps an `AGENTS.md` you already have in force by importing it, and adds a rule that loads only for agent files. `init --agents` and `--cursor` install the skill in `.agents/skills/`, where Codex, Gemini CLI and Cursor look. The audit and review commands can no longer edit files with the editing tools.
- **[examples/ci](examples/ci)**: a coding agent reviews each pull request with read-only tools, turn and spending limits, and a check that fails when there was no finished review. `audit --json` prints findings for a pipeline.

Limits that stay out of the way:

- **Waiting for a person no longer counts as the run's time**, nor as the time of a run that called it. Before, a run that waited longer than its time limit for an approval was stopped as over budget the moment it was approved.
- **The default budget is 100 turns and one hour, with no cap on tokens or money** (it was 8 turns, 50,000 tokens and 60 seconds). Ordinary work does not reach it; set a tighter one with `budget=` where a run should be short or cheap. If you relied on the old defaults to stop a run, set them: `Budget(max_steps=8, max_tokens=50_000, max_seconds=60)`. The audit's "many steps" advice now starts above 100.
- **A run stopped at a limit says which one** and where limits are set, on the page and in the terminal. The harness's "Budget" guard on the diagram is now "Limits".

The live view, as a picture you can enjoy and read:

- **A base, beside the wheel.** A room for each kind of work, with each agent in the room of what it is doing. It shows one task and everyone at work on it: what was asked, which files were read and changed, which commands passed or failed, and who is doing what on which model.
- **The base moves with the work.** Agents read, hammer, type, listen and raise a hand; papers fly when work is handed over. A changed file is a box that rides through a scanner when a check runs, and reaches the shelf only if it passed. The lamp on the scanner is never greener than the proof card. Rooms grow with the number of agents in them, and labels wrap instead of being cut.
- **Whether it passed, not only that it ran.** A test command whose output says it failed is a failure even when the shell line ended well (`pytest | tail`), and one that does not say is shown as not known.
- **Files changed by shell commands count as changed**, by the time they were written. Git is asked only for file names, so nothing in a watched repository's settings is run.
- **Needs you:** a bar, the tab's title and an optional sound when an agent asks you something, also from a background tab. **Replay** plays a task again in about a minute. A lead that waits for its helpers is no longer shown as finished.
- **Permission prompts too, if you turn it on:** `safe-agent-harness alerts on` adds two hooks to Claude Code's settings for the folder (`--everywhere` for all), and the view then says which agent asked for permission, and for what. The hooks run in the background, so they cannot answer a prompt or hold it up, and they write down the session, the tool and the time, never the command. `alerts off` takes them out. Off by default.
- **A proof card for each task**, on the page and as `safe-agent-harness proof`, ready for a pull request: what was asked, what changed, which checks passed, and what is still open. It tells a full pass from a pass of part of the tests, one that came before the last change, and one after a test was removed, skipped or lost assertions; the picture marks those passes amber and does not tick the files. See [docs/live-view.md](docs/live-view.md#the-proof-card).
- **No website can show the live view inside its own page**, where a hidden Approve button could be pressed for you. VS Code still can.
- The README is short; the guides moved to [docs/live-view.md](docs/live-view.md), [docs/library.md](docs/library.md) and [docs/skill.md](docs/skill.md).
- "Pause motion" holds when the page redraws or is opened again; before, the diagram's own animations started again.

The live view, in motion and over a network:

- **A timeline under the scene, with a clock you can read and move.** One lane per agent, its runs following each other on it, marked at round steps back from now, with a key. 15 s, 1 min, 5 min, 30 min and All set how much time fills the width; Earlier and Later move along it and Back to live follows again. In the terminal the lanes have the same marked clock, and `+`, `-` and `0` zoom it.
- **The page opens with the harness bursting** and every part of the diagram flying out to its place, and the 3D scene is on from the start except at "Lite" detail.
- **On a wide window the run's story sits beside the picture** and the timeline runs the full width under both.

- **The work is shown moving in order.** Each event is a few hops along the links of the diagram, played one after another, where before all the dots of a run fired at once and a fast run was over before it could be seen. Every link has an arrowhead, and an answer that needs no tool has its own path from the model to the checks.
- **Something always moves, and says what it is.** Between events, the run in focus is replayed as far as it has got, with hollow dots and a note that says it is a replay. Only what happened is played: a call stopped at the gate turns back there, and a stopped run never reaches Answer. The 3D scene plays the same hop. "Pause motion" stops everything that moves by itself, as do reduced motion and "Detail: lite"; a hidden tab or a diagram scrolled away plays nothing.
- **The 3D scene has one agent on stage, and room around it.** One sphere for each agent, not for each run. The one at the front is large, with its latest steps on a dial around it, its tools beside it and what it is doing now under it; the others stay small, pale once they have finished, and never cover each other, however the wheel is turned. Turn the wheel and let go, click, or use the arrow keys, and another agent takes the stage. A chosen agent stays in focus however long ago its run began.
- **Many agents at once, on one clock.** Under the 3D scene each run is a lane and time runs left to right for all of them, so runs that work at the same time sit under each other and a run handed over by another sits under its caller.
- **The same lanes in a terminal: `safe-agent-harness watch --term [trace.jsonl]`.** No browser, no server, no dependency. It draws only when an event arrives and once a second while a run works, reads without color, prints plain characters without UTF-8, and prints one frame and stops when the output is not a terminal or with `--once`. `--window` sets the seconds the lanes cover.
- **The scene opens once** with the hub bursting and the runs flying out in the order they started: under a second, ended by any press or key, and not at all under "Pause motion" or reduced motion.
- **The page loads the history in one compressed download**, then listens for what is new. With 18,200 events: 6.7 s to 0.5 s on a 5 Mbit/s link, 22 s to 1.4 s on a slow one, and less server work than before. `/snapshot.json?ids=1` and `/events?from=<id>` are the two calls it uses; replies over 1 KB are gzipped for clients that accept it.

Choosing the model for each step:

- **`Harness(route=...)`.** A function the harness asks before every model step. Without it nothing changes: the first model takes every step and the rest are backups.
- **`ladder()`**, the default route, with models listed cheapest first. It moves a run up one rung after a failed check, an answer the verifier sent back, two invalid calls in a row, or a repeated call; it moves down one rung, once, when 80% of the dollar limit is spent. A rung is any model client, so the same model at two efforts is two rungs.
- **`RouteMemory(path)`** remembers which rung finished each kind of task and starts later runs of that kind there. It stores a hash, not the task; it retries the cheaper model every tenth time; a changed model list starts over.
- Each move is a `model_routed` event, a row on the live view, a note in the check after the work, and an entry in `RunResult.routes`. A checkpoint keeps the rung. A route that raises or returns nonsense is traced as `route_error` and changes nothing.
- `claude-haiku-5-5` has a price, so a budget no longer counts it at the dearest rate.

Any vendor's model, and moving between them:

- **`OpenAIClient(model, base_url=, price=, effort=, params=)`** speaks the OpenAI Chat Completions format: OpenAI's models and, with `base_url`, Gemini's compatible endpoint, OpenRouter, DeepSeek, vLLM, llama.cpp, LM Studio and Ollama's `/v1`. Install with `safe-agent-harness[openai]`.
- **`OpenAIClient(responses=True)`** uses OpenAI's Responses API, which their current reasoning models need for tools. Reasoning items are returned to the model as they came, and requests are sent with `store=False`.
- **`unsigned=`** on `OpenAIClient` marks tool calls another vendor wrote, for Gemini 3 and later, which reject calls without a thought signature.
- **`OllamaClient` works past the first tool call.** It sent tool definitions in Claude's shape and the whole reply object as history; it now sends Ollama's shapes, gives each call its own id, and takes `options=` (set `num_ctx` for agent work).
- **One history for every provider.** A turn with tool calls is kept as text plus tool calls, and each adapter writes it in its own format, so a run can move from one vendor's model to another's and back. What a provider wants returned unchanged (thinking blocks, a signature on a tool call) goes back only to the API and endpoint that issued it.
- **A checkpoint is plain JSON whatever the provider.** Before, a checkpoint taken after a real Claude reply with tool calls held SDK objects and could not be saved.
- Arguments that are not a JSON object are answered with "invalid arguments" instead of ending the run. `audit()` reports `P7.model-not-priced` when a dollar limit is set and a model has no price.
- A custom `ModelClient` without `api` receives the same messages as before, with one difference: a `raw` made of SDK objects now comes back as plain dicts. Set `api` to get the shared history.
- Changed for a `monitor` or `verifier` that reads `view["messages"]`: an assistant turn with tool calls is now `{"role", "content": text, "tool_calls", "api", "raw"}`; before, `content` held the provider's raw blocks.
- `RouteMemory` does not learn from a run that ended in an outage, the kill switch or a rate limit, or in which a backup model answered.

Towards the skills in the public Claude Certified Architect – Professional guide:

- **A second guide, `references/professional.md`**: 39 decisions about choosing, proving, promising and handing over, each with what holds it in code.
- **`safe-agent-harness handoff agent.py`** writes the page a new team needs from the agent's real configuration, and `--check` fails in CI when it goes stale or a line for people is still open.
- **A data boundary in code.** `Harness(model_hosts=[...])` refuses to build an agent whose main, backup, judge or worker model calls any other address. Before, our own advice to add a backup could send every prompt to another region during an outage.
- **The audit reads worker agents too**, and points out an approval rule for a tool that does not exist. It also notices `customer_refund`, not only `refund_customer`, when such a tool is tagged as harmless. `/sarathi-new` first asks whether an agent is needed at all, and `/sarathi-deploy` can no longer edit files.
- **A write is never repeated by the harness.** Before, a payment tool that paid and then raised `TransientError` ran three times for one call. Now only tools that read are tried again. After a write with no answer, the model is told that it may have happened, it stays in `unresolved` (also when a second call then works, because it may have happened twice), and no fallback that also writes runs in its place. **To change in your tools:** raise `NotExecuted` when a write surely did not happen, and the fallback runs as before.
- **The approver sees what will run**, defaults and hidden fields included, under each field's name and its alias. Before, a rule such as `amount <= 50` could approve a call whose missing amount became 900.
- **Rules and approvers see every name the model sent, and whether the tool takes it.** The harness finds out by checking the call again without it. A name that counts, such as `amount_cents` for a tool that turns it into `amount`, shows the value that was sent. One that changes nothing is labelled so, and a rule that decides by it raises: the call is refused or a person is asked, and the model is told which name to leave out.
- **To change in your approval rules.** A rule now gets every argument, so an optional one that was not sent arrives as its default, often `None`: write `(a.get("discount") or 0) <= 10`, not `a.get("discount", 0) <= 10`, and do not test for a missing name. Dates, durations and addresses arrive as text. A rule that breaks still asks a person, and the agent and the trace are now told what broke. A web address gets a final slash. A rule that returns text no longer approves, so end `a["amount"] <= 50 and a["ticket"]` with `bool(...)`.
- **Only `True` approves.** A rule that returned `(False, "over 50")`, a dict, or an `async def` rule used to approve everything. End a rule that returns a match or a number with `bool(...)`.
- **One idempotency key acts once, also from two threads.** Before, both could pay while the first waited for approval.
- **An argument sent under two of its names is refused.** With `extra="allow"`, the approver could see one amount and the tool pass on the other.
- **The question in the terminal cannot be faked.** Control characters and line breaks in a task or a tool's words are taken out, and what will run is shown last.
- **`resume` repeats no call that ran**, also after a stop at a limit, and what was spent is kept. A run that stopped at its limit stops there again.
- **Waits at the same moment are taken off the clock once**, so helpers cannot stretch the lead's time limit.
- **A reply counts as whole only when the provider says so.** `error`, `abort`, `failed`, `cancelled` and words nobody knows end the run as `truncated`. If your own client returns a `stop`, use one of the words in `core.WHOLE`.
- **`model_hosts` reads the address inside a client you pass in.** An `OllamaClient(client=...)` whose address cannot be read needs `host=`.
- **A green proof card needs proof.** A test tool of your own that returns "2 failed" or an exit code is no longer a pass, and one whose result does not say is "not shown". A test command with an option that is not known to be harmless reads "maybe not all the tests".
- **The kill switch also stops an action that was approved after it was set**, and the calls left in the same reply.
- **An idempotency key counts for the user, not for one conversation.** Before, the same refund with the same key ran again in a second chat, and once more through a helper agent. An operator who acts for many customers under one user id needs keys that name the order.
- **`resume` does not repeat a write that was going when the run was stopped.** It is reported as "may have happened".
- **A timeout that a tool returns is treated like one that it raises.** `ToolResult(status="environment_failure")` from an irreversible tool no longer frees its key: `reconcile` is asked, or the outcome is reported as unknown. `status="failed"` still means that it did not happen. If `reconcile` finds the action all the same, the outcome is unknown. A `reconcile` that returns an empty list or text says nothing: return `None` for "it did not happen".
- **The proof card is harder to fool, and accuses less.** Seen as "only part" or "not shown", where it said "passed": `mvn -Dtest=One test`, `make test FILE=...`, a runner that found no tests, a failed run of which `| tail` kept only "24 passed", and a turn that died at a usage limit. A change after the tests counts however it was made (`sed -i`, `cat >`, `tee`, `git checkout --`, `git stash pop`). A log line such as "Failed to connect, retrying" no longer turns a pass into a failure. Ten more ways to run tests are known; a script it does not know is said to be unknown. Skipped tests are shown. A check in a temporary copy is not counted, and a lint finding is no longer the same red as a failed test.
- **A test tool of your own is judged on all of its output**, not on the first 300 characters that a trace keeps.
- **An eval in which the model never answered is lost, not passed.** An agent that is down also "leaks nothing". If a case is about an outage, say so with `EvalCase(expects="error")`. A check that returns a `Verdict` or `{"passed": False}` is read as that; one that returns text is an error.
- **Private data written in other ways is found:** a phone number as a JSON number, an address or key with `\u` escapes, a half-quoted password, `curl -u`, a cookie header. An Ollama model that ends in `-cloud` is listed as leaving the computer.
- **Every irreversible call that did not happen is named in `unresolved`**, with its arguments. Before, only the last call of a tool was, so one declined card in a batch went unnoticed.
- **A run is saved when it starts and whenever it stops.** `resume` no longer gives the answer of the job before, and it knows what a stopped run has spent. `resume` of a finished run also says whether it was verified.
- **`run()` on an existing checkpoint knows the keys saved there**, also in a new process, so a job that is given twice does not pay twice.
- **A paid tool that breaks costs what it costs.** Only `NotExecuted` and a refused access are free.
- **What a helper left unknown stays open** when it gets the same work again, until a lookup settles it. A payment that a later lookup found is no longer listed as unknown.
- **An `async` tool or `reconcile` is refused** when the tool is made. It never ran, and counted as done.
- **A check that ran alone and ended with an error is red, whatever its total says**: a coverage limit, or a lint after the tests in
  one npm script. A push or a deploy that fails after `pytest &&` no longer makes the tests red.
- **`| tail` with several packages is "not shown"** when the last package passed: an earlier one may have failed above the cut.
- **A card number, key or SSN at the start of a line is masked in a structured result too.** Also masked now: "the password is ...",
  webhook addresses, `?code=`, `mysql -p`, npm, Hugging Face, SendGrid, Google and Telegram keys, phone numbers such as +91 98765 43210.
- **`git checkout FILE` and `git stash` undo a check**, a change in another worktree is not covered by tests of the main folder, and edits by
  symbol tools (`replace_symbol_body`) count as edits.
- **An attack case in which the model said nothing at all is lost**: switched off, not ready, over the rate limit, an empty reply.
- **Only the tool that sent a payment is asked about it.** When a payment tool had failed over to its backup, the first
  tool's lookup said "not found", and the payment was sent again.
- **A refused payment is named too**: arguments that do not fit, no key, or the key of another action. It is taken off the
  list when the same work then goes through. A payment that was sent and never confirmed is named whatever stopped the run.
- **A run that stopped stays in the conversation**, with what it completed, so "did that work?" does not start the work again.
- **A result that cannot be written as JSON** (an SDK object, bytes) is told as text. Before, it ended the run after the payment.
- **[examples/mcp_tools.py](examples/mcp_tools.py): an error of a server is no longer "it did not happen"**, except for a tool that only
  reads. A server can time out after it has paid. If you copied it, change that line.
- **Before you go back to an earlier version, finish the runs that are open.** It does not know the keys that this one saves.
- **The example and the scaffold pass the key on** to the payment service and look the payment up by it. If you copied the earlier ones, change your `reconcile`: by the order alone, it takes an earlier refund for this one.
- **`run()` does not start over on a checkpoint that holds an open payment.** It ends as `error` and points to `resume()`. A run that finished with an open payment keeps nobody from starting the next one.
- **Private data is masked before a text is shortened**, so half an address is not left at the cut. Names of fields and card numbers sent as numbers are masked too. Ten digits that begin with 0 or 1, such as a timestamp, are no longer taken for a phone number.
- **An answer with a `schema` stays valid JSON after masking.** If it cannot, it is sent back.
- **What a helper spent counts before the next call of the same reply.** `max_steps=4` no longer pays for a fifth step.
- **A trace sink or failure log that breaks no longer ends the run.** The loss is logged.
- **An eval check that is `async` fails its case, and `(False, "why")` is a no.** Both used to pass.
- **A sandbox that runs out of time removes its container.**
- "8 of 10 passed", "2 timed out" and `./gradlew :app:test` no longer give a green card, and neither does a run that ended with something unresolved.
- **`trace lite` keeps arguments out of the open points too.** `run_end` names the tool and what kind of point is open; the result your code gets is unchanged.
- **To change in your own classes.** A `RateLimiter` gets the user id as text. A conversation is kept under `SessionMemory.key(user_id, session_id)`.
- **A run stopped by the cost of an action says that the action happened.** Before, it said "nothing yet".
- **Looking at the arguments no longer uses them up.** A tool with an `Iterable` argument could be approved with two addresses and then run with none.
- **A blocked answer no longer leaves by the stop message**, and stop messages are redacted. More secrets are recognised: Stripe, GitHub, GitLab, Slack and Google keys, web tokens, private keys, and passwords in URLs.
- **Rules and approvers know who the work is for and whether outside text was read**: `view["user_id"]` and `view["untrusted"]` in `before_tool`, and the same on `ApprovalRequest`, also inside worker agents.
- **A long hostile page can no longer hold an agent up**: the filters stay quick on any text. User and session ids may be numbers or UUIDs.
- **Two users with the same session id no longer share a conversation.** A custom `SessionMemory` now receives one name made of the user and the session.
- **The failure log is redacted, and it and checkpoints are readable by your account only.** `AGENT_KILL_SWITCH` also takes `true`, `yes` and `on`.
- **Lower cost on long runs.** `AnthropicClient(cache=True)` reuses the history at the cache rate. The system prompt no longer changes when the agent updates its record. Prices now cover cache reads on the newer models, one-hour writes, US-only and Bedrock regional endpoints, fast mode, and dated or prefixed model names.
- **Traces answer more questions**: each retry, the model that really answered, the time and cost of each call, and the cached share. `process_report` adds cost by model, waiting time by model and tool, and requests that the service refused as invalid. Those no longer count as an outage.
- **The audit also looks for** a final action tagged as a plain write, outside text next to a tool that cannot be undone, and `allow_all` behind a policy.
- **Compare two versions of an agent.** `compare_evals(old, new)` pairs the same cases and answers better, worse, not worse, or cannot tell. It gives no verdict on under 20 cases, on a scripted model, or when one side lost more answers.
- **A suite says what it cannot see.** The summary names what no case measures, says when only a scripted model answered, and keeps outages apart from wrong answers. `max_cost=` and `max_seconds=` fail a case that is right but too dear or slow. `/sarathi-evals` now writes two suites: before, it offered a scripted suite for prompt changes, which such a suite cannot judge.
- **A judge you can check.** `Judge` gives its reasons first, may say it cannot tell, does not reward length, and names a reply that was cut off. `judge_agreement` compares it with people. The audit points out a model that judges its own work, and `eval full` uses the last model in the list instead of the first.
- **Traces show that an agent was changed**: `run_start` carries a short hash of its instructions, tools and models. A run that used none of its tools gets a note. `/sarathi-trace` works through the causes in order.
- **The proof card says "Checks failed, then files changed"** when a failed check was not run again after the change that followed. A wider command settles a narrower one: `cargo test` after `cargo check`, `mvn verify` after `mvn test`, `npm run typecheck` after `tsc`.
- **It is not green when a build or lint gave no readable result**, or when the last tests in a temporary copy failed. A log line, a commit message or a test name with "2 failed" in it no longer turns a clean run red.
- **A payment asked for in a later job with an old key is named as not sent.** Only a repeat in the same job is silent. A new run no longer starts over a helper that stopped in the middle.
- **A payment that another agent left unknown stays in `unresolved`**, also when that agent keeps its own keys and checkpoint.
- **The same payment with a new key waits for the first.** When a payment got no answer and the agent sends the same one again under another key, it is not sent until the first is known. A job is not started again over a lost payment of its helper either. When two equal ones are both meant, the second is told as not sent, and goes when it is sent again. A later job, and the person who approves, hear of the open one.
- **"Completed so far" names only what worked.** What was denied or lost is told as not confirmed, also when the answer itself was blocked.
- **`tsc | grep error` that finds nothing is no longer called failed**, and neither is a build that passed before a `git push` that did not.
- **More failures are seen**: `go`, `cargo`, `dotnet`, `next` and `vite` builds, `vue-tsc`, `golangci-lint`, format checks with `--check`, and `e2e` and `validate` scripts. A lint, a type check or a build of one part does not take back the failure of all.
- **The example coding agent is not verified when it changed nothing.** It is asked once more, and then ends as `verification_failed`.
- **A run that is stopped also names the payments it never reached**, when the model had asked for several at once. They leave the list again when `resume()` sends them.
- **What a tool of your own returns is read word for word.** "Passed: 10 Failed: 0" is a pass, and a clean total with a broken build below it is not.
- **Tests that ran without the changes do not count**: after `git stash`, or on another branch once the changes were committed. A merge, a pull or going back brings them back. A deleted folder counts when git ever kept it, whatever its name.
- **A value called `password`, `api_key` or `client_secret` is hidden in traces and the failure log for its name**, whatever it looks like.
- **Tests that passed stay passed when the next script fails**, as in `npm test && npm run lint`, and what `mypy` says is not told of `pytest`.
- **`safe-agent-harness watch` starts when its port is in use.** It takes a free one and says which.
- **Tests that passed on other files do not count.** Edits put away with `git stash`, or left behind on another branch, are not what was tested. A source file or folder that is deleted or moved after the tests undoes the check.
- **The same sessions give the same card on a slow computer.** `safe-agent-harness proof` waits for git up to 30 seconds; it gave up after 2, and a change after the tests could go unseen. The live page still waits 2.
- **Your own tools count as a check only by a clear name**, such as `run_tests`, `lint` or `build_project`: not `verify_customer` or `build_report`.

## 0.6.0

The live view is rebuilt around a diagram of the work in layers, and three levels under it: all agents, one agent, one run.

- **A layer diagram leads the page.** Five layers, top to bottom: who asks (and the environment), the harness and its guards, the agents, the loop of the run in focus, and that run's tools. A dot travels along a link when a run starts, the model is asked, or a tool is called; a running agent's link moves; a step that waits for a person glows. Each node is one element that is moved, not redrawn, and the dots come from a pool of ten. Lite detail or the system's reduced-motion setting turns the motion off.

- **Runs are grouped under their agent.** Before, every run was drawn as its own agent, so twenty runs of one agent looked like twenty agents. Now there is one card for each agent, its runs are rows under it, and a run opens into the loop, turn by turn.
- **A tool is marked by use, not only by permission.** The old page drew every allowed tool beside every run, so an irreversible tool that was never called still showed in red. A tool that was allowed and not called now has a dashed label and says "allowed, not used".
- **Runs that call other agents are linked.** A run started inside another run's tool carries that run's `trace_id` as `parent` in `run_start`. The page shows "called by" and "handed work to".
- **Checks say what they are about.** `Verdict.about` and the `eval` event's `about` are `task`, `model`, `system`, or `sdlc`. The free checks set it, `Judge` sets it from its level, and the check after the work is now one event for each kind instead of one event. Each failed check carries `step`, the turn it is about, and the page links to that turn. `run_findings(events)` returns the same findings as data; `run_check` is unchanged.
- **Eval suites can be watched.** `run_evals(make, cases, sink=view)` sends every case's run to the view and marks it with the case's verdict as a release test. A run that was meant to be stopped, and was, reads as gone well.
- **Detail is a setting.** `.sarathi` takes `detail lite|standard|full`, or `watch`, `trace`, and `eval` one at a time, and `checks task model system`. `safe-agent-harness live --detail lite` writes them, `settings(root)` reads them, and `SARATHI_DETAIL` overrides them. `trace lite` keeps tool arguments, tool results, tool error text, and answers out of trace events; a question waiting for approval still shows its arguments. `eval full` adds a model judge on each step. `wire(agent, view, eval=, trace=, checks=)` takes the same values.
- **Three readers.** "View as" on the page: operator, developer, or product manager.
- **The 3D scene is an extra.** It moved to `/scene.js`, is fetched when someone presses "3D scene", and draws only while a run is moving. The page itself no longer runs a frame loop.

Changed behaviour to know about: with the live switch on, a finished run now gets up to three `eval` events with `where: "after"` (one for each kind of check) where it got one. Code that counted them should group by `trace_id`; `process_report` counts them once for a run. A passing step check no longer repeats the tool's result in its reason.

## 0.5.0

Running an agent in production. Five operations pointers, O1–O5, join the safety and
reliability sets. Every new option is off by default, and the full guide is
`docs/production.md`.

Found by auditing the harness for production use:

- **A reply cut off at `max_tokens` was returned as the answer, and an empty reply counted as completed.** A run now ends as `truncated` or `empty_reply`, both degraded, and none of a cut-off reply's tool calls run. `AnthropicClient` reports the stop; a custom `ModelClient` can return `"stop": "max_tokens"`.
- **The kill switch was read only when a run started.** It is now read before every step, so it stops a run that is already going.
- **A backup model or tool served a run and nothing in the result said so.** `RunResult.fallbacks` lists each one, a `model_fallback` event is traced, and the live view shows "Completed on a backup".
- **A crash inside the loop left no trace event.** It is now traced as `run_error` with the exception type. The user still sees only "an internal error occurred".
- **The live view had no check on who was calling it.** It now refuses a request whose Host header is not this machine, and on any other address every request needs a token.

Environment (O1):

- `AGENT_ENV` or `Harness(env=...)`: `dev`, `staging`, or `production`. Any other value is an error. The environment is in `run_start`, `RunResult.env`, and each `FailureLog` item, and the model is told it when it was stated.
- `Tool(envs=("dev",))` and `@tool(envs=...)` keep a tool out of other environments: not offered, and refused if called.
- In production: `allow_all` is refused, `run_in_sandbox(use_docker=False)` raises, four advice findings become blocking, and the harness runs its own audit before the first run and ends as `preflight` on a blocking finding. `preflight_ignore=[ids]` accepts one.
- `safe-agent-harness audit agent.py --env production`.

Service health (O2):

- `Harness(breaker=CircuitBreaker(threshold, cooldown))` skips a model or tool after repeated failures and tests it again after the cooldown.
- The audit blocks a `fallback=` that names an unregistered tool, and warns about one with a higher risk tier.

Network (O3):

- `check_url(url, allowed_hosts)` raises `EgressDenied` unless the URL is https, on the allow-list, and resolves to a public address.

Live evaluation and approved corrections (O4):

- `Harness(monitor=fn, reviewer=fn, max_corrections=2, lessons=Lessons(path))`. The monitor runs after each tool step. A failed `Verdict` with a `suggestion` becomes a `Correction`, which reaches the agent only if the reviewer approves it, with or without an edit. Approved corrections are kept in `Lessons` and shown to the model in later runs.
- `Verdict` gains `score`, `suggestion`, `tokens`, and `dollars`. The cost of a check is charged to the run's budget.
- `Judge(model, level="result"|"process"|"design", rubric=...)`: a model-backed check for `verifier=` or `monitor=`. It reads the run as data and fails closed on an unreadable reply.
- `LiveView(store="runs.jsonl")` keeps every event and loads them on start. `view.approver` and `view.reviewer` hold the run until someone answers on the page; no answer within `decide_timeout` seconds is a no.
- **The live view checks itself.** `safe-agent-harness selfeval` plays 46 scripted runs (34 with a known problem, 12 clean), checks that the page has a row for every event kind, and scores how many the live view's checks judge correctly. Against the first version of those checks the score was 44.7%; it is now 100%, with every clean run still left alone. What changed to get there:
  - New trace events, each with a row on the page: `tool_failed` (a tool that raised left no event before), `unknown_tool`, `output_redacted`, `output_blocked`.
  - `step_check` now reads the harness's real error text. It flags a denied action, an unknown tool, a refused idempotency key, a tool not allowed in this environment, two invalid calls or two failures in a row, and circles of one to three calls.
  - `run_check(events)` judges a finished run: problems (stopped early, a tool that failed and never worked, a denial, an unknown outcome) fail the check; things a guard handled (a backup answered, data removed, planted text treated as data) are notes on a passing check.
  - The injection scan also matches "disregard", "forget", and "override" before "previous instructions".
- **One switch for the live working view.** `safe-agent-harness live on|off` writes `live on` or `live off` to `.sarathi`; `SARATHI_LIVE` overrides it. `live(agent)` does nothing when it is off. When it is on, it sends the trace to the page and to `runs.jsonl`, adds a free check after each tool step (`step_check`) and one when each run ends, and holds corrections for a person on the page.
- `view.attach(agent)` puts a task box on the page, so a run can be started from it. The agent's own approver, budget, and rate limit apply.
- A totals bar adds up every run on the page: runs, running, stopped early, tokens, dollars, and how many wait for a decision. Each run shows its tokens, cost, steps, and model.
- The page shows a "Needs your decision" card, each check with its score and reasons, corrections, fallbacks, and the environment.
- New trace events: `eval`, `correction_suggested`, `correction_applied`, `correction_rejected`, `decision_requested`, `decision_made`, `model_fallback`, `model_skipped`, `tool_skipped`, `env_blocked`, `preflight_failed`, `run_error`, `monitor_error`.
- `examples/live_review.py` runs the whole loop with no API key.

Maintenance (O5):

- `FailureLog` items carry `ts` and `env`.
- `safe-agent-harness report trace.jsonl` and `process_report(source)` count stops, failures, fallbacks, denials, and corrections across runs, and list what to look at first.
- `AnthropicClient` prices Fable 5.2, Opus 5.6, and Sonnet 5.6.

Skill:

- `/sarathi-deploy <path> [env]` checks an agent is ready for an environment. `/sarathi-optimize <trace> [level]` evaluates result, process, or design from traces.
- `pointers.md` adds O1–O5, `prompts.md` adds prompts 20–24, and the exit checklist has an operations block. `/sarathi-audit` scores all 22 pointers.

- The skill gains "Keep the harness thin": boundaries stay, compensation for an older model is re-tested and removed at each model change. P2, P3, R3, R7, and O5 gain checklist items from Anthropic's [three patterns for harness design](https://claude.com/resources/articles/harnessing-claudes-intelligence): typed tools for anything gated or audited, a staleness check on writes, cache-stable prompts, compaction and agent-written notes before retrieval, workers only for a named reason. The audit no longer suggests splitting an agent just because it has many tools.

Fail-closed, tightened (found in review of this release):

- **Only `True` approves.** An approver or verifier that returned another truthy value, such as a string or the coroutine of an `async def`, used to count as yes. It is now a no. If your approver returns `1` or a non-empty string to approve, return `True`.
- The page's approval card shows the exact, complete arguments, fetched with the token; the stored trace event stays redacted. Approve is not offered until they have loaded.
- `resume()` in production runs the preflight audit too.

For contributors: `SECURITY.md`, a fuller `CONTRIBUTING.md`, issue and pull request templates, and CI on Python 3.13.

Upgrading: two visible changes. A run whose model returns an empty answer, or one cut off at `max_tokens`, now ends as degraded instead of `completed`. And an approver or verifier must return `True`, not just something truthy.
## Unreleased

- `audit()` no longer flags a tool as reading outside content because a longer word contains a trigger word. `get_brand_profile` was flagged because 'profile' contains 'file'. Found by auditing a real agent service.

## 0.4.0

Found by auditing the library and its example agent with Sarathi:

- **Traces could hold PII.** Trace events carried raw tool arguments and results, against the rule that no PII or secrets go into traces. `Tracer` now redacts every event. Pass `Tracer(sink, redact=False)` only for a sink that may hold them. Tools still receive the real values.
- **The model was never told to send an idempotency key.** An irreversible tool requires one, but it was not in the tool's schema unless the developer added the field, so a real model's first call was rejected. The harness now adds `idempotency_key` to the schema of every irreversible tool that does not declare it.
- **The example agent used none of the 0.3.0 reliability features.** It now has a `reconcile`, an `undo` note, a stall stop, a spending cap, and a verifier.

For developers:

- `agent.audit()` returns an `AuditReport`: what is unsafe (`blocking`) or unfinished (`advice`), each with a fix and a stable id that `ignore=[...]` accepts. `safe-agent-harness audit file.py[:name]` prints it and exits 1 on a blocking finding.
- `safe-agent-harness new "name"` writes a working agent and offline tests that pass their own audit.
- `@tool` and `@tool(risk=...)` build a tool from a typed function with a docstring. The name, description, and argument schema come from the function, and it is called with keyword arguments. The explicit form, `@tool(name, description, ArgsModel)`, is unchanged.
- `Harness(name=...)` labels an agent in traces and the live view.
- The package ships `py.typed`.

Live view:

- **A scene of the agents.** Each agent spins up out of the harness and takes a place around it with its tools. A tool's shape is its risk. Calls travel along the link to their tool and stop at a closed gate while waiting for approval. Drag to turn it; click an agent to open it. It is drawn on a canvas with no library, and holds still for people who ask for reduced motion.
- **What an agent is about to do.** The `model_step` event now carries `planned`: each call the model asked for, with its risk and arguments, before the harness decides. The page lists them with their state: waiting its turn, waiting for approval, running, done, or blocked.
- `safe-agent-harness watch` runs the six demo agents side by side.
- The demo video and screenshot are rebuilt from the new page.

## 0.3.0

Two bugs fixed, each reproduced by a failing test first:

- **An irreversible action could run twice.** If the external system acted but the reply was lost, or the process died before the step was saved, nothing recorded the action, so a resume or a same-key retry ran it again. The key is now recorded as submitted, and the checkpoint saved, before the tool runs. Afterwards the call is reconciled, not resent.
  - `Tool(reconcile=fn)` asks the external system. Return `None` if the action did not happen, or a description if it did.
  - Without `reconcile`, the outcome is reported as unknown, the key stays blocked, and the item is listed in `RunResult.unresolved`.
  - A tool can raise `NotExecuted` when the action definitely did not happen. That frees the key.
- **A resumed run could fail at once on the time limit.** `max_seconds` counted from the original start, including time spent paused. It now counts active time only.

Added:

- `RunResult.stop_reason`: `completed`, `budget`, `stalled`, `rate_limited`, `disabled`, `output_rejected`, `verification_failed`, or `error`. `RunResult.unresolved` lists what was denied, unknown, or failed a check. Every run ends with a `run_end` trace event.
- `Harness(stall_after=N)` stops a run that makes the same call and gets the same result N times in a row. Off by default.
- `ToolResult(status, summary, resource_id, log_ref, data)`: a structured tool result that separates a real failure from an environment failure.
- `Harness(verifier=fn, verify_retries=N)`: `fn(answer, run)` returns a bool or a `Verdict`. A failed verdict sends the agent back with the reasons, then ends the run as `verification_failed`.
- An approver that takes a third argument receives an `ApprovalRequest`: the task, what the tool does, recent steps, and `Tool(undo=...)`.
- `MemoryStore`: tiered, hash-verified Markdown memory with proposals, history, rollback, and an audit log. Entries can carry a `source` and an `expires` date. Works on Windows.
- `TaskRecord`: confirmed facts, rejected hypotheses, next steps, and unverified items for one task. `Harness(record=...)` shows it to the model at every step.
- `run_evals` reports steps, cost, time, and stop reason per case, and `EvalReport.totals()` sums them.
- `draft_cases_from_failures()` and `safe-agent-harness evals-from-failures` turn a `FailureLog` into draft eval cases.
- `LiveView`: a local page that shows a run as it happens. `safe-agent-harness watch` plays a demo or follows a JSONL trace file written with `FileSink`.
- New trace events: `model_step`, `run_resumed`, `approval_requested`, `tool_submitted`, `reconciled`, `outcome_unknown`, `stalled`, `verification_passed`, `verification_failed`. `run_start` now lists the tools and the limits.

Changed:

- **The skill is now called Sarathi and works as a mode.** `/sarathi advise`, `/sarathi guard` (the default), `/sarathi strict`, and `/sarathi off` set the level for the session. A `.sarathi` file in the repo root holds a project default. The library, the package, and the `safe-agent-harness` command keep their names.
  - The slash commands are renamed: `/new-agent` is `/sarathi-new`, `/add-tool` is `/sarathi-tool`, `/harden` is `/sarathi-harden`, `/audit` is `/sarathi-audit`, `/review-pr` is `/sarathi-review`, `/evals` is `/sarathi-evals`, `/debug-trace` is `/sarathi-trace`. New: `/sarathi-watch` and `/sarathi-help`.
  - `init` now writes `skills/sarathi/`, `.claude/skills/sarathi/`, and `.cursor/rules/sarathi.mdc`, and marks its block in `CLAUDE.md` and `AGENTS.md` with `<!-- sarathi -->`.
  - Upgrading an installed repo: run `init` again, then delete the old `safe-agent-harness` skill folder and rule file, the old slash command files, and the old `<!-- safe-agent-harness -->` block.
- Every `/sarathi` command now has a short description and an argument hint for the slash menu, and shows how and when to use it if called with nothing after it. The trigger words that tell an assistant when to load the skill moved to `when_to_use`.
- The README opens with a 55-second demo (`docs/demo.gif`, `docs/demo.mp4`), built by `docs/make_demo.py`.
- `FailureLog` items include the task.
- `EvalReport.summary()` adds the per-case numbers and a totals line.

Also in this release:


- The skill gains seven reliability pointers, R1–R7: task contract, observable tool results, state and memory, evidence loops, recovery, verification, and handoffs. They sit beside the ten safety pointers. No library code changed; each pointer says where v0.2.0 has no API and the practice lives in your code.
  - `prompts.md` adds prompts 13–19, one per reliability task.
  - `/audit` scores R1–R7 as well as P1–P10.
  - The README documents `checkpoint=`, `resume()`, `RunResult`, `CostBudget`, and `OllamaClient`, and its quick start passes an `idempotency_key`.
- `AnthropicClient` prices every current Claude model: Fable 5.1/5, Opus 5.5/5/4.8/4.7/4.6, Sonnet 5.5/5/4.6/4.5, and Haiku 4.5.
  - Sonnet 5 was listed at $3/$15; it is $2/$10.
  - Cache reads and writes are billed. Writes cost 1.25x input.
  - The served model sets the price, so a fallback model bills at its own rate.
  - An unknown model is priced at the most expensive known rate, so budgets err on the safe side.
- `AnthropicClient(effort=..., cache_system=True, fallbacks="default")`:
  - `effort` is sent as `output_config.effort`.
  - `cache_system` adds a cache breakpoint on the system prompt.
  - `fallbacks="default"` turns on the server-side refusal fallback (beta endpoint).

  All three are off by default.
- A refusal raises `ModelRefused`, so the harness falls back to its next model instead of returning empty text.

## 0.2.0

- `CostBudget` tracks dollars and GPU-minutes beside steps, tokens, and seconds. Models and tools report a cost per call. A breach raises `BudgetExceeded`. Caps default to unlimited, so existing `Budget(max_steps=...)` calls behave as before.
- Irreversible tools require `idempotency_key`. A missing or duplicate key is not executed and is traced as `idempotency_rejected`.
- `run(..., checkpoint=path)` writes the in-flight step to JSON. `Harness.resume(path)` continues that file, including seen idempotency keys.
- `OllamaClient` implements `ModelClient.step()`. Install it with `safe-agent-harness[ollama]`.
- `run(..., structured=True)` returns `RunResult` (answer, trace id, steps, cost, gpu minutes, status). `run()` without that flag still returns a string.

## 0.1.0

- First release: harness, risk tiers, approvals, sandbox, limits, output checks, tracing, and evals.
