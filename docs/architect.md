# Designing agent systems

Thirty decisions that come up when you design an agent, in five pictures. The rule for each one is in
[the skill's guide](../skills/sarathi/references/architect.md), which your coding agent reads when the
work calls for it. The numbers in the pictures are the entries in that guide.

The order follows the task statements of Anthropic's public exam guide for *Claude Certified Architect
(Foundations)*, v1.2. The text is our own. This project is not endorsed by Anthropic, certifies nobody,
and no agent should sit an exam for a person. Most rules hold for any model; the guide marks those that
are for Claude only.

## 1. Agents and orchestration

A lead agent decides from the stop signal, never from the text. Order is held by a gate, and failure and cost come back from workers as facts.

```mermaid
flowchart TD
    A([Task and how it is accepted]) --> B{Steps known<br/>in advance?}
    B -- yes --> C[Fixed chain in code<br/>1.6]
    B -- no --> D[Lead agent loop<br/>1.1]
    D --> E{Why did the<br/>reply end?}
    E -- it asks for tools --> F{Gate: order,<br/>policy, approval<br/>1.4, 1.5}
    F -- refused, with the reason --> D
    F -- allowed --> G[Tool]
    F -- allowed --> H[Workers: own context,<br/>few tools, full brief<br/>1.2, 1.3]
    G --> I[One format,<br/>source kept<br/>1.5]
    H -- result, failure, cost --> I
    I --> D
    E -- whole answer --> J{Checked against<br/>the full scope}
    C --> J
    J -- gap --> D
    J -- passed --> L([Result with evidence])
    E -- cut off or out of limits --> K([Honest stop<br/>and handoff note])
    M[(Saved run:<br/>resume, note, fork<br/>1.7)] <--> D
```

## 2. Tools and MCP

The model picks by description, so that is where wrong choices are fixed. Every failure says what kind it is.

```mermaid
flowchart TD
    A([Agent role]) --> B[Four or five tools<br/>for that role<br/>2.3]
    M[MCP servers<br/>.mcp.json, secrets by name<br/>2.4] -- only the tools you name,<br/>each with a risk tier --> B
    X[Built-in search,<br/>read, edit<br/>2.5] --> B
    B --> C[Descriptions checked:<br/>thin or look-alike<br/>2.1]
    C --> D[Model picks a tool]
    D --> E{Known tool,<br/>valid arguments?}
    E -- no --> H[Failure with its kind:<br/>transient, validation,<br/>business, permission<br/>2.2]
    E -- yes --> F{Risk and<br/>approval}
    F -- no --> H
    F -- yes --> G[Run, retry what is transient]
    G -- found, or found nothing --> I[Result, untrusted text marked]
    G -- still failing --> H
    H --> D
    I --> D
    D -- answer --> K([Answer with what stayed open])
```

## 3. Configuring the coding tool

What everyone needs is always loaded, the rest loads when it is needed, and what must never happen is enforced.

```mermaid
flowchart TD
    A([Task]) --> B{Clear, small,<br/>easy to undo?<br/>3.4}
    B -- yes --> E[Do it]
    B -- no --> C[Explore in a subagent,<br/>ask questions]
    C --> D[Plan, approved<br/>by a person]
    D --> E
    F[Instruction file:<br/>always loaded<br/>3.1] --> E
    G[Rules by path:<br/>loaded by file<br/>3.3] --> E
    H[Skills and commands:<br/>on demand<br/>3.2] --> E
    I[Deny rules and hooks:<br/>enforced] --> E
    E --> J{Tests and<br/>examples<br/>3.5}
    J -- the exact failure --> E
    J -- pass --> K[CI: no prompts, fixed schema,<br/>limits, fails closed<br/>3.6]
    K --> M[A fresh reviewer:<br/>only new or open findings]
    M --> N([A person decides the merge])
```

## 4. Prompts and output

Criteria and examples settle judgement, a schema settles form, and only a fixable mistake is sent back.

```mermaid
flowchart TD
    A[Criteria: report, leave out,<br/>severity with examples<br/>4.1] --> C[Prompt]
    B[Two to five hard cases,<br/>one near miss<br/>4.2] --> C
    C --> D{Is someone<br/>waiting?}
    D -- yes --> E[Live call]
    D -- no --> F[Batch, matched<br/>by custom_id<br/>4.5]
    E --> G[Schema: nullable, other,<br/>unclear<br/>4.3]
    F --> G
    G --> H{Whole reply?}
    H -- no --> D
    H -- yes --> I{Form and<br/>meaning right?<br/>4.4}
    I -- fixable: send the exact error --> C
    I -- not in the source --> J([Left empty<br/>and reported])
    I -- yes --> K[Second reviewer in a new session:<br/>per file, then across<br/>4.6]
    K --> L([Accepted result])
    K -- dismissals by pattern --> A
```

## 5. Context and reliability

Exact facts live outside the conversation with their source and date. What is missing or contested is shown, not smoothed over.

```mermaid
flowchart TD
    T([Task, and when<br/>to ask a person]) --> C[Lead]
    C -- narrow question --> W[Workers with<br/>their own context<br/>5.4]
    W --> X[Tools: only the<br/>fields that matter<br/>5.1]
    X --> W
    W -- claims, sources, dates,<br/>failures<br/>5.3 --> C
    C <--> F[(Facts, exact,<br/>with source and date<br/>5.1, 5.6)]
    C <--> M[(What is done,<br/>so a restart continues<br/>5.4)]
    C -- policy silent, no progress,<br/>two matches<br/>5.2 --> P[Person]
    P --> C
    C --> S[Report: agreed,<br/>contested, not covered<br/>5.6]
    S --> V{Quotes and<br/>coverage checked}
    V -- gap --> C
    V --> R[Rates by kind,<br/>equal samples to people<br/>5.5]
    R --> Z([Accepted])
```

## Where each part is in code

| Decision | Use | Example |
|---|---|---|
| The loop, honest stops (1.1) | `Harness`, `RunResult.stop_reason`, `unresolved` | [code_agent.py](../examples/code_agent.py) |
| Lead and workers, briefs (1.2, 1.3) | `worker.as_tool(name, description)` | [review_team.py](../examples/review_team.py) |
| Order and tidy results (1.4, 1.5) | `before_tool=`, `after_tool=`, `approver=` | below |
| Splitting a large review (1.6, 4.6) | plain code around `Harness` | [review_team.py](../examples/review_team.py) |
| Resume and fork (1.7) | `checkpoint=`, `resume(note=, fork_to=)` | below |
| Descriptions, errors (2.1, 2.2) | `audit`, `ToolResult(category=, retryable=)` | [code_agent.py](../examples/code_agent.py) |
| MCP tools (2.3, 2.4) | one `Tool` per server tool you allow | [mcp_tools.py](../examples/mcp_tools.py) |
| Search, read, edit (2.5) | four small tools | [code_agent.py](../examples/code_agent.py) |
| Team setup (3.1 to 3.3) | `safe-agent-harness init` | [applying-the-skill.md](applying-the-skill.md) |
| CI review (3.6, 4.1) | a schema, limits, a check that fails closed | [ci/](../examples/ci) |
| Structured output, retries (4.3, 4.4) | `OutputValidator(schema=)`, `verify_retries=`, `Verdict(fixable=)` | [review_team.py](../examples/review_team.py) |
| Facts with sources (5.1, 5.6) | `TaskRecord.confirm(fact, source=, as_of=)` | below |
| Rates by kind, samples (5.5) | `run_evals(min_by_tag=)`, `stratified_sample` | below |

Batches (4.5), plan or go (3.4), refining (3.5) and when to ask a person (5.2) are guidance only: there
is no code for them here.

```python
def tests_first(tool, args, view):              # 1.4: no deploy before the tests passed
    # `ok` is what run_tests says: let it return ToolResult(status="failed") when a test fails
    passed = any(c["tool"] == "run_tests" and c["ok"] for c in view["calls"])
    return None if tool != "deploy" or passed else "run the tests first"

agent = Harness(models, tools, before_tool=tests_first, approver=ask_a_person)
agent.run("dev", "s1", task, checkpoint="run.json")
agent.resume("run.json", note="auth.py and its test changed since you stopped")     # 1.7
agent.resume("run.json", note="try it with a queue instead", fork_to="queue.json")

record.confirm("the timeout is 45 s", source="app.toml:3", as_of="commit 4f2c")     # 5.6
run_evals(make, cases, threshold=.95, min_by_tag={"migration": 1.0})                # 5.5
```
