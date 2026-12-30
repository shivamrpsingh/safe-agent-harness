# Choosing the model, and what comes after

This page covers three things: how `route=` works and where it stops, what happens when a
run moves between models from different vendors, and the path from here to a harness that
also chooses how the work is structured.

Read the short version in the [library guide](library.md#choose-the-model-for-each-step) first.

## What is built

| Piece | What it does |
|---|---|
| `Harness(route=fn)` | Before each model step the harness asks `fn(view)` which model takes it. |
| `ladder()` | The default route. Models are listed cheapest first. Up one rung on trouble; down one rung, once, when the dollar limit is nearly spent. |
| `RouteMemory(path)` | Remembers which rung finished each kind of task, and starts later runs of that kind there. |
| One history for every provider | A run can move from an open model to Claude to GPT and back. Each adapter translates the same history into its own wire format. |
| `OpenAIClient` | One adapter for every server that speaks the OpenAI Chat Completions format. |

A route sees this and returns a rung (a number or a model name), `(rung, reason)`, or
`None` to stay:

```python
{"task": "...", "step": 3,
 "models": ["small", "medium@low", "large"],   # your list, in order
 "current": 0,                                  # None before the first step
 "trouble": ["a check failed: wrong order"],    # since the last move
 "moves": [{"frm": 0, "to": 1, "why": "...", "step": 2}],
 "budget": {"steps": 0.25, "tokens": 0.1, "dollars": 0.4, "seconds": 0.02},  # None = no limit
 "untrusted": False}                            # the run has read untrusted content
```

"Trouble" comes only from things the harness observed, never from what a model says about
itself:

| Signal | Where it comes from |
|---|---|
| A check failed | `monitor=` returned a failed `Verdict` |
| The answer was sent back | `verifier=` rejected it and a retry is left |
| Two calls in a row were not valid | Unknown tool, or arguments that fail the schema |
| The same call gave the same result twice | The stall counter |

After the second invalid or repeated call, each further one is another signal. The signals
and the "has read untrusted content" flag are kept in a checkpoint, so a resumed run routes
the same way.

## Any model, any vendor, any version

A rung is any object with a `name` and a `step()` method. Three adapters ship:

| Adapter | Covers |
|---|---|
| `AnthropicClient` | Claude models |
| `OpenAIClient` | Every server that speaks Chat Completions: OpenAI, Gemini's OpenAI-compatible endpoint, OpenRouter, DeepSeek and other hosts, vLLM, llama.cpp, LM Studio, Ollama's `/v1` |
| `OpenAIClient(responses=True)` | OpenAI's Responses API |
| `OllamaClient` | Ollama's own API, with GPU-minute accounting |

```python
from safe_agent_harness import AnthropicClient, CostBudget, Harness, OpenAIClient, ladder

agent = Harness(
    [OpenAIClient("your-local-model", base_url="http://127.0.0.1:8000/v1",
                  api_key="unused", price=(0, 0)),                     # an open model you run
     OpenAIClient("your-gpt-model", responses=True, effort="low",
                  price=(INPUT, OUTPUT)),                              # dollars per million tokens
     AnthropicClient("claude-sonnet-5-6", effort="medium")],
    tools, route=ladder(), budget=lambda: CostBudget(max_steps=12, max_dollars=2))
```

What each vendor needs, as its own documentation states it [V]:

| Vendor | What to set | Why |
|---|---|---|
| OpenAI | `responses=True` for current reasoning models | Their documentation says recent reasoning models take tools on Chat Completions only with reasoning switched off, and some not at all. Reasoning items come back encrypted and are returned to the model as they came; requests are sent with `store=False`. |
| Gemini | `base_url` of its OpenAI-compatible endpoint; `unsigned=` if a run can move *to* it mid-way | Gemini 3 and later put a thought signature on a tool call and reject the next request without it. The adapter returns it. Tool calls written by another vendor have none, so pass the documented bypass value in `unsigned=`; Google calls that a last resort that lowers quality. |
| OpenRouter | `base_url`, and a `price` as a floor | It reports the cost of each call. The run is charged the larger of that and your `price`, so a reply cannot talk the cost down, and `audit()` can see that the dollar limit works. Its `reasoning_details` are returned unchanged. |
| DeepSeek | `base_url`, `price` | With thinking and tools, its `reasoning_content` must be sent back. The adapter does that for turns with tool calls. |
| Ollama | `OllamaClient(options={"num_ctx": 64000})` or more | Its default context is small for agent work, and a long run is cut short without an error. Its own API gives a tool call no id and matches a result by tool name; the adapter handles both. |
| vLLM | Start the server with tool calling switched on and the parser for your model | Without a parser the server does not return tool calls. Enforcing the argument schema needs strict mode. |
| llama.cpp | A chat template that knows tools; `params={"parallel_tool_calls": True}` if you want several calls a turn | Parallel calls are off unless asked for. |

Things that differ between models and versions, and how each is handled:

- **Prices.** Only Claude prices are built in. For every other model pass `price=(input,
  output)` in dollars per million tokens, or `(0, 0)` for a model you run yourself. Without
  it calls count as $0 and a dollar limit cannot stop them; `audit()` reports
  `P7.model-not-priced`.
- **Settings only some models take.** `params={...}` is sent as given, so a new model's
  setting needs no new release. Effort values differ by model and by API; an unsupported
  one is an error from the provider, traced as `model_failed`.
- **A new model version.** It is a new rung. `RouteMemory` is keyed to the list of model
  names, so changing one starts its learning over: results for the old version are not
  evidence about the new one. Re-run your eval suite on it before it takes real work.
- **Small open models and tool calls.** They sometimes write arguments that are not valid
  JSON. The harness answers "invalid arguments" so the model can try again, and two in a
  row count as trouble for the ladder.
- **Another wire format.** Implement `step(system, messages, tools)` and set `api` to a
  short name. The docstring of `ModelClient` describes the history your client receives.

### What other vendors advise

The same advice appears in OpenAI's, Google's and the open-model makers' own guides, which
is some evidence it is not one vendor's taste:

| Advice | Who says it |
|---|---|
| Start with one agent and the most capable model, set a baseline with evals, then try smaller models | OpenAI's agent guide |
| Keep the active tool list short (under about 20), and merge overlapping tools | OpenAI, Google |
| Validate arguments before running a tool; type them strictly | OpenAI, Google |
| Give a loop a maximum number of rounds or an explicit signal to stop | Google's Agent Development Kit |
| Rate each tool by risk and ask a person before the risky ones | OpenAI's agent guide, Google's kit |
| Make fewer model calls, use plain code where the logic is fixed, and return detailed tool errors | smolagents |
| Constrained decoding gives arguments that parse, not arguments that are right | vLLM |

Where they differ: OpenAI's kit lets the model hand work between agents, while Google's
favours fixed graphs; smolagents prefers actions written as code over JSON tool calls; and
no source read recommends lowering temperature (some newer models ignore or reject it, and
one open model's card warns against greedy decoding).

## When a run changes model: the edge cases

Each row says what the harness does and what is still yours.

| Edge case | What the harness does | Still yours |
|---|---|---|
| The history is in another vendor's format | Keeps one neutral history. Each adapter rebuilds turns written by another provider from their text and tool calls. | Nothing. |
| A provider wants its own state back (thinking blocks, reasoning items, a signature on a tool call) | Keeps what the provider returned and sends it back only to the same API and endpoint. | Gemini 3 and later reject earlier tool calls they did not sign: set `unsigned=` on that rung. A final answer's reasoning is not kept, which one host asks for. |
| Tool-call ids have different rules | Ids are cleaned for Claude; Ollama calls get ids. | A model that needs a fixed id form (vLLM documents nine digits for Mistral's template). |
| Prompt caches are per model | Nothing: a move pays full input price once on the new model. | Keep the ladder short. An effort change on the same model also starts a new cache. |
| The next model has a smaller context window | The call fails, is traced as `model_failed`, and the next model in order is tried (stronger before weaker). | The harness does not measure the window ahead of the call. |
| Tokens are counted differently by each model | The token limit adds up what each provider reports. A server that reports nothing gets a rough count. | A token limit is approximate across vendors. |
| The run flips between two models | It cannot. `ladder()` moves up only, then down at most once, then stays. | A route you write yourself has no such guard. |
| Moving up too early or too late | `up_after=` sets how many signals it takes. | Tasks where the same model passes one run and fails the next: use `up_after=2`. |
| Each model has its own rate limit and outages | `CircuitBreaker` tracks each model by name. | Limits shared across your processes. |
| A setting valid on one model is an error on the next | Each rung is its own client with its own settings. | Nothing. |
| A refusal arrives as a normal reply | Adapters raise `ModelRefused`; the next model is tried. | Nothing. |
| The cheaper model may follow planted instructions more readily | `ladder(down_untrusted=False)` keeps a run that has read untrusted content off the cheaper model. | Measure each rung with your attack cases. Published results disagree on which size resists better. |
| A provider answers with a different model than you named | The Claude adapter prices the model that answered. | `model_step` names the model you configured, not the one that answered, and does not show the effort. |
| The process restarts mid-run | The checkpoint keeps the rung and the moves, and is plain JSON whatever the provider. | Nothing. |
| The memory learns the wrong thing | It needs `min_runs` results before it skips a rung, retries the cheaper rung every tenth time, and ignores runs moved down for money, runs ended by an outage, the kill switch or a rate limit, and runs a backup model answered. | It cannot tell a hard task from a bad run: look at `routes.json` before trusting it. |
| Several processes share one memory file | Each write replaces the file whole, so the file is never half-written. | The last writer wins; counts from another process can be lost. |
| The route itself has a bug | A route that raises or returns nonsense changes nothing and is traced as `route_error`. | Nothing. |

## What the evidence supports

These findings come from a research pass over papers, vendor documentation and open-source
routers. Most figures were read through a page-extraction step and were not re-checked
against the raw pages, so treat each number as a pointer to its source, not as a fact.

**Supported:**

- **A short ladder.** A study of cascade depth found two-model cascades beat the best single
  model, and a third stage did not help in most comparisons [8].
- **Moving up, not sideways or back.** The documented systems avoid flapping by design:
  sticky fallback, upward-only handoff, or one decision per run [10][16][27].
- **Signals from executed checks.** Tests and checks that actually ran are the strongest
  signal [39]. Every published saving depends on how good the "is this good enough" signal
  is [7].
- **Judging cost per finished task**, not per call [15].

**Weak or unsupported:**

- **A model's own confidence.** It is overconfident and only sometimes separates right from
  wrong [43][44]. The ladder does not use it.
- **Agreement between several samples.** Weakly related to being right [42].
- **A model grading its own output.** Judges favour their own generations [45]. Use a
  different model as the judge.
- **Predicting failure from the run so far.** On one coding benchmark this was barely better
  than chance, and the same model passed and failed the same task across runs [9].
- **Tool-error streaks as a signal.** No evidence was found either way. The harness uses
  them because they are free to observe; treat that as judgement.
- **Moving down under budget pressure.** Nothing published was found. It is a cost guard,
  not a claim about quality, which is why it happens once and can be turned off for runs
  that have read untrusted content.
- **Learning from history.** Learned routers work on traffic like their training data and
  fail off it [3][39]. `RouteMemory` is a small table, not a learned router, and needs
  repeated runs before it acts.

Before building a ladder at all, measure the simpler alternative: one capable model at a
lower effort setting. One vendor's own guidance is to sweep effort on a single model first,
because a cascade gives up cache reuse between its models [15].

## Choosing how the work is structured

The model is one choice. The other is the shape of the work. No framework surveyed picks
the shape from the task: LangGraph, the OpenAI Agents SDK, AutoGen, CrewAI, DSPy, Pydantic
AI, smolagents and the Claude Agent SDK leave it to the developer or to the model at run
time.

| Shape | Suits | Cost | How it fails |
|---|---|---|---|
| Single call | Most tasks; no tools, or one lookup done by code first | One call | Cannot act or iterate |
| Chain of fixed steps | Work that always splits into the same steps | One call per step | Rigid when the input does not fit |
| Classify, then route | Distinct categories handled differently | One extra call | Sends the task the wrong way |
| Loop (what `Harness` runs) | Open-ended work with an unknown number of steps | Grows with steps | Errors compound |
| Plan, then execute | Steps knowable up front, calls independent | Fewer model calls than a loop | The plan goes stale |
| Do, then evaluate, then redo | A clear acceptance check exists | At least double | A lenient evaluator |
| Parallel workers | Independent, read-only sub-questions | Many times a single agent | Wasted calls; conflicting writes |
| Search over attempts | Intermediate states can be checked and undone | Many calls | Needs states that can be scored |

More structure is not reliably better. One study of 260 configurations reported multi-agent
results from a large gain on tasks that split cleanly to a large loss on sequential planning
[S9], and another found the benefit shrinks as models improve. A published classifier that
picked a retrieval strategy by predicted complexity was right only about half the time
[S12], so a chooser needs a safe default to fall back to.

## The path from here

Each stage names the signal that says it is worth doing. Stages 1 and 2 have the strongest
support; stage 6 has the weakest.

| Stage | What to build | Do it when | Support |
|---|---|---|---|
| 0. Done | `route=`, `ladder()`, `RouteMemory`, one history, `OpenAIClient` | | |
| 1. Measure | Cost per finished task, per rung and per kind of task, in `process_report`: how often a run moved up, and which rung finished it. Re-run the eval suite on every model change with each harness feature switched off in turn. | You cannot state today's cost per finished task. | Strong |
| 2. Wins inside the loop | A stable, cacheable prompt prefix per rung; parallel tool calls; fewer, clearer tools; compaction of old tool results. A capability record per model that the route view carries: which API it needs, parallel calls, strict arguments, allowed effort values, what state it wants back, cache kind, context window, whether it reports cost. | Cache reads are a small share of input; independent calls run one after another; tool results dominate tokens. | Strong |
| 3. Declared simple shapes | `shape="single"` and `shape="chain"`, declared by the developer and run through the same validate, approve and trace path as the loop, so no shape skips a guard. | Eval tasks that finish in one turn with no tools, or always use the same tool sequence. | Strong in principle; the form is judgement |
| 4. Evaluator and read-only workers | A second pass only when the verifier catches real failures; parallel workers for read-only sub-questions. Writes stay on one thread. | The pass rate is below target and the verifier's rejections are correct; tasks have independent read-only parts. | Moderate |
| 5. A shape hint with a fallback | Cheap rules, not a trained classifier: does it need tools, are the steps known, are there independent parts, is anything irreversible. Fall back to the loop when verification fails, and trace the choice like `model_routed`. | Replaying recorded runs shows it beats "always loop" on cost per finished task at the same pass rate. | Mostly judgement |
| 6. Learned choices | A bandit over rungs with forgetting, seeded from recorded runs; plans or graphs written by the model. | A measured class of failure that stages 1 to 5 cannot fix. | Weak |

Two rules hold at every stage. A route or a shape chooser may pick the cheaper path but
never a less guarded one: approvals, budgets, output checks and the trace sit under every
shape. And every automatic choice is traced with its reason, so a person can see why a run
went the way it did.

## Sources

Opened by the research agents, not by the author of this page, unless marked. "Abstract"
means only the abstract was read.

**Routing and cascades**

- [2] FrugalGPT, full text: https://ar5iv.labs.arxiv.org/html/2305.05176
- [3] RouteLLM: https://arxiv.org/html/2406.18665
- [7] A unified approach to routing and cascading: https://arxiv.org/html/2410.10347
- [8] On the depth of LLM cascades: https://arxiv.org/html/2605.06350
- [9] Hard issue, weak model, or bad run? (abstract): https://arxiv.org/abs/2611.08285
- [10] A vendor's mid-session model cascade: https://kiro.dev/blog/model-cascade/
- [12] LiteLLM routing: https://docs.litellm.ai/docs/routing
- [15] Anthropic, optimising for cost and intelligence: https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence
- [16] Anthropic, server-side fallback: https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback/server-side-fallback
- [18] Anthropic, preserved thinking: https://platform.claude.com/docs/en/build-with-claude/preserved-thinking
- [23] OpenRouter, model fallbacks: https://openrouter.ai/docs/guides/routing/model-fallbacks
- [27] LangChain built-in middleware: https://docs.langchain.com/oss/python/langchain/middleware/built-in
- [29] OpenAI, prompt caching: https://developers.openai.com/api/docs/guides/prompt-caching
- [30] Gemini, thought signatures: https://aistudio.google.com/docs/thought-signatures
- [36] AgentDojo: https://arxiv.org/html/2406.13352
- [37] Indirect prompt injection in the wild (abstract): https://arxiv.org/abs/2604.27202
- [39] Dynamic model routing and cascading, a survey (first half): https://arxiv.org/html/2603.04445
- [42] When LLMs agree, are they right? (abstract): https://arxiv.org/abs/2607.08065
- [43] Can LLMs express their uncertainty? (abstract): https://arxiv.org/abs/2306.13063
- [44] Do small language models know when they're wrong? (abstract): https://arxiv.org/abs/2604.19781
- [45] LLM evaluators recognize and favor their own generations (abstract): https://arxiv.org/abs/2404.13076
- [48] Learning to route LLMs from bandit feedback: https://arxiv.org/html/2510.07429v1

**Shapes of work**

- [S1] Anthropic, building effective agents: https://www.anthropic.com/engineering/building-effective-agents
- [S2] OpenAI, a practical guide to building agents: https://openai.com/business/guides-and-resources/a-practical-guide-to-building-ai-agents/
- [S3] Cognition, don't build multi-agents: https://cognition.com/blog/dont-build-multi-agents
- [S4] LangChain, how and when to build multi-agent systems: https://www.langchain.com/blog/how-and-when-to-build-multi-agent-systems
- [S5] Manus, context engineering for AI agents: https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus
- [S6] ReAct (abstract): https://arxiv.org/abs/2210.03629
- [S7] ReWOO (abstract): https://arxiv.org/abs/2305.18323
- [S8] Why multi-agent systems fail, MAST (abstract): https://arxiv.org/abs/2503.13657
- [S9] Scaling agent systems (abstract): https://arxiv.org/abs/2512.08296
- [S10] AI agents that matter (abstract): https://arxiv.org/abs/2407.01502
- [S11] LangGraph overview: https://docs.langchain.com/oss/python/langgraph/overview
- [S12] Adaptive-RAG: https://arxiv.org/html/2403.14403
- [S13] OpenAI Agents SDK, multi-agent: https://openai.github.io/openai-agents-python/multi_agent/
- [S14] AutoGen, teams: https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/tutorial/teams.html
- [S15] smolagents, building good agents: https://huggingface.co/docs/smolagents/tutorials/building_good_agents

**Vendor documentation [V]** (fetched as full text by the research agent; the request and
reply shapes the adapters use were then checked against the saved pages)

- OpenAI, Chat Completions reference: https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create.md
- OpenAI, function calling: https://developers.openai.com/api/docs/guides/function-calling.md
- OpenAI, migrating to Responses: https://developers.openai.com/api/docs/guides/migrate-to-responses.md
- OpenAI, reasoning: https://developers.openai.com/api/docs/guides/reasoning.md
- OpenAI, a practical guide to building agents: https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf
- Gemini, OpenAI compatibility: https://ai.google.dev/gemini-api/docs/openai.md.txt
- Gemini, thought signatures: https://ai.google.dev/gemini-api/docs/thought-signatures.md.txt
- Google Cloud, thought signatures: https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/thought-signatures
- Gemini, function calling: https://ai.google.dev/gemini-api/docs/function-calling.md.txt
- Agent Development Kit, loop agents: https://adk.dev/agents/workflow-agents/loop-agents/index.md
- Ollama, tool calling: https://docs.ollama.com/capabilities/tool-calling.md
- Ollama, context length: https://docs.ollama.com/context-length.md
- vLLM, tool calling: https://raw.githubusercontent.com/vllm-project/vllm/main/docs/features/tool_calling.md
- llama.cpp, function calling: https://raw.githubusercontent.com/ggml-org/llama.cpp/master/docs/function-calling.md
- OpenRouter, usage accounting: https://openrouter.ai/docs/use-cases/usage-accounting.md
- OpenRouter, reasoning tokens: https://openrouter.ai/docs/guides/best-practices/reasoning-tokens.md
- DeepSeek, thinking mode: https://api-docs.deepseek.com/guides/thinking_mode
- Qwen, function calling: https://qwen.readthedocs.io/en/latest/framework/function_call.html
- smolagents, building good agents: https://huggingface.co/docs/smolagents/main/en/tutorials/building_good_agents.md

**Not verified**

- Nothing was run against a live endpoint of any vendor. Gemini's signature field comes from
  Google Cloud's page, not the page for the public endpoint: confirm it with one real tool
  call before relying on it.
- The shape of a refusal in a Responses reply, which was written from memory of the API.
- That reasoning items carry their encrypted content without being asked. OpenAI's guides
  say so; if your API version does not, pass `params={"include": ["reasoning.encrypted_content"]}`.
- Gemini's stop reasons and usage field names on its OpenAI-compatible endpoint, and the
  error each of Gemini, vLLM and llama.cpp returns when the context is full.
- LM Studio's documentation was not read; it is listed because it serves the same format.

- Any measurement of flapping, of tool-error streaks as a signal, or of moving down under
  budget pressure. None was found, which is not proof none exists.
- OpenAI's official position on replaying reasoning items to a different model.
- The cost of search shapes in calls or tokens.
- No run in this repository's tests calls a real model. The adapters are tested against
  stand-ins built from the documented request and reply shapes.
