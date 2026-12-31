"""The page a team needs when it takes over an agent (Professional guide, 6.3).

The first half is written from the agent's own configuration, so it cannot drift from the code
unnoticed: `safe-agent-harness handoff agent.py --check` fails in CI when it no longer matches.
The second half is for what only people know. It is never rewritten, and the check fails while a
line of it is still open.
"""

from __future__ import annotations

from typing import Any

from .approvers import allow_all, cli_approver, deny_all, rules_of
from .audit import hosts
from .core import Budget, CircuitBreaker, Harness, RateLimiter, Risk, SessionMemory, Tool
from .guards import redact

START = "<!-- written by safe-agent-harness handoff: changes here are lost -->"
END = "<!-- end of the written part: everything below is yours -->"
OPEN = "TO FILL"

STOPS = {
    "completed": "Nothing. Read `unresolved` and `fallbacks`: a finished run can still name open points.",
    "budget": "Look at the trace for a loop first. Raise the limit only if real work needs it.",
    "stalled": "The same call gave the same result several times. Fix that tool or its description.",
    "rate_limited": "One user sent too much. Check that it is a person, then the limit.",
    "disabled": "Somebody set the kill switch. Ask who and why before you clear it.",
    "output_rejected": "The answer held something it must not. Find where it came from: a tool result or the prompt.",
    "verification_failed": "The work is not accepted. Read the reasons in the trace and check the result by hand.",
    "error": "Read the failure log. If every model failed, check the provider and the key.",
    "truncated": "The reply was cut off or refused. Raise max_tokens, or look at what was asked.",
    "empty_reply": "The model said nothing. If it repeats, move to the backup model.",
    "preflight": "The configuration is not safe for production. Run the audit; do not switch it off.",
}

PEOPLE = f"""
## What only people know

- Owner, and the team that takes it over: {OPEN}
- On call, and how to reach them: {OPEN}
- Who approves, at what hours, and what happens when nobody answers: {OPEN}
- How to stop it, and when that was last tried: {OPEN}
- How to go back to the last good version (prompt, model, code): {OPEN}
- Where keys, traces and failures are kept, and for how long: {OPEN}
- What was promised to users, and how it is measured: {OPEN}
- What was assumed (volume, region, kind of data, the date each model retires): {OPEN}
"""


def _who(fn: Any) -> str:
    for known, says in ((deny_all, "nobody: it is refused"), (allow_all, "**nobody: it always goes through**"),
                        (cli_approver, "a person at the terminal")):
        if fn is known:
            return says
    return f"`{getattr(fn, '__name__', type(fn).__name__)}`"


def decides(h: Harness, t: Tool) -> str:
    """Who lets this tool run."""
    first = "a rule in code, then " if h.before_tool else ""
    if t.risk is not Risk.IRREVERSIBLE:
        return first + "the model"
    if h.default_approver:
        return first + _who(deny_all)
    rules, beyond = rules_of(h.approver), getattr(h.approver, "escalate", None)
    if beyond is None or not isinstance(getattr(h.approver, "rules", None), dict):      # your own approver
        return first + _who(h.approver)
    return first + (f"the approval rule, else {_who(beyond)}" if t.name in rules else _who(beyond))


def _table(head: list[str], rows: list[list[str]]) -> list[str]:
    def line(cells: list[str]) -> str:
        return "| " + " | ".join(" ".join(str(c).split()).replace("|", "\\|") for c in cells) + " |"
    return [line(head), "|" + "---|" * len(head), *(line(r) for r in rows), ""]


def written(h: Harness) -> str:
    """The half that comes from the configuration. The same agent always gives the same text."""
    names = [m.name for m in h.models]
    out = [START, "", f"# Taking over `{h.name}`", "", f"For the environment **{h.env}**.", "",
           "What it is told to be:", "", *(f"> {line}" for line in h.system.strip().splitlines()), "",
           "## Models, in the order they are tried", ""]
    out += _table(["Model", "Address", "When it is down"], [
        [f"`{m.name}`", ", ".join(hosts(m)) or "not known",
         f"`{names[i + 1]}` answers, and `fallbacks` says so" if i + 1 < len(names) else
         "nothing is left: runs end with `error`"] for i, m in enumerate(h.models)])

    def down(t: Tool) -> str:
        if t.risk is Risk.WRITE:
            other = h.tools.get(t.fallback) if t.fallback else None
            return "not repeated; when no answer came back, the agent is told it may have happened" + (
                "" if other is None else f"; `{t.fallback}` is used" if other.risk is Risk.READ
                else f"; `{t.fallback}` only if it surely did not happen")
        if t.risk is Risk.IRREVERSIBLE:
            return ("the harness asks the other system whether it happened" if t.reconcile else
                    "**a person must check whether it happened**")
        return f"`{t.fallback}` is used" if t.fallback else "tried 3 times, then reported as failed"

    out += ["## Tools", ""]
    out += _table(["Tool", "Risk", "Who decides", "How to undo it", "When it fails"], [
        [f"`{t.name}`" + (" (a worker agent)" if t.worker else "")
         + (f" (switched off in {h.env})" if t.envs and h.env not in t.envs else ""), t.risk.value, decides(h, t),
         t.undo or ("" if t.risk is Risk.READ else "not stated"), down(t)] for t in h.tools])

    limits = h.new_budget().limits() if isinstance(h.new_budget(), Budget) else {}
    out += ["## Limits of one run", ""]
    out += _table(["Limit", "Value"], [[k.replace("max_", "").replace("_", " "), "none" if v is None else f"{v:,.15g}"]
                                       for k, v in limits.items()])
    kept = [("Answers waiting for approval and keys already used", True),
            ("Conversations", type(h.memory) is SessionMemory), ("Rate limits", type(h.rate) is RateLimiter),
            ("Which services are paused", type(h.breaker) is CircuitBreaker)]
    out += ["## Lost when the process restarts", "",
            *(f"- {what}" + ("" if ours else ": kept by your own class, not known here") for what, ours in kept
              if what != "Which services are paused" or h.breaker is not None),
            "- So run one instance for each session, or a second one can repeat an action. A run started with "
            "`checkpoint=` can be continued.", "",
            "## How a run can end, and what to do first", ""]
    out += _table(["`stop_reason`", "First action"], [[f"`{k}`", v] for k, v in STOPS.items()])
    report = h.audit()
    out += ["## What the audit says", "",
            *([f"- {f.severity}: `{f.id}`. {f.message}" + (" **Accepted.**" if f.id in h.preflight_ignore else "")
               for f in sorted(report.findings, key=lambda f: (f.severity != "blocking", f.id))] or ["- Nothing."]), "",
            f"Failures are written to: {h.failures.path or 'memory only, lost on restart'}", "", END]
    return redact("\n".join(out))[0]


def page(h: Harness, before: str = "") -> str:
    """The whole page. What people wrote below the mark in `before` is kept."""
    _, mark, theirs = before.partition(END)
    if before.strip() and not mark:
        raise ValueError("this page has no mark between the two halves, so what people wrote cannot be told apart")
    return written(h) + (theirs if mark else "\n" + PEOPLE)


def problems(h: Harness, page: str) -> list[str]:
    """Why this page cannot be relied on. Empty when it can."""
    now, _, theirs = page.partition(END)
    out = [] if now + END == written(h) else [
        "the written part no longer matches the agent: run handoff again and read what changed"]
    return out + [f"still open: {line.strip(' -').split(':')[0]}" for line in theirs.splitlines() if OPEN in line]
