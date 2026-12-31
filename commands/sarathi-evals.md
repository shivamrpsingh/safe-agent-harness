---
description: Write test cases for an agent, including attacks, and a CI gate that fails below a pass rate. Use before a release or a model change.
argument-hint: "<path to the agent>"
---
What I typed after the command: "$ARGUMENTS"

If those quotes are empty, do not start. Show me the usage block below as it is, then ask me for the path of the agent to write evals for.

Usage: `/sarathi-evals <path to the agent>`

Use it when you are about to release, swap the model, or edit the prompt, and want proof the agent still behaves.

Examples:
- `/sarathi-evals src/agents/support.py`
- `/sarathi-evals agents/`

Otherwise, do this:

Use the sarathi skill, route P10.

Build evals for: $ARGUMENTS

Ask me first, if I have not said: which decision is this suite for (every commit, a model or
prompt change, or a release), and which outcome in the business counts as success?

Write two suites, because one cannot do the job of the other:

1. **Guards**, for every commit. FakeModel scripts: injection, bad arguments, budget, private
   data, denied approvals. Fast and free. A scripted model answers the same whatever the prompt
   says, so a pass here says nothing about the prompt or the model.
2. **Behaviour**, before a model or prompt change and before a release. The real model. At least
   20 cases, mixed as real traffic is mixed, plus the rare kinds that hurt most. Check the final
   state or a fact in the answer, not the wording. Each case needs a known right answer that
   passes. Tag every case (normal, edge, adversarial, privacy, sources) and set max_cost= and
   max_seconds=. Tell me what one run costs before you start it.

Gate the guards with run_evals(threshold=1.0) in CI. For a change, run the behaviour cases three
times on the old and the new version and use compare_evals(old, new): "cannot tell" is not a pass.
Show me the "not measured" line of the summary and say whether it matters here.
