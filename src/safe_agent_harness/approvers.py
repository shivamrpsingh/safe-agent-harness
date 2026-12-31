"""P4 approvers for irreversible actions. Every approver fails closed.

An approver is called as `approver(tool, args)`. One that takes a third argument also
receives an `ApprovalRequest`: the task, what the tool does, the recent steps, and how to
undo the action, so a person can decide on evidence.
"""

from __future__ import annotations

import inspect
from typing import Callable

from pydantic import BaseModel, Field

Approver = Callable[..., "bool | str"]


class NotTaken(Exception):
    """A rule used a value that the model sent and the tool does not take."""


class ApprovalRequest(BaseModel):
    """What a person needs to see before saying yes."""

    tool: str
    args: dict
    risk: str = "irreversible"
    description: str = ""                               # what the tool does
    task: str = ""                                      # what the agent was asked to do
    recent: list[str] = Field(default_factory=list)     # the last steps the agent took
    undo: str = ""                                      # how to reverse it, if that is possible
    trace_id: str = ""
    user_id: str = ""                                   # who the work is for
    untrusted: bool = False                             # the run has read text from outside


def accepts_request(fn: Callable) -> bool:
    """True if `fn` takes a third positional argument for the ApprovalRequest."""
    try:
        params = list(inspect.signature(fn).parameters.values())
    except (TypeError, ValueError):
        return False
    if any(p.kind is p.VAR_POSITIONAL for p in params):
        return True
    positional = [p for p in params if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    return len(positional) >= 3


def ask(approver: Callable, tool: str, args: dict, request: ApprovalRequest | None) -> bool | str:
    """Call an approver with or without the request, whichever it accepts.

    Only `True` approves. A string is a no that says why, and the agent is told. Anything
    else, such as a number or the coroutine of an `async def` approver, is a plain no, so a
    mistake in an approver cannot run an irreversible action.
    """
    said = approver(tool, args, request) if accepts_request(approver) else approver(tool, args)
    return said if said is True or isinstance(said, str) else False


def deny_all(tool: str, args: dict, request: ApprovalRequest | None = None) -> bool:
    """Default. Nothing irreversible ever runs."""
    return False


def allow_all(tool: str, args: dict, request: ApprovalRequest | None = None) -> bool:
    """Tests and local development only. Never use in production."""
    return True


def _line(text: str) -> str:
    """One short line: what a task or a tool says must not move the cursor or look like the question."""
    line = " ".join("".join(c if c.isprintable() else " " for c in str(text)).split())
    return line if len(line) <= 500 else line[:500] + "..."


def cli_approver(tool: str, args: dict, request: ApprovalRequest | None = None) -> bool:
    """Ask in the terminal. Anything but 'y' denies. What will run is shown last, next to the answer."""
    lines = [""]
    if request is not None:
        if request.task:
            lines.append(f"  Task:         {_line(request.task)}")
        if request.description:
            lines.append(f"  What it does: {_line(request.description)}")
        for step in request.recent:
            lines.append(f"  Earlier step: {_line(step)}")
        if request.untrusted:
            lines.append("  Careful:      the agent has read text from outside, which may have "
                         "asked for this")
        lines.append(f"  Undo:         {_line(request.undo or 'not stated')}")
    shown = "".join(c if c.isprintable() else repr(c)[1:-1] for c in str(args))      # all of it, however long
    lines.append(f"Approve {tool}({shown})?")
    try:
        answer = input("\n".join(lines) + "\n[y/N] ")
    except EOFError:
        return False
    return answer.strip().lower() == "y"


def rules_of(approver: Approver | None) -> dict:
    """The rules of a `policy_approver`. Your own approver may use that name for anything."""
    rules = getattr(approver, "rules", None)
    return rules if isinstance(rules, dict) else {}


def policy_approver(rules: dict[str, Callable[[dict], bool]],
                    escalate: Approver = deny_all) -> Approver:
    """Auto-approve when a per-tool rule passes, otherwise escalate.

    Example: policy_approver({"refund": lambda a: a["amount"] <= 50}, escalate=cli_approver)

    A rule gets every argument, a missing optional one as its default, which is often None. A rule
    that breaks escalates, and so does one that returns text. When nobody approves, the agent and
    the trace are told what broke, or that text. Decide by a value, not by a name being there:
    `a["total"] is not None` also holds when the total could not be worked out.
    """
    def approve(tool: str, args: dict, request: ApprovalRequest | None = None) -> bool | str:
        rule, why = rules.get(tool), ""
        try:
            said = rule(args) if rule else False
            if said and isinstance(said, str):      # words are a no, as they are from an approver
                why = f"the approval rule for {tool} returned text, and only True approves: {said}"
            elif type(said).__name__ in ("bool", "bool_") and said:         # numpy has a True of its own
                return True
            elif said:                      # an `async def` rule, or a result such as (False, "why")
                why = f"the approval rule for {tool} returned a {type(said).__name__}, and only True approves"
                getattr(said, "close", bool)()      # a coroutine that nobody will run
        except NotTaken as e:
            # after a person's no, do not suggest a way round it
            why = str(e) if escalate is deny_all else str(e).split(". Send")[0]
        except Exception as e:  # noqa: BLE001 - a broken rule escalates, never approves
            why = f"the approval rule for {tool} broke ({type(e).__name__})"    # its text can hold a password
        said = ask(escalate, tool, args, request)
        if said or not why:
            return said
        return why if escalate is deny_all else f"Approval was refused, and {why}"
    approve.rules, approve.escalate = rules, escalate  # type: ignore[attr-defined]  # for the audit
    return approve
