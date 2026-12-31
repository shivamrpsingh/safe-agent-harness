"""Check a configured agent against the pointers, in code.

    report = agent.audit()
    print(report.summary())
    assert report.ok                 # no blocking findings; use this in a test or CI

A finding is `blocking` when the configuration is unsafe as it stands, and `advice` when
something is unfinished. The audit reads the Harness object. It cannot see inside a tool
function, so credentials, sandbox use, and what a tool really does still need a review.
"""

from __future__ import annotations

import math
import re
from difflib import SequenceMatcher
from typing import Any, Iterable, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, Field

from .models import OllamaClient
from .approvers import allow_all, rules_of
from .core import Harness, Risk

# A read tool runs with no approval, so a tool whose name starts with one of these and is
# tagged read is the classic mis-tiering mistake.
WRITE_VERBS = {"send", "delete", "pay", "refund", "charge", "transfer", "remove", "drop",
               "cancel", "publish", "deploy", "write", "update", "create", "post", "execute",
               "purchase", "buy", "email", "merge", "close", "revoke", "grant", "set"}
# Of those, the ones that cannot be taken back without asking somebody.
FINAL_VERBS = {"send", "delete", "pay", "refund", "charge", "transfer", "drop", "publish",
               "purchase", "buy", "email", "revoke"}
# Words that suggest a tool returns content written by someone else.
OUTSIDE = ("fetch", "web", "url", "http", "browse", "scrape", "download", "search", "inbox",
           "email", "file", "document", "retriev", "rag", "page", "crawl")
DEFAULT_SYSTEM = "You are a helpful agent. Use tools when needed."
# Unfinished in dev, unsafe in production: these block there (O1).
PRODUCTION_BLOCKING = {"P7.no-dollar-cap", "P8.no-output-validator", "P9.default-sink",
                       "P9.failures-in-memory"}
RANK = {Risk.READ: 0, Risk.WRITE: 1, Risk.IRREVERSIBLE: 2}


def hosts(model: Any) -> list[str]:
    """The address a model client sends its requests to, when it can be read."""
    client = getattr(model, "client", None)
    # `_client` is the HTTP client inside a provider's own one, which is where Ollama keeps the address
    urls = (getattr(client, "base_url", None), getattr(getattr(client, "_client", None), "base_url", None),
            getattr(model, "host", None))
    read = [at for at in (urlsplit(str(u) if "://" in str(u) else f"//{u}") for u in urls if u) if at.hostname]
    names = [at.hostname for at in read]
    name = str(getattr(model, "name", ""))
    here = bool(names) and names[0] in ("localhost", "127.0.0.1", "::1", "0.0.0.0")
    if names and not names[0].endswith("ollama.com") and (isinstance(model, OllamaClient) and re.search(r"[:-]cloud$", name, re.I)
                                                         or (here or read[0].netloc.endswith(":11434")) and re.search(r":(?:[\w.]+-)?cloud$", name, re.I)):
        names = ["ollama.com"] if here else [*names, "ollama.com"]      # gpt-oss:120b-cloud: Ollama passes the work on
    return list(dict.fromkeys(n for n in names if n))


def outside(harness: Harness, allowed: Iterable[str], where: str = "") -> list[tuple[str, str]]:
    """(id, why) for every model that may send this agent's data to an address not in `allowed`.

    Looks at the backups, at the model of a Judge, and at the worker agents, as they are when the
    agent is built. A model called inside a function of your own is not seen. It proves the
    address, not where the provider then stores the data.
    """
    out, allowed = [], {a.lower() for a in allowed}
    judges = [getattr(check, "model", None) for check in (harness.verifier, harness.monitor)]
    for m in [*harness.models, *(j for j in judges if j is not None)]:
        found, name = hosts(m), str(getattr(m, "name", "?"))
        if not found:
            out.append((f"O3.model-host-unknown:{where}{name}",
                        f"{name} does not say which address it calls. Set `host` on that client."))
        elif wrong := [h for h in found if not any(h == a or h.endswith("." + a) for a in allowed)]:
            out.append((f"O3.model-outside-boundary:{where}{name}",
                        f"{name} sends to {wrong[0]}, which is not in model_hosts."))
        elif re.search(r"(^|[/:])global\.", name):
            out.append((f"O3.model-outside-boundary:{where}{name}",
                        f"{name} is a worldwide profile: the address is allowed, but the work can be done anywhere."))
    for t in harness.tools:
        if t.worker is not None:
            out += outside(t.worker, allowed, f"{where}{t.name}/")
    return out


def _team(harness: Harness, where: str = "") -> list[tuple[str, Harness]]:
    """The agent and every worker below it, each with the end of its finding ids."""
    return [(where, harness)] + [one for t in harness.tools if t.worker is not None
                                 for one in _team(t.worker, f"@{t.name}{where}")]


class Finding(BaseModel):
    id: str                                   # stable, so it can be ignored by name
    pointer: str                              # P1-P10 or R1-R7
    severity: Literal["blocking", "advice"]
    message: str
    fix: str


class AuditReport(BaseModel):
    agent: str = "agent"
    findings: list[Finding] = Field(default_factory=list)

    @property
    def blocking(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "blocking"]

    @property
    def advice(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "advice"]

    @property
    def ok(self) -> bool:
        return not self.blocking

    def summary(self) -> str:
        if not self.findings:
            return f"{self.agent}: no findings."
        lines = []
        for f in sorted(self.findings, key=lambda f: (f.severity != "blocking", f.pointer, f.id)):
            lines.append(f"{f.severity:<8}  {f.id}")
            lines.append(f"          {f.message}")
            lines.append(f"          fix: {f.fix}")
        lines.append(f"{self.agent}: {len(self.blocking)} blocking, {len(self.advice)} advice")
        return "\n".join(lines)


def audit(harness: Harness, ignore: list[str] | tuple[str, ...] = ()) -> AuditReport:
    """Return what is unsafe or unfinished in this agent's configuration."""
    found: list[Finding] = []

    def add(id: str, severity: str, message: str, fix: str) -> None:
        if harness.env == "production" and id in PRODUCTION_BLOCKING:
            severity = "blocking"
        if id not in ignore:
            found.append(Finding(id=id, pointer=id.split(".")[0], severity=severity,
                                 message=message, fix=fix))

    tools = list(harness.tools)
    irreversible = [t for t in tools if t.risk is Risk.IRREVERSIBLE]

    # P1 harness
    if len(harness.models) < 2:
        add("P1.single-model", "advice", "There is one model, so a model outage stops the agent.",
            "Pass a second model in the list as a fallback, inside the same data boundary: a "
            "backup elsewhere sends every prompt there on the first bad day (model_hosts=).")

    # P2 scope
    if harness.system == DEFAULT_SYSTEM or "never" not in harness.system.lower():
        add("P2.no-never-list", "advice",
            "The system prompt does not say what the agent must never do.",
            "State the purpose and a never-do list in system=.")
    if len(tools) > 12:
        add("P2.many-tools", "advice", f"The agent has {len(tools)} tools, which is hard to test.",
            "Remove tools the purpose does not need. If all are needed, give a group of rarely "
            "used ones to a worker agent and pass worker.as_tool(...) instead.")

    # Three letters at a time, so it holds without spaces between words and across endings.
    bags = [{t.description.lower()[i:i + 3] for i in range(len(t.description))} for t in tools]
    for i, t in enumerate(tools):
        # R2 a model picks a tool by its description, so it must say enough to tell tools apart
        if len(t.description.split()) < 8:
            add(f"R2.thin-description:{t.name}", "advice",
                f"{t.name} is described in under 8 words, and a model picks tools by description.",
                "Say what it returns, what its arguments look like, and when to use another tool.")
        for other, its in zip(tools[i + 1:], bags[i + 1:]):
            long = max(len(t.description), len(other.description)) > 400
            if len(bags[i] & its) < (0.8 if long else 0.5) * max(len(bags[i]), len(its)):   # skip the slow look
                continue
            # shortcut: of a long one, all its letters above and only both ends here, or a hundred take most of a minute
            alike = SequenceMatcher(None, *(d if len(d) <= 400 else d[:200] + d[-200:]
                                            for d in (t.description.lower(), other.description.lower())))
            if alike.quick_ratio() > 0.8 and alike.ratio() > 0.8:
                add(f"R2.similar-tools:{t.name},{other.name}", "advice",
                    f"{t.name} and {other.name} have nearly the same description.",
                    "Say in each when to use it and not the other, or merge them.")
        # P3 least privilege: a free-text argument on a tool that changes something
        if t.risk is not Risk.READ:
            for name, field in t.args_model.model_fields.items():
                if name != "idempotency_key" and field.annotation is str and not field.metadata:
                    add(f"P3.unconstrained:{t.name}.{name}", "advice",
                        f"{t.name}.{name} accepts any string.",
                        "Constrain it with Field(pattern=...), max_length=, or an Enum.")
        # P4 risk tiers
        if t.risk is Risk.READ and t.name.split("_")[0].lower() in WRITE_VERBS:
            add(f"P4.read-named-write:{t.name}", "blocking",
                f"{t.name} is tagged read, so it runs with no approval, but its name says it "
                "changes something.",
                "Tag it Risk.WRITE or Risk.IRREVERSIBLE. If it only reads, rename it or "
                "ignore this finding by id.")
        parts = t.name.lower().split("_")       # "email" at the end is a noun: update_email
        if t.risk is Risk.WRITE and not t.undo and (
                parts[0] in FINAL_VERBS or parts[-1] in FINAL_VERBS - {"email"}):
            add(f"P4.write-named-final:{t.name}", "advice",
                f"{t.name} is tagged write, so it runs with no approval, but its name says it "
                "cannot be taken back.",
                "Tag it Risk.IRREVERSIBLE, or set undo= to how your code or the agent reverses it.")
        # P5 input distrust
        # whole words only: "profile" is not "file"
        words = re.findall(r"[a-z]+", f"{t.name} {t.description}".lower())
        if not t.untrusted_output and any(w.startswith(o) for w in words for o in OUTSIDE):
            add(f"P5.untrusted:{t.name}", "advice",
                f"{t.name} looks like it returns content written by someone else.",
                "Set untrusted_output=True so its output is treated as data.")
        # R5 recovery, R6 approval package
        if t.risk is Risk.IRREVERSIBLE:
            if t.reconcile is None:
                add(f"R5.no-reconcile:{t.name}", "advice",
                    f"{t.name} cannot tell whether it already happened, so a lost reply ends "
                    "as 'outcome unknown' for a person to check.",
                    "Add reconcile=fn that asks the external system and returns None if the "
                    "action did not happen. If the service takes an idempotency key, declare "
                    "idempotency_key in the arguments and pass it on.")
            if not t.undo:
                add(f"R6.no-undo:{t.name}", "advice",
                    f"An approver is not told how to reverse {t.name}.",
                    "Set undo= to one sentence on how a person can reverse it.")

    # P4 approvals
    if allow_all in (harness.approver, getattr(harness.approver, "escalate", None)):
        add("P4.allow-all", "blocking", "The approver approves every irreversible action.",
            "Use policy_approver with a human escalate=. allow_all is for tests only.")
    team, seen = _team(harness), []
    for where, agent in team:               # an approver can be shared, so its rules are looked at once
        if any(agent.approver is a for a in seen):
            continue
        seen.append(agent.approver)
        known = {t.name for _, other in team if other.approver is agent.approver for t in other.tools}
        for name in sorted(map(str, set(rules_of(agent.approver)) - known)):
            add(f"P4.rule-for-unknown-tool:{name}{where}", "advice",
                f"The approver has a rule for '{name}', and no tool has that name, so the rule "
                "never applies.",
                "Correct the name, or remove the rule.")
    if irreversible and harness.default_approver:
        add("P4.no-approver", "advice",
            "There is no approver, so every irreversible action will be denied.",
            "Pass approver=policy_approver({...}, escalate=<a human channel>).")

    if irreversible and harness.before_tool is None and any(t.untrusted_output for t in tools):
        add("P5.outside-text-can-act", "advice",
            "The agent reads text from outside and can also do what cannot be undone, so a "
            "planted instruction may reach the approver looking like normal work.",
            "Pass before_tool=fn that refuses or narrows those tools when view['untrusted'] is "
            "true, and have the approver look at request.untrusted.")

    # R7 a worker's own faults, which the lead's settings would otherwise hide
    for t in tools:
        if t.worker is None:
            continue
        for f in audit(t.worker).findings:
            if f.id.startswith("P4.rule-for-unknown-tool"):
                continue                    # looked at above, for the whole team
            if f.severity == "blocking" or f.pointer in ("P3", "P4", "P5", "R5") or "@" in f.id:
                accepted = f.id in t.worker.preflight_ignore        # someone decided that for the worker
                add(f"{f.id}@{t.name}", "advice" if accepted else f.severity, f"In the worker {t.name}: {f.message}", f.fix)

    # P7 limits
    budget = harness.new_budget()
    if budget.max_dollars == math.inf:
        add("P7.no-dollar-cap", "advice", "A run has no spending limit.",
            "Set max_dollars on the budget.")
    unpriced = [m.name for m in harness.models if getattr(m, "price", 0) is None]
    if unpriced and budget.max_dollars != math.inf:
        add("P7.model-not-priced", "advice",
            f"No price is set for {', '.join(unpriced)}, so its calls count as $0 and the "
            "dollar limit cannot stop them.",
            "Pass price=(input, output) in dollars per million tokens; (0, 0) for a local model.")
    if budget.max_steps > 100:              # more than a run gets when no budget is set
        add("P7.many-steps", "advice", f"A run may take {budget.max_steps} steps.",
            "Lower max_steps to a little above what real runs need.")

    # P8 output
    if harness.output_validator is None:
        add("P8.no-output-validator", "advice", "Answers leave the agent unchecked.",
            "Pass output_validator=OutputValidator().")

    # P9 observability
    if harness.tracer.default_sink:
        add("P9.default-sink", "advice", "Traces go only to Python logging.",
            "Pass tracer=Tracer(sink) pointing at a trace backend, or a LiveView.")
    if harness.failures.path is None:
        add("P9.failures-in-memory", "advice", "Failures are kept in memory and lost on exit.",
            "Pass failures=FailureLog('failures.jsonl').")

    # R4 loops, R6 verification
    if not harness.stall_after:
        add("R4.no-stall-stop", "advice", "A run that repeats itself continues until the budget.",
            "Set stall_after=3.")
    if harness.verifier is None:
        add("R6.no-verifier", "advice",
            "Nothing checks the final answer against what was asked.",
            "Pass verifier=fn that returns a Verdict.")
    for check in (harness.verifier, harness.monitor):
        judge = getattr(check, "model", None)
        if judge is not None and getattr(judge, "name", None) in {m.name for m in harness.models}:
            add("O4.judge-is-the-agent", "advice",
                f"{judge.name} judges its own work, and a model tends to favour that.",
                "Give the Judge another model.")
            break

    # O1 environment
    if not harness.env_stated:
        add("O1.env-not-set", "advice",
            "The environment is not stated, so the agent runs with dev rules.",
            "Set AGENT_ENV to dev, staging, or production, or pass env= to the Harness.")

    # O2 service health and fallbacks
    if harness.breaker is None:
        add("O2.no-breaker", "advice",
            "A model or tool that is down is called again on every step of every run.",
            "Pass breaker=CircuitBreaker().")
    for t in tools:
        if not t.fallback:
            continue
        backup = harness.tools.get(t.fallback)
        if backup is None:
            add(f"O2.fallback-missing:{t.name}", "blocking",
                f"{t.name} falls back to '{t.fallback}', which is not a registered tool.",
                "Register the fallback tool or remove fallback=.")
        elif RANK[backup.risk] > RANK[t.risk]:
            add(f"O2.fallback-riskier:{t.name}", "advice",
                f"When {t.name} ({t.risk.value}) fails, the agent runs {backup.name} "
                f"({backup.risk.value}), which can do more.",
                "Fall back to a tool of the same or a lower risk tier.")

    # O4 live evaluation
    if harness.monitor is not None and harness.reviewer is None:
        add("O4.monitor-without-reviewer", "advice",
            "The monitor can suggest corrections, but nothing can approve them, so none "
            "is ever applied.",
            "Pass reviewer=fn, for example LiveView().reviewer.")

    return AuditReport(agent=harness.name, findings=found)
