"""Core harness: Agent = Model + Harness.

The model proposes actions. The harness validates, gates, sandboxes, limits,
traces, and fails honestly.
"""

from __future__ import annotations

import contextvars
import copy
import hashlib
import inspect
import json
import logging
import math
import os
import random
import re
import threading
import time
import uuid
from collections import defaultdict, deque
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field, fields, is_dataclass, replace
from decimal import Decimal
from enum import Enum
from functools import partial
from pathlib import Path
from types import GeneratorType
from typing import Any, Callable, Literal, Protocol, get_type_hints

from pydantic import AliasPath, BaseModel, ConfigDict, Field, RootModel, TypeAdapter, ValidationError, create_model
from pydantic_core import to_jsonable_python

from .approvers import ApprovalRequest, Approver, NotTaken, allow_all, ask
from .checks import CHECK_TOOL, said as judge_result
from .guards import OutputRejected, redact, redact_values, scan_injection, wrap_tool_output

log = logging.getLogger("safe_agent_harness")

# The run that is going in this thread. A run started inside one of its tools is its child.
_CURRENT: contextvars.ContextVar[str] = contextvars.ContextVar("sarathi_run", default="")
# The budgets of the runs that are open here, outermost first: a wait in one is a wait for all that called it.
_CHARGING = threading.Lock()
_JOB: contextvars.ContextVar[str] = contextvars.ContextVar("sarathi_job", default="")         # the run that started it all: a lead's, also in its workers
_KEYS: contextvars.ContextVar[Any] = contextvars.ContextVar("sarathi_keys", default=None)       # those of the run that called this one
_ASKER: contextvars.ContextVar[str] = contextvars.ContextVar("sarathi_asker", default="")
# whether the agent that called this one had read text from outside
_OUTSIDE: contextvars.ContextVar[bool] = contextvars.ContextVar("sarathi_outside", default=False)
_OPEN: contextvars.ContextVar[tuple] = contextvars.ContextVar("sarathi_budgets", default=())


def _waited(since: float) -> None:
    """Time spent waiting for a person is taken off the clock of this run and of every run that called it."""
    with _CHARGING:                             # helpers may wait in several threads
        for budget in _OPEN.get():
            budget.waited(since)


KILL_SWITCH_ENV = "AGENT_KILL_SWITCH"


def _killed() -> bool:
    """Anything but an empty value or a plain no stops the agent, so `true` works as well as 1."""
    return os.getenv(KILL_SWITCH_ENV, "").strip().lower() not in ("", "0", "false", "no", "off")


ENV_VAR = "AGENT_ENV"
ENVS = ("dev", "staging", "production")


def current_env(value: str | None = None) -> str:
    """The environment this process runs in: dev, staging, or production (O1).

    Read from `AGENT_ENV`, and dev when that is not set. Any other value is an error, so a
    typo cannot turn production rules off.
    """
    env = (value or os.getenv(ENV_VAR) or "dev").strip().lower()
    env = {"prod": "production", "development": "dev", "local": "dev", "test": "dev",
           "stage": "staging"}.get(env, env)
    if env not in ENVS:
        raise ValueError(f"unknown environment '{env}': use one of {', '.join(ENVS)}")
    return env


# ---------------------------------------------------------------- P9 tracing
class MemorySink:
    """Collects events in memory. Useful for tests and evals."""

    def __init__(self) -> None:
        self.events: list[dict] = []

    def __call__(self, record: str) -> None:
        self.events.append(json.loads(record))

    def of(self, kind: str) -> list[dict]:
        return [e for e in self.events if e["event"] == kind]


def _cut(text: str, keep: int) -> str:
    """The start of a text. Masked first and cut after, so half an address at the cut is not left readable."""
    return redact(text)[0][:keep]


class Tracer:
    """Emits one JSON line per event. Point `sink` at Langfuse, OTel, etc.

    Events are redacted before they reach the sink, so traces hold no emails, card numbers,
    or keys. Pass `redact=False` only for a sink that is allowed to hold them.
    """

    def __init__(self, sink: Callable[[str], None] | None = None, redact: bool = True):
        self.default_sink = sink is None
        self.sink = sink or (lambda line: log.info(line))
        self.redact = redact
        self.detail = "standard"    # "lite" keeps arguments, results, and answers out of events

    def event(self, trace_id: str, kind: str, **data: Any) -> None:
        if self.detail == "lite":
            data = {k: v for k, v in data.items() if k not in ("args", "result", "answer", "key", "resource_id", "log_ref", "reasons")}
            if "tool" in data:
                data.pop("error", None)     # a tool's error text can quote what it was given
            if kind in ("approval_denied", "tool_blocked"):
                data.pop("reason", None)    # a rule can quote it too
            if data.get("unresolved"):      # which tool and what kind, not what it was given
                data["unresolved"] = [_which(str(u)) for u in data["unresolved"]]
            if "planned" in data:
                data["planned"] = [{k: v for k, v in p.items() if k != "args"}
                                   for p in data["planned"]]
        ids = {k: data.pop(k) for k in ("parent",) if k in data}   # an id is not text to scrub
        if self.redact:
            data = redact_values(data)
        rec = {"ts": round(time.time(), 3), "trace_id": trace_id, "event": kind, **data, **ids}
        try:
            self.sink(json.dumps(rec, default=str))
        except Exception as e:  # noqa: BLE001 - a full disk must not end a run in which something was paid
            log.error("the trace sink failed, and this event is lost: %s: %s", kind, type(e).__name__)

    def cut(self, text: str, keep: int) -> str:
        return _cut(text, keep) if self.redact else text[:keep]


def _which(open_item: str) -> str:
    """An open item without the arguments and the words of a tool that it may quote."""
    name = re.match(r"[\w-]+(?=:| \{)", open_item)
    at, kind = max((open_item.rfind(k), k) for k in (       # the last one: a call quoted before it may hold another
        TWICE, MAYBE, "approval denied", "outcome unknown", "the last call did not succeed"))
    kind = kind if at >= 0 else "left something open"
    return f"{name[0] if name else 'the run'}: {kind}"


def _private(path: str, flags: int) -> int:
    """Open a file that only this account may read, for what a run was given and did."""
    return os.open(path, flags, 0o600)


class FailureLog:
    """Feedback loop. Keeps failures in memory, optionally appends to a file."""

    def __init__(self, path: str | None = None, env: str = "", redact: bool = True):
        self.path, self.items, self.env, self.redact = path, [], env, redact

    def record(self, trace_id: str, where: str, error: str, context: dict,
               task: str = "") -> None:
        item = {"ts": round(time.time(), 3), "env": self.env, "trace_id": trace_id,
                "where": where, **(redact_values if self.redact else dict)(
                    {"error": error, "context": context, "task": task})}
        self.items.append(item)
        if self.path:
            try:
                with open(self.path, "a", opener=_private) as f:
                    f.write(json.dumps(item, default=str) + "\n")
            except OSError as e:
                log.error("the failure log could not be written: %s", e)


# ---------------------------------------------------------------- memory
def _names(field: Any) -> list[tuple]:
    """Every other name a value of this field can be given under, each as the path to it."""
    also = getattr(field.validation_alias, "choices", [field.validation_alias])
    return [tuple(a.path) if isinstance(a, AliasPath) else (a,) for a in (field.alias, *also) if a]


def _put(box: Any, path: tuple, value: Any) -> Any:
    """`box` with `value` at `path`: dicts for names and lists for positions, as the model sent it."""
    step, *rest = path
    if isinstance(step, int):
        box = list(box) if isinstance(box, list) else []
        at = step if step >= 0 else len(box)        # "the last one" is shown after the others
        box += [None] * (at + 1 - len(box))
        box[at] = _put(box[at], tuple(rest), value) if rest else value
    else:
        box = dict(box) if isinstance(box, dict) else {}
        box[step] = _put(box.get(step), tuple(rest), value) if rest else value
    return box


# what pydantic hands the tool for an `Iterable` or `Generator`: checked only while it is read, once
# and what a validator of your own may return
_LAZY = (type(TypeAdapter(Iterable[int]).validate_python([])), GeneratorType, map, filter, zip)


class _Items(Iterator):
    """An `Iterable` argument that was checked already. The tool reads it as it always did; whoever
    only looks at it reads `items`, and leaves the tool everything."""

    def __init__(self, items: list):
        self.items, self._left = items, iter(items)

    def __next__(self) -> Any:
        return next(self._left)


def _keep(value: Any, seen: dict | None = None) -> Any:
    """Make every read-once argument one that can be looked at first, and touch nothing else.
    Used again before each reader, so each starts from the first item."""
    seen = {} if seen is None else seen         # an object can point back at itself
    if isinstance(value, (*_LAZY, _Items)):
        return _Items([_keep(v, seen) for v in (value.items if isinstance(value, _Items) else value)])
    if id(value) in seen:
        return seen[id(value)][1]
    seen[id(value)] = value, value              # holding it keeps its id from being used again
    if isinstance(value, tuple):
        new = [_keep(v, seen) for v in value]
        if any(a is not b for a, b in zip(new, value)):
            seen[id(value)] = value, type(value)(*new) if hasattr(value, "_fields") else tuple(new)
        return seen[id(value)][1]
    if isinstance(value, dict):
        parts, put = list(value.items()), value.__setitem__
    elif isinstance(value, (list, deque)):
        parts, put = list(enumerate(value)), value.__setitem__
    elif isinstance(value, BaseModel):
        parts, put = list(value.__dict__.items()), value.__dict__.__setitem__       # frozen ones too
        _keep(value.model_extra, seen)
    elif is_dataclass(value) and not isinstance(value, type):
        parts = [(f.name, getattr(value, f.name, None)) for f in fields(value)]
        put = partial(object.__setattr__, value)
    else:
        return value
    for name, part in parts:
        new = _keep(part, seen)
        if new is not part:
            put(name, new)
    return value


class _Unused(str):
    """Stands where the model sent a name that changes nothing, and for a computed field that
    broke. A person can print it, whole or
    shortened; a rule that compares it raises. With the sent value there, a made-up
    `approved: true` would count. A rule that passes because a name is there at all trusts the
    model, whatever is shown."""

    def __new__(cls, name: str, broke: str = ""):
        self = super().__new__(cls, f"(could not be worked out: {broke})" if broke
                               else "(sent, but the tool does not take this)")
        self.name, self.broke = name, broke
        return self

    def __getnewargs__(self) -> tuple:
        return self.name, self.broke

    def _decide(self, *_: Any) -> Any:
        raise NotTaken(f"'{self.name}' could not be worked out for this call ({self.broke})." if self.broke else
                       f"'{self.name}' is not an argument of this tool. Send the call again without it.")

    __eq__ = __ne__ = __lt__ = __le__ = __gt__ = __ge__ = __contains__ = _decide  # type: ignore[assignment]
    __bool__ = __len__ = __iter__ = __getitem__ = __hash__ = __int__ = __float__ = _decide  # type: ignore[assignment]
    startswith = endswith = lower = upper = casefold = strip = split = _decide  # type: ignore[assignment]


def _with_sent(view: Any, given: dict, model: type[BaseModel]) -> Any:
    """The view, plus every name the model sent that validation did not keep, where it was sent.
    One the tool does take, under another name or changed on the way, has the value that was sent;
    one that changes nothing holds an `_Unused`."""
    left: list[tuple[dict, tuple, Any]] = []        # where it is shown, where it was sent, its value

    def walk(view: Any, given: Any, path: tuple) -> Any:
        if isinstance(view, dict) and isinstance(given, dict):
            out = {}
            for k, v in view.items():
                # a value is shown under all its names, and was sent under one of them
                name = k if k in given else None
                if name is None and isinstance(v, (dict, list)) and v:
                    name = next((o for o in given if o in view and _same(view[o], v, v)), None)
                out[k] = walk(v, given.get(name), (*path, name))
            if all(isinstance(k, str) for k in view):
                left.extend((out, (*path, k), v) for k, v in given.items() if k not in view)
            return out
        if type(view) in (list, tuple) and isinstance(given, (list, tuple)):
            return type(view)(walk(v, given[i] if i < len(given) else None, (*path, i)) for i, v in enumerate(view))
        return view

    out = walk(view, given, ())
    counts = _counts(model, given, list(dict.fromkeys(path for _, path, _ in left)))
    for box, path, value in left:
        box[path[-1]] = value if path in counts else _Unused(path[-1])
    return out


class _Odd:
    """Nonsense put under a name to see where it comes out."""

    def __repr__(self) -> str:
        return "(odd one out)"


def _counts(model: type[BaseModel], given: dict, paths: list[tuple]) -> set[tuple]:
    """Which of these names the tool takes: those without which, or with nonsense in which, the
    call is another one. When that cannot be told, because the check does not repeat, all of
    them, so what was sent is shown."""
    tries = 0

    def without(gone: set[tuple], odd: list[tuple] = []) -> Any:  # noqa: B006 - only read
        first = once(gone, odd)         # a lookup that failed once is no difference between two calls
        return once(gone, odd) if "(could not be worked out: " in str(first) else first

    def once(gone: set[tuple], odd: list[tuple]) -> Any:
        nonlocal tries
        tries += 1
        less = copy.deepcopy(given)
        for path in gone:
            at = less
            for step in path[:-1]:
                at = at[step]
            del at[path[-1]]
        for path in odd:
            at = less
            for step in path[:-1]:
                at = at[step]
            at[path[-1]] = _Odd()
        try:
            args = _keep(model(**less))
            return [_will_run(args, plain=True), _will_run(args.__pydantic_private__ or {}, plain=True)]
        except Exception:  # noqa: BLE001 - it does not even fit without them
            return None

    if not paths:
        return set()
    whole, again, gone = without(set()), without(set()), set()
    if whole is None or again is None:
        return set(paths)

    def drop(names: list[tuple]) -> None:
        # shortcut: a validator that takes very many extra names stops this after 200 checks, and
        # the rest count; ask the schema instead if a validator ever costs much
        if tries < 200 and _same(without(gone | set(names)), whole, again) \
                and _same(without(gone, names), whole, again):      # sent, and equal to the default
            gone.update(names)
        elif len(names) > 1:
            drop(names[:len(names) // 2])
            drop(names[len(names) // 2:])

    drop(paths)
    return set(paths) - gone


def _same(a: Any, whole: Any, again: Any) -> bool:
    """Is `a` the same call as `whole`? What differs between two equal calls (a new id, the time)
    is not looked at, unless the nonsense of `_counts` comes out there."""
    if isinstance(whole, dict) and isinstance(again, dict) and whole.keys() == again.keys():
        return isinstance(a, dict) and a.keys() == whole.keys() and all(_same(a[k], whole[k], again[k]) for k in whole)
    if isinstance(whole, list) and isinstance(again, list) and len(whole) == len(again):
        return isinstance(a, list) and len(a) == len(whole) and all(map(_same, a, whole, again))
    broke = isinstance(whole, _Unused)
    if broke == isinstance(again, _Unused) and (broke or isinstance(a, _Unused)):
        return broke and isinstance(a, _Unused)
    if broke or isinstance(again, _Unused) or whole != again:       # one that breaks now and then is new each time
        return repr(_Odd()) not in str(a)
    return type(a) is type(whole) and a == whole


def _will_run(value: Any, plain: bool = False, inside: tuple = ()) -> Any:
    """What a call will really do: each checked value under its name and all its aliases, defaults
    and hidden fields included, at every depth. A rule sees the same value whichever name it reads,
    and never one the model wrote beside it, not even a key that the tool does not take. The real
    value, not what a serializer makes of it. `plain` is for people and policies: text, numbers,
    lists and dicts only."""
    if id(value) in inside:
        return "(itself)"
    inside += (id(value),)
    if isinstance(value, RootModel):
        return _will_run(value.root, plain, inside)
    if isinstance(value, _Items):
        return _will_run(value.items, plain, inside)
    if plain and isinstance(value, Iterator):       # an open file, say: turning it into text would read it
        return f"({type(value).__name__})"
    if isinstance(value, BaseModel) or is_dataclass(value) and not isinstance(value, type):
        kind = type(value)
        model = isinstance(value, BaseModel)
        known = kind.model_fields if model else getattr(kind, "__pydantic_fields__", {})
        worked_out = getattr(getattr(kind, "__pydantic_decorators__", None), "computed_fields", {})
        taken = {*known, *worked_out, *(p[0] for f in known.values() for p in _names(f) if len(p) == 1),
                 *(f.serialization_alias for f in known.values())}
        for name in (value.model_extra or {}) if model else ():
            if name in taken:       # the tool can pass on either value, and only one can be shown
                raise NotTaken(f"'{name}' names an argument that has another value or another name here. "
                               "Send each argument once, under the name in the schema.")
        out = _will_run(value.model_extra or {}, plain, inside) if model else {}
        def read(n: str) -> Any:
            if model and n in value.__dict__:
                return value.__dict__[n]
            try:
                return getattr(value, n)
            except Exception as e:  # noqa: BLE001 - a computed field that breaks must not stop the call
                return _Unused(n, type(e).__name__)
        real = {n: _will_run(read(n), plain, inside)
                for n in (*(known if model else (f.name for f in fields(value))), *worked_out)}
        for name, info in known.items():
            for path in _names(info) if name in real else ():    # an InitVar is not kept
                out = _put(out, path, real[name])
        out.update(real)
        return out
    if isinstance(value, dict):
        return {k if isinstance(k, str) or not plain else next(iter(to_jsonable_python({k: 0}, fallback=str))):
                _will_run(v, plain, inside) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset, deque)):
        shown = [_will_run(v, plain, inside) for v in value]
        if plain or isinstance(value, (list, deque)) or any(isinstance(v, BaseModel) for v in value):
            return shown
        return value if isinstance(value, (set, frozenset)) else tuple(shown)
    if plain and isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    # only where the number is exactly the amount: anything else stays text, and a rule that
    # compares it fails and asks a person
    if plain and isinstance(value, Decimal) and value.is_finite() and abs(value) < 10**15 \
            and Decimal(repr(float(value))) == value:
        return int(value) if value == int(value) else float(value)
    return to_jsonable_python(value, fallback=str) if plain and not isinstance(value, _Unused) else value


NOT_DONE = "it did not happen"
DUPLICATE = "ERROR: duplicate idempotency_key"
USED = "its key was used before, so it was not sent"
TWIN = "the same one was sent before with another key, so this one was not sent"
UNKNOWN = re.compile(r"outcome unknown \(idempotency_key (.+)\)$", re.S)
MAYBE = "it may have happened: no answer came back"
TWICE = "it may have happened twice: the first call got no answer, and the second worked"


# By name, because each HTTP library has its own. The first list holds only names that surely mean
# "never connected"; every other connection error may have been cut off after it was sent.
NOT_SENT = re.compile(r"connecttimeout|(?<!dis)connecterror|connectorerror|connectionrefused|newconnection"
                      r"|endpointconnection|nameresolution|pooltimeout", re.I)
CUT_OFF = re.compile(r"timeout|connection|disconnect|chunkedencoding|payloaderror|(read|write|protocol)error|incompleteread", re.I)


def _ran(out: Any) -> Any:
    """A coroutine that nobody awaits is not a result."""
    if inspect.iscoroutine(out):
        out.close()
        raise NotExecuted("it is async, so it did not run: write it as a plain function")
    if inspect.isawaitable(out):
        raise RuntimeError("it returned something to wait for, so its result was not seen")
    return out


def _no_answer(e: Exception) -> bool:
    """The call was sent and nothing came back, so it may have happened."""
    if isinstance(e, TransientError):
        return True
    name = type(e).__name__
    if NOT_SENT.search(name):
        return False
    if isinstance(e, (TimeoutError, ConnectionError)) or CUT_OFF.search(name) or _answered(e, 408, 502, 504, 524):
        return True
    return isinstance(e.__cause__, Exception) and _no_answer(e.__cause__)       # raise ... from the timeout


def _own(user_id: str, session_id: str) -> str:
    """The name a conversation is kept under. Two users may pick the same session id."""
    return json.dumps([user_id, session_id])


class SessionMemory:
    """Bounded history of each user's session. Swap for Redis in multi-instance setups.

    The harness passes one name made of the user and the session, so nobody is shown
    another user's conversation. To put an earlier conversation in, or to read one:
    `memory.history(SessionMemory.key(user_id, session_id))`.
    """

    @staticmethod
    def key(user_id: Any, session_id: Any) -> str:
        return _own(str(user_id), str(session_id))

    def __init__(self, max_turns: int = 20):
        self._store: dict[str, deque] = defaultdict(lambda: deque(maxlen=max_turns))

    def history(self, session_id: str) -> list[dict]:
        return list(self._store[session_id])

    def add(self, session_id: str, message: dict) -> None:
        self._store[session_id].append(message)


# ---------------------------------------------------------------- P7 limits
class BudgetExceeded(Exception):
    pass


@dataclass
class Budget:
    """Step, token, time, dollar, and GPU-minute cap. Also exported as CostBudget.

    A budget is the stop for a run that will not end by itself: a model that keeps calling
    tools, or a task that costs more than it is worth. The defaults are set so that ordinary
    work does not reach them: 100 model turns and one hour of the run's own time, with no cap
    on tokens or money. Set a tighter one where the agent is made:
    `Harness(models, tools, budget=lambda: Budget(max_steps=12, max_dollars=2))`.

    `max_seconds` counts the time a run was active. Time between a checkpoint and a later
    `resume()` does not count, and neither does time spent waiting for a person to approve.
    """

    max_steps: int = 100
    max_tokens: float = math.inf
    max_seconds: float = 3600.0
    max_dollars: float = math.inf
    max_gpu_minutes: float = math.inf
    steps: int = 0
    tokens: int = 0
    dollars: float = 0.0
    gpu_minutes: float = 0.0
    started: float = field(default_factory=time.time)
    # What agents working for this one spent. Kept apart, so adding up runs counts it once.
    helper_tokens: int = 0
    helper_dollars: float = 0.0
    helper_gpu_minutes: float = 0.0

    _waits = ()                 # when it waited for a person, as (from, until); none overlap

    def charge(
        self,
        tokens: int = 0,
        *,
        dollars: float = 0.0,
        gpu_minutes: float = 0.0,
        count_step: bool = True,
        helper: bool = False,
    ) -> None:
        if helper:
            self.helper_tokens += tokens
            self.helper_dollars += dollars
            self.helper_gpu_minutes += gpu_minutes
        else:
            self.steps += count_step
            self.tokens += tokens
            self.dollars += dollars
            self.gpu_minutes += gpu_minutes
        if self.steps > self.max_steps:
            raise BudgetExceeded(f"step limit {self.max_steps} reached")
        if self.tokens + self.helper_tokens > self.max_tokens:
            raise BudgetExceeded(f"token limit {self.max_tokens} reached")
        if time.time() - self.started > self.max_seconds:
            raise BudgetExceeded(f"time limit {self.max_seconds}s reached")
        if self.dollars + self.helper_dollars > self.max_dollars:
            raise BudgetExceeded(f"dollar limit {self.max_dollars} reached")
        if self.gpu_minutes + self.helper_gpu_minutes > self.max_gpu_minutes:
            raise BudgetExceeded(f"gpu-minute limit {self.max_gpu_minutes} reached")

    def snapshot(self) -> dict:
        data = {
            "max_steps": self.max_steps,
            "max_tokens": self.max_tokens,
            "max_seconds": self.max_seconds,
            "max_dollars": self.max_dollars,
            "max_gpu_minutes": self.max_gpu_minutes,
            "steps": self.steps,
            "tokens": self.tokens,
            "dollars": self.dollars,
            "gpu_minutes": self.gpu_minutes,
            "started": self.started,
            "helper_tokens": self.helper_tokens,
            "helper_dollars": self.helper_dollars,
            "helper_gpu_minutes": self.helper_gpu_minutes,
            "elapsed": max(0.0, time.time() - self.started),
        }
        for key in ("max_tokens", "max_dollars", "max_gpu_minutes"):
            if data[key] == math.inf:
                data[key] = None
        return data

    @classmethod
    def restore(cls, data: dict) -> Budget:
        values = dict(data)
        elapsed = values.pop("elapsed", None)
        for key in ("max_tokens", "max_dollars", "max_gpu_minutes"):
            if key in values and values[key] is None:
                values[key] = math.inf
        budget = cls(**values)
        if elapsed is not None:          # the clock restarts now, less the time already used
            budget.started = time.time() - elapsed
        return budget

    def limits(self) -> dict:
        """The caps, for trace events. Unlimited caps are None."""
        return {"max_steps": self.max_steps,
                "max_tokens": None if self.max_tokens == math.inf else self.max_tokens,
                "max_seconds": self.max_seconds,
                "max_dollars": None if self.max_dollars == math.inf else self.max_dollars}

    def waited(self, since: float) -> None:
        """Take the time since `since` off the clock: waiting for a person is not the run's time.
        Helpers may wait at the same moment, and a second is taken off only once."""
        now, before = time.time(), self._waits
        both = [(a, b) for a, b in before if b > since]
        self.started += max(0.0, now - since - sum(b - max(a, since) for a, b in both))
        self._waits = [w for w in before if w not in both] + [(min([since, *(a for a, _ in both)]), now)]


CostBudget = Budget


class RateLimiter:
    """Sliding window per user. Swap for Redis in multi-instance setups."""

    def __init__(self, limit: int = 10, window: float = 60.0):
        self.limit, self.window = limit, window
        self._hits: dict[str, deque] = defaultdict(deque)

    def allow(self, user_id: str) -> bool:
        now, hits = time.time(), self._hits[user_id]
        while hits and now - hits[0] > self.window:
            hits.popleft()
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        return True


# ---------------------------------------------------------------- P3/P4 tools
class Risk(str, Enum):
    READ = "read"
    WRITE = "write"
    IRREVERSIBLE = "irreversible"


class ToolResult(BaseModel):
    """A structured tool result (R2). Return it from a tool instead of a bare string.

    `status` separates a real failure from an environment failure, so a test database that
    never started is not mistaken for a bad fix. `log_ref` points at the full logs.
    From an irreversible tool, "failed" says that the action did not happen. When you do not
    know, return "environment_failure" or let the error out: then it is not sent again blindly.
    """

    status: Literal["ok", "failed", "environment_failure"] = "ok"
    # Why it failed, so the agent picks the right next move. "Searched and found nothing" is
    # not a failure: that is status "ok" with an empty list in `data`.
    category: Literal["transient", "validation", "business", "permission"] | None = None
    retryable: bool | None = None       # could the very same call work later?
    summary: str = ""
    resource_id: str | None = None      # what was created or changed
    log_ref: str | None = None          # where the full output is stored
    data: dict | None = None
    unresolved: list[str] | None = None  # what is still open; the run reports it to its caller


class _Work(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task: str = Field(min_length=1, description=(
        "The whole work package: the goal, what is in and out of scope, what is already known, "
        "and what to return. The worker sees nothing else."))


KEY_HELP = ("A unique key for this one intended action, for example 'refund-A1-1'. Use the same "
            "key if you retry the same action. Never reuse it for a different action.")


@dataclass
class Tool:
    name: str
    description: str
    args_model: type[BaseModel]
    fn: Callable[[BaseModel], Any]
    risk: Risk = Risk.READ
    fallback: str | None = None
    untrusted_output: bool = False  # P5: True for web, files, email, RAG
    dollars: float = 0.0
    gpu_minutes: float = 0.0
    # R5: asks the external system whether an irreversible action already happened.
    # Return None if it did not, or a description of what exists if it did. Look it up by the key:
    # an order can have two refunds. A tool with an `idempotency_key` argument is given the key.
    reconcile: Callable[[BaseModel], Any] | None = None
    undo: str = ""  # how to reverse the action; shown to the approver
    envs: tuple[str, ...] = ()  # O1: environments the tool may run in; empty means all
    worker: Any = field(default=None, repr=False)   # the agent behind this tool, set by as_tool

    def __post_init__(self) -> None:
        for f in filter(None, (self.fn, self.reconcile)):
            _runs(self.name, f)

    def takes_key(self) -> bool:
        """True when the args model declares idempotency_key itself."""
        return "idempotency_key" in self.args_model.model_fields

    def spec(self) -> dict:
        schema = self.args_model.model_json_schema()
        if self.risk is Risk.IRREVERSIBLE:
            # The model can only send a key it has been told about.
            own = schema.get("properties", {})
            schema = {**schema, "properties": {**own, "idempotency_key": {
                "description": KEY_HELP, **own.get("idempotency_key", {"type": "string", "minLength": 4})}},
                "required": [*(r for r in schema.get("required", []) if r != "idempotency_key"), "idempotency_key"]}
        return {"name": self.name, "description": self.description, "input_schema": schema}


class ToolRegistry:
    def __init__(self, tools: list[Tool] | None = None):
        self._tools: dict[str, Tool] = {}
        for t in tools or []:
            self.register(t)

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"tool '{tool.name}' already registered")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def specs(self) -> list[dict]:
        return [t.spec() for t in self._tools.values()]

    def __iter__(self):
        return iter(self._tools.values())


def _model_from_signature(fn: Callable) -> type[BaseModel]:
    """Build the args model from a function's typed parameters."""
    try:
        hints = get_type_hints(fn, include_extras=True)
    except Exception:  # noqa: BLE001 - fall back to the raw annotations
        hints = dict(getattr(fn, "__annotations__", {}))
    fields: dict[str, Any] = {}
    for name, param in inspect.signature(fn).parameters.items():
        if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
            raise TypeError(f"tool '{fn.__name__}': name every parameter; *args and **kwargs "
                            "cannot be validated")
        if name not in hints:
            raise TypeError(f"tool '{fn.__name__}': give parameter '{name}' a type, so its "
                            "value can be validated before the tool runs")
        default = ... if param.default is param.empty else param.default
        fields[name] = (hints[name], default)
    title = "".join(part.title() for part in fn.__name__.split("_")) + "Args"
    # An argument the tool does not have is refused: dropped in silence, a typo changes the call.
    return create_model(title, __config__=ConfigDict(extra="forbid"), **fields)


def _runs(name: str, f: Callable) -> None:
    """Refuse a function that does nothing when it is called."""
    if any(map(inspect.iscoroutinefunction, (f, getattr(f, "__call__", None)))) or inspect.isasyncgenfunction(f):
        raise TypeError(f"tool '{name}': an async function would never be awaited here. Write a plain "
                        "function, for example one that calls asyncio.run")
    if any(map(inspect.isgeneratorfunction, (f, getattr(f, "__call__", None)))):
        raise TypeError(f"tool '{name}': nothing in a function with `yield` runs until someone reads it. "
                        "Return the whole result")


def tool(name: str | Callable | None = None, description: str | None = None,
         args_model: type[BaseModel] | None = None, *,
         risk: Risk = Risk.READ, fallback: str | None = None,
         untrusted_output: bool = False, dollars: float = 0.0,
         gpu_minutes: float = 0.0, reconcile: Callable[[BaseModel], Any] | None = None,
         undo: str = "", envs: tuple[str, ...] = ()) -> Any:
    """Turn a function into a Tool.

    From a typed function, where the name, description, and argument schema come from the
    function itself and it is called with keyword arguments:

        @tool(risk=Risk.WRITE)
        def set_status(order_id: Annotated[str, Field(pattern=r"^[A-Z]\\d+$")], status: str):
            \"\"\"Set an order's status.\"\"\"

    Or with an explicit model, where the function receives the model instance:

        @tool("lookup", "Look up an order", LookupArgs)
        def lookup(args): ...
    """
    def build(fn: Callable, tool_name: str | None) -> Tool:
        tool_name = tool_name or fn.__name__
        text = description or (inspect.getdoc(fn) or "").strip()   # all of it: it is how a model picks
        if not text:
            raise ValueError(f"tool '{tool_name}' needs a description: pass one, or give the "
                             "function a docstring")
        if args_model is not None:
            return Tool(tool_name, text, args_model, fn, risk, fallback, untrusted_output,
                        dollars, gpu_minutes, reconcile, undo, tuple(envs))
        _runs(tool_name, fn)
        model = _model_from_signature(fn)

        def call(args: BaseModel) -> Any:
            return fn(**{field: getattr(args, field) for field in model.model_fields})

        call.__wrapped__ = fn  # type: ignore[attr-defined]
        return Tool(tool_name, text, model, call, risk, fallback, untrusted_output,
                    dollars, gpu_minutes, reconcile, undo, tuple(envs))

    if callable(name):                      # bare @tool
        return build(name, None)
    return lambda fn: build(fn, name)


# ---------------------------------------------------------------- P1 retry
class TransientError(Exception):
    """Raise for timeouts, 429s, 5xx: things that may pass.

    A read is tried again. A tool that changes something is not, because a timeout does not
    say whether the change happened. Raise NotExecuted when it surely did not.
    """


def _answered(error: Exception, *codes: int) -> bool:
    """The service answered with one of these HTTP codes, in the forms the usual clients
    raise it, also as the cause of another error."""
    return any(getattr(at, name, None) in codes for e in (error, error.__cause__)
               for at in (e, getattr(e, "response", None))
               for name in ("status_code", "status", "code"))


def _access_refused(error: Exception) -> bool:
    """The caller may not do this."""
    return (any(isinstance(e, PermissionError) for e in (error, error.__cause__))
            or _answered(error, 401, 403))


class NotExecuted(Exception):
    """Raise from a tool when the action definitely did not happen.

    For an irreversible tool this frees the idempotency key, so the same call can be
    retried. Any other exception leaves the outcome unknown.
    """


class Stalled(Exception):
    """The run repeated the same tool call with the same result and made no progress."""


class _Paused(NotExecuted, TransientError):
    """The breaker is open, so nothing was sent."""


def call_with_retry(fn: Callable[[], Any], attempts: int = 3, base: float = 0.5,
                    told: Callable[[int, Exception], None] = lambda attempt, error: None) -> Any:
    for i in range(attempts):
        try:
            return fn()
        except TransientError as e:
            if i == attempts - 1:
                raise
            told(i + 1, e)
            time.sleep(base * (2 ** i) + random.uniform(0, base))


class CircuitBreaker:
    """Stops calling a model or tool that keeps failing (O2).

    After `threshold` failures in a row the name is skipped for `cooldown` seconds, so every
    run does not wait on a service that is down. Then one call is let through to test it.
    State is per process: with several instances, each learns on its own.
    """

    def __init__(self, threshold: int = 5, cooldown: float = 30.0):
        self.threshold, self.cooldown = threshold, cooldown
        self._fails: dict[str, int] = defaultdict(int)
        self._opened: dict[str, float] = {}

    def is_open(self, name: str) -> bool:
        opened = self._opened.get(name)     # after the cooldown, one call goes through as a test
        return opened is not None and time.time() - opened < self.cooldown

    def record(self, name: str, ok: bool) -> None:
        if ok:
            self._fails.pop(name, None)
            self._opened.pop(name, None)
            return
        self._fails[name] += 1
        if self._fails[name] >= self.threshold:
            self._opened[name] = time.time()

    def state(self) -> dict[str, int]:
        """Names that are failing, with their count of failures in a row."""
        return dict(self._fails)


# ---------------------------------------------------------------- models
class ModelClient(Protocol):
    name: str

    def step(self, system: str, messages: list[dict], tools: list[dict]) -> dict:
        """Return {"text": str, "tool_calls": [{"id","name","input"}], "tokens": int, "raw": Any}

        Optional keys: "dollars", "gpu_minutes", and "stop", the reason the reply ended. A
        reason that is not in WHOLE means it may not be a whole answer, so the harness does not act on it.

        The history is kept in one form for every provider, so a run can move between them.
        A client that sets `api` (a short name for its wire format) gets that form: a turn
        with tool calls is {"role": "assistant", "content": text, "tool_calls": [...],
        "api": the api of the client that wrote it, "raw": what that client returned as
        "raw"}, and tool results are {"role": "user", "content": [{"type": "tool_result",
        "tool_use_id", "content"}, ...]}. It should replay "raw" only for its own `api`.
        A client without `api` gets "raw" (or the text) as the content, as before 0.7.
        """


OLD_FAILURE = re.compile(r"ERROR|DENIED|BLOCKED|OUTCOME UNKNOWN|"
                         r'(?:<tool_output [^>]*>\s*)?\{"status": ?"(?:failed|environment_failure)"')


def _keyless(raw_args: Any) -> Any:
    """What a call asks for, without the key: the same work sent again with another key reads the same."""
    return {k: v for k, v in raw_args.items() if k != "idempotency_key"} if isinstance(raw_args, dict) else raw_args


def finished_calls(messages: list[dict]) -> list[dict]:
    """Every tool call that has a result, in order: tool, args, ok, and the text it returned."""
    done = []
    for m, after in zip(messages, messages[1:]):    # by place: some servers reuse call ids
        blocks = after.get("content") if m.get("tool_calls") else None
        for c, b in zip(m.get("tool_calls") or [],
                        [b for b in blocks if b.get("type") == "tool_result"]
                        if isinstance(blocks, list) else []):
            text = str(b["content"])
            failed = b.get("is_error")
            if failed is None:          # saved before 0.7, when only the text said so
                failed = bool(OLD_FAILURE.match(text))
            done.append({"tool": c["name"], "args": c.get("input"), "ok": not failed, "result": text})
    return done


def _plain(raw: Any) -> Any:
    """What a provider returned, as plain JSON, so a checkpoint can hold it."""
    if isinstance(raw, list):
        return [_plain(x) for x in raw]
    dump = getattr(raw, "model_dump", None)
    return dump(mode="json", exclude_unset=True) if dump else raw


def _legacy(messages: list[dict]) -> list[dict]:
    return [{"role": "assistant", "content": m.get("raw") or m["content"]}
            if "tool_calls" in m else m for m in messages]


# Why a reply can end without being whole. A client may pass its provider's own word for it.
UNFINISHED = {
    "max_tokens": "was cut off at its output limit",
    "length": "was cut off at its output limit",
    "model_context_window_exceeded": "was cut off: the conversation filled the context window",
    "pause_turn": "was paused by the provider before it finished",
    "server_timeout": "was cut off by the provider's time limit",
    "schema_enforcement_failed": "never matched the schema it was asked for",
}

# The words providers use for a whole reply. Any other word means it is not known to be whole.
WHOLE = {"", "end_turn", "stop", "stop_sequence", "tool_use", "tool_calls", "function_call", "completed", "complete",
         "finished", "done", "eos", "eos_token", "end_of_text", "tool_call", "success", "succeeded"}


def unfinished(stop: Any) -> str:
    """Why this reply is not whole, or nothing. `stop` is what the model client returned."""
    word = str(stop or "").rsplit(".", 1)[-1].lower().removeprefix("finish_reason_")
    return "" if word in WHOLE else UNFINISHED.get(word, f"ended with '{str(stop)[:60]}', which does not say that it is whole")


StopReason = Literal["completed", "budget", "stalled", "rate_limited", "disabled",
                     "output_rejected", "verification_failed", "error",
                     "truncated", "empty_reply", "preflight"]


class RunResult(BaseModel):
    answer: str
    trace_id: str
    steps: int
    cost: float
    gpu_minutes: float
    status: Literal["ok", "degraded"]
    stop_reason: StopReason = "completed"                # why the loop ended
    unresolved: list[str] = Field(default_factory=list)  # denied, unknown, or failed checks
    verified: bool | None = None                         # None when no verifier is set
    artifact: str | None = None                          # what the verifier checked
    fallbacks: list[str] = Field(default_factory=list)   # O2: backups that served this run
    routes: list[str] = Field(default_factory=list)      # each move to another model, and why
    corrections: int = 0                                 # O4: approved corrections applied
    env: str = "dev"


class Verdict(BaseModel):
    """What a verifier or monitor returns (R6, O4). `artifact` names the version checked.

    `suggestion` is one instruction for the agent. From a monitor it becomes a correction
    that a reviewer must approve before the agent sees it. `tokens` and `dollars` are what
    the check itself cost; they are charged to the run's budget.
    """

    passed: bool
    reasons: list[str] = Field(default_factory=list)
    fixable: bool = True    # False: another try cannot help, as when the source lacks the fact
    artifact: str | None = None
    score: float | None = None
    suggestion: str = ""
    tokens: int = 0
    dollars: float = 0.0
    about: str = ""     # what the check is about: "task", "model", "system", or "sdlc"
    undecided: bool = False     # the check could not tell; `passed` is False then
    judge: str = ""     # which judge and wording said so, when a model did


class Correction(BaseModel):
    """A change of course suggested during a run, waiting for a reviewer (O4)."""

    id: str
    text: str
    reasons: list[str] = Field(default_factory=list)
    task: str = ""
    trace_id: str = ""


class Lessons:
    """Corrections a reviewer approved, kept for later runs (O4).

    Only approved text is stored, so nothing a tool or a web page wrote reaches the next
    run's instructions without a person reading it first.
    """

    def __init__(self, path: str | Path | None = None, keep: int = 10):
        self.path, self.keep = (Path(path) if path else None), keep
        self.items: list[str] = []
        if self.path and self.path.is_file():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                try:
                    self.items.append(str(json.loads(line)["text"]))
                except (ValueError, KeyError, TypeError):
                    continue                # a blank or half-written line

    def add(self, text: str, task: str = "") -> None:
        text = _cut(" ".join(text.split()), 300)
        if not text or text in self.items:
            return
        self.items.append(text)
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"ts": round(time.time(), 3), "text": text,
                                    "task": _cut(task, 200)}) + "\n")

    def render(self) -> str:
        if not self.items:
            return ""
        return ("Corrections a reviewer approved in earlier runs. Apply them where they fit:\n"
                + "\n".join(f"- {t}" for t in self.items[-self.keep:]))


Verifier = Callable[[str, dict], "bool | Verdict"]
Monitor = Callable[[dict], "bool | Verdict | None"]
Route = Callable[[dict], Any]       # see routing.py: picks the model for the next step
Reviewer = Callable[[Correction], "bool | str | None"]
# before_tool(tool, args, view) returns None to let the call go on, or the reason it may not.
# `view` has the task, the user, the environment, `untrusted` (the run has read text from
# outside), and `calls`: every finished call of this run, in order. Compare an argument with
# view["user_id"], never with an id the model supplied.
BeforeTool = Callable[[str, dict, dict], "str | None"]
AfterTool = Callable[[str, dict, Any], Any]     # (tool, args, result) -> the result to use


@dataclass
class _Keys:
    """One customer's idempotency keys, in every conversation. Agents that work for a lead use the lead's."""

    seen: set[str] = field(default_factory=set)                 # confirmed
    submitted: dict[str, dict] = field(default_factory=dict)    # sent, not confirmed
    sent: set[str] = field(default_factory=set)                 # every key that was ever submitted here
    held: dict[str, Any] = field(default_factory=dict)          # the run that is acting on it now
    did: dict[str, tuple[str, str]] = field(default_factory=dict)       # the job that used a confirmed key, and for what, in this process

    def take(self, saved: dict, *owners: str) -> None:
        """What a checkpoint knows of this customer, also when another process wrote it."""
        for own in owners:
            seen, sent = (saved.get("seen") or {}).get(own) or (), (saved.get("submitted") or {}).get(own) or {}
            self.seen.update(seen)
            self.submitted.update({k: v for k, v in sent.items() if k not in self.seen})
            self.sent.update(sent)

    def open(self, note: str) -> bool:
        """Whether this open point still stands: not when it is about a payment sent from here and settled since. One that
        another agent sent, with keys of its own, is not ours to settle."""
        m = UNKNOWN.search(note)
        return not m or m[1] in self.submitted or m[1] not in self.sent and m[1] not in self.seen


@dataclass
class _Run:
    """The state of one run, including a step that is still in flight."""

    trace_id: str
    user_id: str
    session_id: str
    task: str
    messages: list
    budget: Budget
    done: list[str]
    checkpoint: Path | None = None
    calls: list | None = None            # tool calls of the step in flight
    results: list = field(default_factory=list)
    unresolved: list[str] = field(default_factory=list)
    verify_attempts: int = 0
    verified: bool | None = None
    artifact: str | None = None
    last_call: str = ""
    repeats: int = 0
    fallbacks: list[str] = field(default_factory=list)
    corrections: int = 0
    rung: int | None = None              # the model `route` chose; None before the first step
    routes: list[str] = field(default_factory=list)
    moves: list[dict] = field(default_factory=list)
    trouble: list[str] = field(default_factory=list)    # reasons to move up, since the last move
    bad_calls: int = 0                   # calls in a row that were not valid
    missed: list[int] = field(default_factory=list)     # which of `done` did not work, or nobody knows
    untrusted: bool = False              # the run has read a tool marked untrusted_output
    failed_result: bool = False          # the call being run ended in a failure
    over: Exception | None = None        # the cost of the last call passed a limit
    at: int = -1                         # the call of this reply that was begun last
    began: bool = False                  # it was let in: from here on it is saved, also when it stops
    going: dict | None = None            # the write that was sent and has not answered yet
    told: str = ""                       # resume(note=), given once the step in flight is done
    keys: _Keys = field(default_factory=_Keys)
    asker: str = ""                      # who the work is for: the user, also inside a worker
    job: str = ""                        # the run that started it all: its own, or that of the lead
    system: str = ""                     # the system prompt, fixed when the run starts
    notes: str = ""                      # the notes inside it

    def note(self, item: str) -> None:
        if item not in self.unresolved:
            self.unresolved.append(item)


# ---------------------------------------------------------------- harness
class Harness:
    def __init__(self, models: list[ModelClient], tools: ToolRegistry, *,
                 approver: Approver | None = None,
                 system: str = "You are a helpful agent. Use tools when needed.",
                 output_validator: Callable[[str], str] | None = None,
                 budget: Callable[[], Budget] = Budget,
                 rate_limiter: RateLimiter | None = None,
                 memory: SessionMemory | None = None,
                 tracer: Tracer | None = None,
                 failures: FailureLog | None = None,
                 retry_base: float = 0.5,
                 stall_after: int | None = None,
                 verifier: Verifier | None = None,
                 verify_retries: int = 0,
                 record: Any = None,
                 name: str = "agent",
                 env: str | None = None,
                 breaker: CircuitBreaker | None = None,
                 monitor: Monitor | None = None,
                 reviewer: Reviewer | None = None,
                 max_corrections: int = 2,
                 lessons: Lessons | None = None,
                 preflight_ignore: list[str] | tuple[str, ...] = (),
                 route: Route | None = None,
                 before_tool: BeforeTool | None = None,
                 after_tool: AfterTool | None = None,
                 model_hosts: list[str] | tuple[str, ...] | None = None):
        if not models:
            raise ValueError("at least one model is required")
        if isinstance(model_hosts, str):
            raise ValueError("model_hosts is a list of addresses, for example ['api.openai.com']")
        self.models, self.tools, self.system = models, tools, system
        self.name = name                        # shown in traces and the live view
        # O1: the model is told the environment only when someone stated it, so an unset
        # variable in production is never described to it as "dev".
        self.env_stated = bool(env or os.getenv(ENV_VAR))
        self.env = current_env(env)
        if self.env == "production" and approver is allow_all:
            raise ValueError("allow_all approves every irreversible action; it cannot be "
                             "used in production")
        self.before_tool = before_tool          # P4: a rule that can refuse a call, with a reason
        self.after_tool = after_tool            # R2: puts a result into one form for the model
        self.route = route                      # picks the model for each step; None = the first
        self.breaker = breaker                  # O2: skip a model or tool that keeps failing
        self.monitor = monitor                  # O4: checks the work after each tool step
        self.reviewer = reviewer                # O4: approves a correction before it is used
        self.max_corrections = max_corrections
        self.lessons = lessons                  # O4: approved corrections, kept for later runs
        self.preflight_ignore = tuple(preflight_ignore)
        self._preflight: list[str] | None = None
        self.default_approver = approver is None
        self.approver: Approver = approver or (lambda name, args: False)  # deny by default
        self.output_validator = output_validator
        self.new_budget = budget
        self.rate = rate_limiter or RateLimiter()
        self.memory = memory or SessionMemory()
        self.tracer = tracer or Tracer()
        self.failures = failures or FailureLog()
        self.failures.env = self.failures.env or self.env
        self.retry_base = retry_base
        self.stall_after = stall_after          # R4: stop after N identical calls and results
        self.verifier = verifier                # R6: checks the answer against the contract
        self.verify_retries = verify_retries    # times to send the agent back with the reasons
        self.record = record                    # R3: a TaskRecord shown to the model each step
        self._keys: dict[str, _Keys] = {}       # by user
        if model_hosts is not None:             # O3: no model may send this work anywhere else
            from .audit import outside
            wrong = outside(self, [h.lower() for h in model_hosts])
            if wrong:
                raise ValueError(" ".join(why for _, why in wrong))

    # P1 / P4 of the reel: graceful degradation
    def degrade(self, trace_id: str, reason: str, done: list[str]) -> str:
        self.tracer.event(trace_id, "degraded", reason=reason)
        summary = "; ".join(done[-3:]) if done else "nothing yet"
        if len(done) > 3:
            summary = f"{len(done)} actions, last: {summary}"
        return (f"I couldn't fully complete this ({reason}). "
                f"Completed so far: {summary}. Reference: {trace_id}")

    def _retry(self, run: _Run, fn: Callable[[], Any], **what: str):
        def told(n: int, e: Exception) -> None:
            said = {"attempt": n, "error": self.tracer.cut(f"{type(e).__name__}: {e}", 300), **what}
            if "tool" in what:
                self.tracer.event(run.trace_id, "tool_retry", **said)
            else:
                self.tracer.event(run.trace_id, "model_retry", **said)
        return call_with_retry(fn, base=self.retry_base, told=told)

    def _charge(self, run: _Run, tokens: int = 0, **kw: Any) -> None:
        """Charge this run, and every run it is working for: a lead's limit covers its helpers."""
        over = None
        with _CHARGING:                         # helpers may run in several threads
            for b in {id(b): b for b in (run.budget, *_OPEN.get())}.values():
                try:
                    # a Budget of your own may not know the word `helper`: then a helper's steps are left out
                    known = inspect.signature(b.charge).parameters
                    any_word = any(p.kind is p.VAR_KEYWORD for p in known.values())
                    helps = b is not run.budget and ("helper" in known or any_word)
                    if not tokens and kw == {"count_step": False} and not ("count_step" in known or any_word):
                        continue                # only a look, which a budget like that would count as a step
                    b.charge(tokens, **{**kw, **({"helper": True} if helps else {} if b is run.budget else {"count_step": False})})
                except BudgetExceeded as e:
                    over = over or e
        if over:
            raise over

    def _mark(self, name: str, ok: bool) -> None:
        if self.breaker is not None:
            self.breaker.record(name, ok)

    def _skip(self, name: str) -> bool:
        return self.breaker is not None and self.breaker.is_open(name)

    def _allowed(self, t: Tool) -> bool:
        return not t.envs or self.env in t.envs

    def _instructions(self) -> str:
        return self.system + (f"\n\nEnvironment: {self.env}." + (
            " Actions here reach real users and real data." if self.env == "production" else "")
            if self.env_stated else "")

    def _notes(self) -> str:
        found = (source.render() for source in (self.record, self.lessons) if source is not None)
        return "\n\n".join(filter(None, found))

    def _system(self) -> str:
        return "\n\n".join(filter(None, (self._instructions(), self._notes())))

    # ------------------------------------------------------------ choosing the model
    def _rungs(self) -> list[str]:
        """A name for each model. The same model at two efforts is two rungs."""
        return [m.name + (f"@{m.effort}" if getattr(m, "effort", None) else "")
                for m in self.models]

    def _route_view(self, run: _Run) -> dict:
        b = run.budget

        def used(n: float, cap: float) -> float | None:
            return None if not cap or cap == math.inf else min(n / cap, 1.0)

        return {"task": run.task, "step": b.steps + 1, "models": self._rungs(),
                "current": run.rung, "trouble": list(run.trouble), "moves": list(run.moves),
                "untrusted": run.untrusted,
                "budget": {"steps": used(b.steps, b.max_steps),
                           "tokens": used(b.tokens, b.max_tokens),
                           "dollars": used(b.dollars, b.max_dollars),
                           "seconds": used(time.time() - b.started, b.max_seconds)}}

    def _trouble(self, run: _Run, why: str) -> None:
        if self.route is not None and len(run.trouble) < 20:
            run.trouble.append(_cut(why, 160))

    def _pick(self, run: _Run) -> list:
        """Ask `route` which model takes this step. A broken route changes nothing."""
        names, now = self._rungs(), run.rung or 0
        try:
            out = self.route(self._route_view(run))
            choice, why = out if isinstance(out, tuple) else (out, "")
            if isinstance(choice, str):
                choice = names.index(choice)
            if choice is None:
                choice = now
            if isinstance(choice, bool) or not isinstance(choice, int) \
                    or not 0 <= choice < len(names):
                raise ValueError(f"no such model: {choice!r}")
        except Exception as e:  # noqa: BLE001 - a routing bug must not stop the work
            self.tracer.event(run.trace_id, "route_error", error=f"{type(e).__name__}: {e}")
            choice, why = now, ""
        step = run.budget.steps + 1
        if run.rung is None:
            if choice:                      # the run starts above the cheapest model
                self.tracer.event(run.trace_id, "model_routed", frm=None, to=names[choice],
                                  direction="start", why=str(why) or "route", step=step)
        elif choice != now:
            why = str(why) or "route"
            run.moves.append({"frm": now, "to": choice, "why": why, "step": step})
            run.routes.append(f"{names[now]}->{names[choice]}: {why}")
            self.tracer.event(run.trace_id, "model_routed", frm=names[now], to=names[choice],
                              direction="up" if choice > now else "down", why=why, step=step)
            run.trouble, run.bad_calls = [], 0
            run.repeats, run.last_call = 0, ""      # the new model starts with a clean slate
        run.rung = choice
        # if the chosen model is down, a stronger one is tried before a weaker one
        return self.models[choice:] + self.models[:choice][::-1]

    def _model_step(self, run: _Run) -> tuple[dict, str]:
        # Fixed for the run: a prompt that changes on the way is paid for in full at every step,
        # and some models refuse to go on. What the agent notes now is already in its history.
        if not run.system:
            run.notes, run.system = self._notes(), self._system()
        system = run.system
        specs = [t.spec() for t in self.tools if self._allowed(t)]
        last: Any = "every model is paused after repeated failures"
        order = self._pick(run) if self.route is not None else self.models
        for model in order:
            if self._skip(f"model:{model.name}"):
                self.tracer.event(run.trace_id, "model_skipped", model=model.name)
                continue
            try:
                history = run.messages if getattr(model, "api", None) else _legacy(run.messages)
                asked = time.time()
                out = self._retry(run, lambda: model.step(system, history, specs), model=model.name)
                out.update(api=getattr(model, "api", None), took=round(time.time() - asked, 2))
            except Exception as e:  # noqa: BLE001 - any model failure triggers fallback
                last = e
                ours = _answered(e, 400, 413, 422)      # our request is at fault, not the service
                if not ours:
                    self._mark(f"model:{model.name}", False)
                self.tracer.event(run.trace_id, "model_failed", model=model.name,
                                  error=f"{type(e).__name__}: {e}",
                                  **({"bad_request": True} if ours else {}))
                continue
            self._mark(f"model:{model.name}", True)
            if model is not order[0]:           # O2: a backup answered; say so in the result
                note = f"model:{order[0].name}->{model.name}"
                if note not in run.fallbacks:
                    run.fallbacks.append(note)
                self.tracer.event(run.trace_id, "model_fallback", frm=order[0].name,
                                  to=model.name)
            return out, model.name
        raise RuntimeError(f"all models failed: {last}")

    # ------------------------------------------------------------ tools
    def _refused(self, run: _Run, t: Tool, args: BaseModel, given: dict) -> str | None:
        """Ask the before_tool rule. One that breaks refuses: a gate must not fail open."""
        if self.before_tool is None:
            return None
        view = {"task": run.task, "user_id": run.asker, "trace_id": run.trace_id, "env": self.env,
                "untrusted": run.untrusted,
                "calls": finished_calls([*run.messages, {"tool_calls": run.calls or []},
                                         {"content": run.results}])}
        try:
            why = self.before_tool(t.name, _with_sent(_will_run(args), given, t.args_model), view)
        except Exception as e:  # noqa: BLE001
            why = f"the rule for this tool failed ({e if isinstance(e, NotTaken) else type(e).__name__})"
        if why is None:
            return None
        why = str(why) or "a rule does not allow this call"
        self.tracer.event(run.trace_id, "tool_blocked", tool=t.name, reason=self.tracer.cut(why, 300))
        return f"BLOCKED: {why}"

    def _approve(self, run: _Run, t: Tool, raw_args: dict, given: dict) -> str | None:
        """None when approved, or the text that tells the model it was not."""
        request = ApprovalRequest(tool=t.name, args=raw_args, risk=t.risk.value,
                                  description=t.description.split("\n")[0], task=run.task,
                                  recent=run.done[-5:] + [u for u in run.unresolved if UNKNOWN.search(u)][-3:], undo=t.undo, trace_id=run.trace_id,
                                  user_id=run.asker, untrusted=run.untrusted)
        self.tracer.event(run.trace_id, "approval_requested", tool=t.name, args=raw_args,
                          undo=t.undo)
        asked = time.time()
        try:
            request.args = _with_sent(raw_args, given, t.args_model)
            ok = ask(self.approver, t.name, request.args, request)
        except Exception as e:  # noqa: BLE001 - approver failure = deny
            ok = str(e) if isinstance(e, NotTaken) else False
            self.tracer.event(run.trace_id, "approver_error", tool=t.name, error=str(e))
        finally:
            _waited(asked)
        if ok is not True:
            self.tracer.event(run.trace_id, "approval_denied", tool=t.name, args=raw_args,
                              **({"reason": self.tracer.cut(ok, 300)} if ok else {}))
            run.note(f"{t.name}: approval denied")
            return ("DENIED: this action requires human approval and was not approved."
                    + (f" Reason: {ok[:300]}" if ok else ""))
        self.tracer.event(run.trace_id, "approval_granted", tool=t.name)
        return None

    def _sender(self, sent: dict, t: Tool, args: BaseModel) -> tuple[Tool, BaseModel, dict]:
        """Which tool sent the action, and with what: perhaps the backup of `t`. Only that one can look it up."""
        by = self.tools.get(sent["tool"])
        try:
            return by, _keep(by.args_model(**{k: v for k, v in sent["args"].items()
                                              if k != "idempotency_key" or by.takes_key()})), sent["args"]
        except Exception:  # noqa: BLE001 - the tool is gone, or takes other arguments now: nobody can look it up
            return replace(t, name=sent["tool"], reconcile=None), args, sent["args"]

    def _settle(self, run: _Run, t: Tool, args: BaseModel, raw_args: dict, key: str,
                error: Exception | None = None, denied: bool = False) -> str | None:
        """Decide what happened to a submitted irreversible call (R5).

        Returns the result to give the model, or None when the action is confirmed not to
        have happened and is safe to run. `denied`: the tool itself says that it did not happen.
        """
        sent = run.keys.submitted.setdefault(key, {"tool": t.name, "args": raw_args, "run": run.trace_id, "job": run.job})
        if denied:
            sent["denied"] = True
        if t.reconcile is not None:
            try:
                found = _ran(t.reconcile(_keep(args)))
                if found is not None and found is not False and not found:
                    raise ValueError(f"it returned {found!r}: return the record, or None when it did not happen")
            except Exception as e:  # noqa: BLE001 - a failed lookup leaves the outcome unknown
                self.tracer.event(run.trace_id, "reconcile_error", tool=t.name, error=self.tracer.cut(str(e), 300))
            else:
                happened = found is not None and found is not False
                self.tracer.event(run.trace_id, "reconciled", tool=t.name, key=key,
                                  happened=happened)
                if not happened:
                    run.keys.submitted.pop(key, None)
                    return None
                if not sent.get("denied"):
                    if not sent.get("charged"):     # the run was stopped before its cost was written down
                        self._cost(run, t)
                    return self._finish_tool(run, t, raw_args, found, key)
                denied = False      # the tool says no and the lookup says yes, perhaps of an earlier action like it
        if denied:                  # nothing speaks against what the tool says
            run.keys.submitted.pop(key, None)
            return None
        self.tracer.event(run.trace_id, "outcome_unknown", tool=t.name, key=key,
                          error=str(error) if error else "")
        run.note(f"{t.name}: outcome unknown (idempotency_key {key})")
        why = ("but the tool says that it did not happen, and the lookup found something like it"
               if sent.get("denied") else "but no result was confirmed")
        return (f"OUTCOME UNKNOWN: '{t.name}' was submitted with idempotency_key '{key}' {why}. "
                "It was not sent again. Check whether it happened before "
                "retrying, and do not retry with a new key.")

    def _tool_failed(self, run: _Run, t: Tool, raw_args: dict, error: Exception, depth: int,
                     recorded: bool = False) -> str:
        if not recorded:
            self.failures.record(run.trace_id, f"tool:{t.name}", str(error), raw_args,
                                 task=run.task)
        # A refusal is an answer, not an outage: a backup would hide it behind older data.
        refused = _access_refused(error)
        backup = t.fallback if t.fallback and depth < 2 and not refused else None
        # Nobody knows whether this write happened, so nothing else may write in its place.
        # (An irreversible tool gets here only once it is settled that it did not happen.)
        unsure = t.risk is Risk.WRITE and not isinstance(error, NotExecuted) and not refused
        then = self.tools.get(backup) if backup and unsure else None
        if then is not None and then.risk is not Risk.READ:
            backup = None
        if backup and _killed():
            backup = None
        if t.risk is Risk.IRREVERSIBLE and not backup:
            run.note(self._label(t.name, raw_args) + NOT_DONE)
        maybe = ""
        if unsure and _no_answer(error):
            run.note(self._label(t.name, raw_args) + MAYBE)
            maybe = (f" [{t.name} may have happened, and it was not sent again: look it up first, "
                     "and repeat it only if it did not happen]")
        run.failed_result = True
        self.tracer.event(run.trace_id, "tool_failed", tool=t.name, error=self.tracer.cut(str(error), 300),
                          fallback=backup)
        if backup:
            self.tracer.event(run.trace_id, "tool_fallback", frm=t.name, to=t.fallback)
            note = f"tool:{t.name}->{t.fallback}"
            if note not in run.fallbacks:
                run.fallbacks.append(note)
            run.failed_result = False
            takes = self.tools.get(t.fallback)      # the backup may take fewer arguments
            if takes is not None and takes.args_model.model_config.get("extra") == "forbid":
                known = {n for name, f in takes.args_model.model_fields.items()
                         for n in (name, f.alias, f.validation_alias) if isinstance(n, str)}
                if takes.risk is Risk.IRREVERSIBLE:
                    known.add("idempotency_key")
                raw_args = {k: v for k, v in raw_args.items() if k in known}
            return self._run_tool(run, t.fallback, raw_args, depth + 1) + maybe
        said = str(error)
        if t.untrusted_output:  # P5: an error can quote the page or file it came from
            run.untrusted = True
            hits = scan_injection(said)
            if hits:
                self.tracer.event(run.trace_id, "injection_suspected", tool=t.name, patterns=hits)
            said = wrap_tool_output(t.name, said)
        advice = ""
        if refused:
            advice = " [permission, not retryable: say what access is missing, and do not guess]"
        elif maybe:
            advice = maybe
        elif isinstance(error, TransientError) and t.risk is Risk.IRREVERSIBLE:
            advice = " [it did not happen: the same call can be sent again, with the same key]"
        elif isinstance(error, TransientError) and not isinstance(error, NotExecuted):
            advice = " [transient, already retried: use another source, or report it as unknown]"
        return f"ERROR: tool '{t.name}' failed: {said}{advice}"

    @staticmethod
    def _label(name: str, raw_args: dict) -> str:
        """One call, as `unresolved` names it."""
        sent = json.dumps(raw_args, default=str, sort_keys=True)
        if len(sent) > 120:             # shortened to read, and still told apart
            sent = f"{_cut(sent, 110)}... #{hashlib.sha256(sent.encode()).hexdigest()[:6]}"
        return f"{name} {sent}: "

    def _finish_tool(self, run: _Run, t: Tool, raw_args: dict, out: Any, key: str,
                     took: float | None = None, unknown: bool = False) -> str:
        """Turn a tool's return value into the text the model sees, and confirm the key.
        `unknown`: nobody knows yet whether it happened, so the key and what is noted about it stay open."""
        meta: dict = {}
        run.failed_result = False
        # Kept apart, because a hook may change the result in place. Not `data`: it can hold
        # anything, and the action has already happened.
        said = ToolResult.model_construct(status=out.status, unresolved=list(out.unresolved or [])) \
            if isinstance(out, ToolResult) else None
        if self.after_tool is not None:
            try:
                out = self.after_tool(t.name, raw_args, out)
            except Exception as e:  # noqa: BLE001 - the action has happened: keep what it said
                self.tracer.event(run.trace_id, "after_tool_error", tool=t.name,
                                  error=f"{type(e).__name__}: {e}")
        # A retry of the very same call settles what the earlier one left open. It does not
        # settle a write that may have happened: it may now have happened twice.
        label = self._label(t.name, raw_args)
        before = {u for u in run.unresolved if u in (label + MAYBE, label + TWICE)}
        # Nor does the same work given to a helper again settle what the helper left unknown.
        run.unresolved = [u for u in run.unresolved if unknown or not u.startswith(label) or u == label + TWIN
                          or t.worker is not None and any(w in u for w in ("outcome unknown", MAYBE, TWICE))]
        if before:      # a call that says it did not work leaves the earlier ones as open as before
            worked = said is None or said.status == "ok"
            run.note(label + (TWICE if worked or label + TWICE in before else MAYBE))
        try:
            result = out.model_dump_json(exclude_none=True) if isinstance(out, ToolResult) else str(out)
        except ValueError:              # an object or bytes in `data`: the action has happened all the same
            result = json.dumps({**out.model_dump(exclude_none=True, exclude={"data"}), "data": _cut(repr(out.data), 4000)}, default=str)
        # What happened is the tool's word, and a hook can only make it worse. The words are the
        # hook's, because it may have taken something private out of them.
        told = out if isinstance(out, ToolResult) else None
        states = [r.status for r in (said, told) if r is not None]
        if states:
            status = next((s for s in states if s != "ok"), "ok")
            items = (told.unresolved if told else None) or (
                ["left something open; after_tool removed what"] if said and said.unresolved else [])
            for item in items:
                run.note(label + item)
            meta = {k: v for k, v in (("status", status),
                                      ("resource_id", told.resource_id if told else None),
                                      ("log_ref", told.log_ref if told else None)) if v is not None}
            run.failed_result = status != "ok"
            if run.failed_result:
                self.failures.record(run.trace_id, f"tool:{t.name}",
                                     (told.summary if told else "") or status, raw_args, task=run.task)
        if unknown:
            key = ""
        elif said is not None and said.status != "ok":
            run.keys.submitted.pop(key, None)     # the tool reports that it did not happen
            if key:
                run.note(label + NOT_DONE)
            key = ""
        if key:
            run.keys.submitted.pop(key, None)
            run.keys.seen.add(key)
            same = self._label(t.name, _keyless(raw_args))
            run.keys.did[key] = (run.job, same)
            run.unresolved = [u for u in run.unresolved if u not in (same + NOT_DONE, same + USED)]    # refused, then sent as it should be
        if CHECK_TOOL.search(t.name) and "check" not in meta:      # judged on all of it: the trace keeps only the start
            meta["check"] = judge_result(result[-200_000:], meta.get("status"), len(result) > 200_000)
        if t.untrusted_output:  # P5
            run.untrusted = True
            hits = scan_injection(result)
            if hits:
                self.tracer.event(run.trace_id, "injection_suspected", tool=t.name, patterns=hits)
            result = wrap_tool_output(t.name, result)
        keep = 2000 if self.tracer.detail == "full" else 300
        if took is not None:
            meta["took"] = took
        shown = redact(result)[0] if self.tracer.redact else result
        if len(shown) > keep:
            meta["cut"] = True
        self.tracer.event(run.trace_id, "tool_result", tool=t.name, result=shown[:keep], **meta)
        return result

    def _cost(self, run: _Run, t: Tool, key: str = "") -> None:
        if key in run.keys.submitted:
            run.keys.submitted[key]["charged"] = True
        if t.dollars or t.gpu_minutes:
            try:
                self._charge(run, dollars=t.dollars, gpu_minutes=t.gpu_minutes, count_step=False)
            except BudgetExceeded as e:         # this did happen, so it is written down before the run stops
                run.over = e

    def _was_going(self, run: _Run) -> str:
        """The answer for a write that had been sent when the run was stopped: nobody knows whether it happened."""
        name = str(run.going["tool"])
        run.note(self._label(name, run.going["args"]) + MAYBE)
        run.failed_result = True
        self.tracer.event(run.trace_id, "tool_failed", tool=name, error="the run was stopped before the answer came")
        return (f"ERROR: the run was stopped while '{name}' was going. It may have happened, and it was not sent "
                "again: look it up first, and repeat it only if it did not happen")

    def _run_tool(self, run: _Run, name: str, raw_args: dict, _depth: int = 0) -> str:
        """Run one call. An idempotency key is held from here until the answer, waiting for a
        person included, so that a run in another thread cannot act on the same key meanwhile."""
        t = self.tools.get(name)
        key = isinstance(raw_args, dict) and t is not None and t.risk is Risk.IRREVERSIBLE \
            and str(raw_args.get("idempotency_key") or "")
        if not key or run.keys.held.get(key) is run:      # its own: the backup of a tool that failed
            return self._run_one(run, name, raw_args, _depth)
        if run.keys.held.setdefault(key, run) is not run:
            run.failed_result = True
            self.tracer.event(run.trace_id, "idempotency_rejected", tool=name, reason="in use")
            run.note(self._label(name, _keyless(raw_args)) + USED)
            return "ERROR: another call with this idempotency_key is still going. This one did not run"
        try:
            return self._run_one(run, name, raw_args, _depth)
        finally:
            run.keys.held.pop(key, None)

    def _run_one(self, run: _Run, name: str, raw_args: dict, _depth: int) -> str:
        trace_id = run.trace_id
        t = self.tools.get(name)
        run.failed_result = True                # until the tool has answered

        def no(text: str, why: str = NOT_DONE) -> str:
            """Refused before it was sent. An irreversible call is then a gap, whatever the answer says."""
            if t.risk is Risk.IRREVERSIBLE:
                run.note(self._label(name, _keyless(raw_args)) + why)
            return text

        if t is None:
            self.tracer.event(trace_id, "unknown_tool", tool=str(name)[:80])
            return f"ERROR: unknown tool '{name}'"
        if not self._allowed(t):                # O1
            self.tracer.event(trace_id, "env_blocked", tool=name, env=self.env)
            return no(f"ERROR: tool '{name}' is not available in the {self.env} environment")
        if not isinstance(raw_args, dict):      # a small model can send arguments that are not JSON
            self.tracer.event(trace_id, "args_rejected", tool=name)
            return no("ERROR: invalid arguments: send one JSON object that matches the tool's schema")
        payload = raw_args
        if t.risk is Risk.IRREVERSIBLE and not t.takes_key():
            payload = {k: v for k, v in raw_args.items() if k != "idempotency_key"}
        try:
            args = _keep(t.args_model(**payload))   # an item of an Iterable is checked only here
        except ValidationError as e:
            self.tracer.event(trace_id, "args_rejected", tool=name)
            return no(f"ERROR: invalid arguments: {e.errors(include_url=False)}")
        except Exception as e:  # noqa: BLE001 - from a validator that checks while it is read
            self.tracer.event(trace_id, "args_rejected", tool=name, error=self.tracer.cut(str(e), 300))
            return no(f"ERROR: invalid arguments: {type(e).__name__}: {str(e)[:300]}")
        unsettled = str(raw_args.get("idempotency_key") or "") in run.keys.submitted
        if self._skip(f"tool:{name}") and not unsettled:    # O2: before anything is submitted
            self.tracer.event(trace_id, "tool_skipped", tool=name)
            return self._tool_failed(run, t, raw_args, _Paused(
                "paused after repeated failures; it will be tried again shortly"), _depth)

        key = ""
        if t.risk is Risk.IRREVERSIBLE:
            key = str(raw_args.get("idempotency_key") or "")
            if not key:
                self.tracer.event(trace_id, "idempotency_rejected", tool=name, reason="missing")
                return no("ERROR: irreversible tool requires idempotency_key")
            if key in run.keys.seen:
                self.tracer.event(trace_id, "idempotency_rejected", tool=name, reason="duplicate")
                text = (DUPLICATE + ": an action with this key was already done for this "
                        "user, so this one did not run. Only for a different action, send a key of its own")
                # the same call in the same job is a repeat; in a later one it may be the rent of the next month
                if run.keys.did.get(key) not in [(run.job, self._label(n, _keyless(raw_args))) for n in (name, t.fallback) if n]:
                    return no(text, USED)
                done = self._label(name, _keyless(raw_args)) + USED     # it was going in another run, and is done now
                run.unresolved = [u for u in run.unresolved if u != done]
                return text
            if key in run.keys.submitted:     # sent before, never confirmed
                sent = run.keys.submitted[key]
                by, theirs, was = self._sender(sent, t, args)
                same = by.name in (name, t.fallback) and (_keyless(was) == _keyless(raw_args) or theirs == args)     # 10 and 10.0 are one amount
                settled = self._settle(run, by, theirs, was, key)
                if settled is not None and same:
                    return settled
                if settled is not None:
                    run.failed_result = True
                    return no(f"{settled}\nThis is about the call that was sent with this key before. '{name}' as asked for now "
                              "did not run. Only if it is a different action, send it with a key of its own", USED)
                if not same:                    # the key goes to another action now: the first one did not happen, and nothing else will say so
                    run.note(self._label(by.name, was) + NOT_DONE)
            for other, sent in list(run.keys.submitted.items()):        # the very same action, sent under another key and never confirmed
                if other == key or other in run.keys.held or sent["tool"] not in (name, t.fallback):
                    continue                                            # held: a worker is at that one now, and this is one more
                by, theirs, was = self._sender(sent, t, args)
                if _keyless(was) != _keyless(raw_args) and _keyless(dict(theirs)) != _keyless(dict(args)):      # a default may be written out
                    continue
                if sent.get("job") != run.job:                          # of an earlier job: it may be the rent of the next month. Said, not stopped
                    run.note(f"{by.name}: outcome unknown (idempotency_key {other})")
                    continue
                settled = self._settle(run, by, theirs, was, other)
                if settled is None:
                    run.note(self._label(by.name, was) + NOT_DONE)
                    continue
                known, run.failed_result = not run.failed_result, True
                return no(f"{settled}\nThis is about the same action, sent before with the key '{other}'. The one with the key '{key}' was not sent."
                          + (" Only if one more is meant, send it again" if known else ""), TWIN)
        refused = self._refused(run, t, args, payload)
        if refused is not None:
            if key:
                run.note(self._label(name, raw_args) + NOT_DONE)
            return refused
        if t.risk is Risk.IRREVERSIBLE:
            # what will run, defaults included, not what the model happened to write
            try:
                shown = _will_run(args, plain=True)
            except NotTaken as e:
                self.tracer.event(trace_id, "args_rejected", tool=name, error=self.tracer.cut(str(e), 300))
                return no(f"ERROR: invalid arguments: {e}")
            denied = self._approve(run, t, {**shown, "idempotency_key": key}, payload)
            if denied is not None:
                return denied
            if _killed():                       # switched off while someone was deciding
                self.tracer.event(trace_id, "tool_blocked", tool=name, reason="switched off")
                return no(f"BLOCKED: the agent was switched off, so '{name}' did not run")
            # Record the call as submitted and save it before the action runs, so a crash
            # between here and the reply leaves evidence that it may have happened.
            run.keys.submitted[key] = {"tool": name, "args": raw_args, "run": trace_id, "job": run.job}
            run.keys.sent.add(key)
            before = [self._label(n, raw_args) + NOT_DONE for n in (name, t.fallback) if n] + [self._label(name, _keyless(raw_args)) + TWIN]
            run.unresolved = [u for u in run.unresolved if u not in before]       # true until now
            self.tracer.event(trace_id, "tool_submitted", tool=name, key=key)
            self._persist(run)
        elif t.risk is Risk.WRITE:              # the same evidence for a write: `resume` does not send it again
            run.going = {"tool": name, "args": raw_args}
            self._persist(run)

        self.tracer.event(trace_id, "tool_call", tool=name, risk=t.risk.value, args=raw_args)
        began, outside = time.time(), _OUTSIDE.set(run.untrusted)
        try:
            out = _ran(self._retry(run, lambda: t.fn(_keep(args)), tool=name) if t.risk is Risk.READ
                       else t.fn(_keep(args)))
        except NotExecuted as e:
            self._mark(f"tool:{name}", _access_refused(e))
            run.keys.submitted.pop(key, None)
            return self._tool_failed(run, t, raw_args, e, _depth)
        except Exception as e:  # noqa: BLE001
            self._mark(f"tool:{name}", _access_refused(e))      # the service answered: it is up
            if not _access_refused(e) and not NOT_SENT.search(type(e).__name__):          # it worked for a while before it failed
                self._cost(run, t, key)
            if t.risk is not Risk.IRREVERSIBLE:
                return self._tool_failed(run, t, raw_args, e, _depth)
            self.failures.record(trace_id, f"tool:{name}", str(e), raw_args, task=run.task)
            settled = self._settle(run, t, args, raw_args, key, error=e)
            if settled is not None:
                return settled
            return self._tool_failed(run, t, raw_args, e, _depth, recorded=True)
        finally:
            _OUTSIDE.reset(outside)
        self._mark(f"tool:{name}", True)
        self._cost(run, t, key)
        if key and isinstance(out, ToolResult) and out.status != "ok":
            # No answer, returned or raised, is no answer. "failed" is believed, unless a lookup finds the action.
            settled = self._settle(run, t, args, raw_args, key, error=RuntimeError(out.summary or out.status),
                                   denied=out.status == "failed")
            if settled is not None and key not in run.keys.submitted:
                return settled              # looked up: it did happen
            if settled is not None:         # still unknown: keep what the tool said and what the call cost
                return f"{settled} The tool said: {self._finish_tool(run, t, raw_args, out, key, round(time.time() - began, 2), unknown=True)}"
        return self._finish_tool(run, t, raw_args, out, key, round(time.time() - began, 2))

    # ------------------------------------------------------------ run state
    def _result(self, run: _Run, answer: str, status: Literal["ok", "degraded"],
                stop_reason: str) -> RunResult:
        return RunResult(answer=answer, trace_id=run.trace_id, steps=run.budget.steps,
                         cost=run.budget.dollars + run.budget.helper_dollars,
                         gpu_minutes=run.budget.gpu_minutes + run.budget.helper_gpu_minutes,
                         status=status, stop_reason=stop_reason, unresolved=list(run.unresolved),
                         verified=run.verified, artifact=run.artifact,
                         fallbacks=list(run.fallbacks), corrections=run.corrections,
                         routes=list(run.routes), env=self.env)

    def _end_event(self, run: _Run, status: str, stop_reason: str, answer: str) -> None:
        b = run.budget
        self.tracer.event(run.trace_id, "run_end", status=status, stop_reason=stop_reason,
                          steps=b.steps, tokens=b.tokens, dollars=b.dollars,
                          gpu_minutes=b.gpu_minutes, unresolved=list(run.unresolved),
                          fallbacks=list(run.fallbacks), corrections=run.corrections,
                          routes=list(run.routes),
                          answer=self.tracer.cut(answer, 500))
        done = getattr(self.route, "done", None)
        # Lets a route learn which model finished the task. An outage, the kill switch or a
        # backup's answer says nothing about the model that was chosen, so those are left out.
        if done is not None and not run.fallbacks and stop_reason not in (
                "error", "disabled", "rate_limited", "preflight"):
            try:
                done(self._route_view(run), status == "ok")
            except Exception as e:  # noqa: BLE001 - learning must not change how a run ends
                self.tracer.event(run.trace_id, "route_error", error=f"{type(e).__name__}: {e}")

    def _stop(self, run: _Run, stop_reason: str, reason: str) -> RunResult:
        """End a run that did not complete, saying why."""
        # This text did not pass the output check. When that check is what stopped the run,
        # the results may hold what it blocked, so only the names of the tools are given.
        done = run.done
        if stop_reason == "output_rejected":
            done, left = ([d.split(" -> ")[0] for n, d in enumerate(run.done) if (n in run.missed) is bad] for bad in (False, True))
            reason += "; not confirmed: " + ", ".join(dict.fromkeys(left)) if left else ""
        answer = redact(self.degrade(run.trace_id, reason, done))[0]
        run.unresolved = self._still_open(run)
        for call in (run.calls or [])[max(len(run.results) + bool(run.going), run.at + 1):]:       # asked for in the same reply, and never begun
            sent = isinstance(call["input"], dict) and str(call["input"].get("idempotency_key")) in run.keys.submitted      # before a crash: that one is unknown
            if (t := self.tools.get(call["name"])) and t.risk is Risk.IRREVERSIBLE and not sent:
                run.note(self._label(t.name, _keyless(call["input"])) + NOT_DONE)
        if run.began:                   # with what it spent and what it left open
            own, turn = _own(run.user_id, run.session_id), [("user", run.task), ("assistant", answer)]
            if [(m["role"], m["content"]) for m in self.memory.history(own)[-2:]] != turn:      # not again for a `resume` that got no further
                for role, text in turn:                 # "did that work?" may come next
                    self.memory.add(own, {"role": role, "content": text})
            try:
                self._persist(run)
            except Exception as wrong:  # noqa: BLE001 - a full disk must not hide why it stopped
                self.tracer.event(run.trace_id, "run_error", error=f"{type(wrong).__name__}: {wrong}")
        self._end_event(run, "degraded", stop_reason, answer)
        return self._result(run, answer, "degraded", stop_reason)

    @staticmethod
    def _still_open(run: _Run) -> list[str]:
        """Without the unknown outcomes that a later lookup settled, here or in a helper, and with
        every action of this run that was sent and never confirmed, whatever stopped it."""
        left = [u for u in run.unresolved if run.keys.open(u)]
        named = {m[1] for u in left if (m := UNKNOWN.search(u))}
        return left + [f"{c['tool']}: outcome unknown (idempotency_key {key})" for key, c in dict(run.keys.submitted).items()     # a copy: others may be paying
                       if c.get("run") == run.trace_id and key not in named]

    def _save(self, path: Path | None, state: dict) -> None:
        if path is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        blob = json.dumps(state)
        tmp = path.with_suffix(path.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8", opener=_private) as f:   # holds real arguments
            f.write(blob)
        tmp.replace(path)

    def _state(self, run: _Run, status: str, answer: str = "", stop_reason: str = "") -> dict:
        step = None
        if run.calls is not None:
            step = {"calls": run.calls, "results": run.results, "going": run.going}
        return {
            "trace_id": run.trace_id,
            "user_id": run.user_id,
            "system": run.system,
            "instructions": self._instructions(),
            "notes": run.notes,
            "session_id": run.session_id,
            "task": run.task,
            "messages": run.messages,
            "budget": run.budget.snapshot(),
            "done": run.done,
            "missed": run.missed,
            "seen": {run.user_id: sorted(list(run.keys.seen))},        # this user's: not those of other people
            "submitted": {run.user_id: dict(run.keys.submitted)},
            "step": step,
            "unresolved": [u for u in run.unresolved if run.keys.open(u)],
            "fallbacks": run.fallbacks,
            "corrections": run.corrections,
            "rung": run.rung,
            "routes": run.routes,
            "moves": run.moves,
            "trouble": run.trouble,
            "bad_calls": run.bad_calls,
            "untrusted": run.untrusted,
            "told": run.told,
            "verified": run.verified,
            "artifact": run.artifact,
            "status": status,
            "answer": answer,
            "stop_reason": stop_reason,
        }

    def _left_open(self, path: Path | None, user_id: str, session_id: str, keys: _Keys) -> str:
        """The irreversible action that the run saved here had sent, and never saw confirmed. What this file
        knows of the customer's keys is taken over, so that a job that is given twice does not pay twice."""
        try:
            state = json.loads(path.read_text(encoding="utf-8")) if path and path.is_file() else {}
            keys.take(state, *{user_id, session_id})        # as in `resume`
            going = (state.get("step") or {}).get("going")          # then a helper of it may have sent the action
            at = self.tools.get(str(going["tool"])) if going else None
            return "" if state.get("status") == "ok" else next((
                str(c["tool"]) for calls in (state.get("submitted") or {}).values() for c in calls.values()
                if going or c.get("run") in (None, state.get("trace_id")) or c.get("job") == state.get("trace_id")), at.name if at and at.worker is not None else "")
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return ""                   # not a checkpoint of ours

    def _persist(self, run: _Run) -> None:
        if run.checkpoint is None:
            return
        self._save(run.checkpoint, self._state(run, "running"))

    def _config(self) -> str:
        """A short hash of the instructions, tools and models, so that a trace shows whether
        the agent was changed between two runs. A hash, so no private text gets out."""
        said = json.dumps([self.system, self.tools.specs(), [m.name for m in self.models]],
                          sort_keys=True, default=str)
        return hashlib.sha256(said.encode()).hexdigest()[:8]

    # ------------------------------------------------------------ finishing
    def _verify(self, run: _Run, text: str) -> Verdict:
        view = {"task": run.task, "trace_id": run.trace_id, "done": list(run.done),
                "messages": run.messages}
        try:
            out = self.verifier(text, view)
        except Exception as e:  # noqa: BLE001 - a broken verifier fails closed
            return Verdict(passed=False, reasons=[f"verifier error: {e}"])
        verdict = out if isinstance(out, Verdict) else Verdict(passed=out is True)
        self._evaluated(run, verdict, "final")
        return verdict

    # ------------------------------------------------------------ O4: evaluate and correct
    def _evaluated(self, run: _Run, verdict: Verdict, where: str) -> None:
        self.tracer.event(run.trace_id, "eval", where=where, passed=verdict.passed,
                          score=verdict.score, reasons=verdict.reasons,
                          about=verdict.about or "task", step=run.budget.steps,
                          **({"judge": verdict.judge} if verdict.judge else {}))
        if verdict.tokens or verdict.dollars:
            self._charge(run, verdict.tokens, dollars=verdict.dollars, count_step=False)

    def _monitor(self, run: _Run) -> None:
        """Check the work so far. A suggestion reaches the agent only if a reviewer approves."""
        view = {"task": run.task, "trace_id": run.trace_id, "done": list(run.done),
                "messages": run.messages, "steps": run.budget.steps, "env": self.env}
        try:
            out = self.monitor(view)
        except Exception as e:  # noqa: BLE001 - a broken monitor must not stop the work
            self.tracer.event(run.trace_id, "monitor_error", error=f"{type(e).__name__}: {e}")
            return
        if out is None or out is True:
            return
        verdict = out if isinstance(out, Verdict) else Verdict(passed=False)
        self._evaluated(run, verdict, "step")
        if not verdict.passed:
            self._trouble(run, "a check failed: " + _cut("; ".join(verdict.reasons), 120))
        text = verdict.suggestion.strip()
        if verdict.passed or not text:
            return
        fix = Correction(id=uuid.uuid4().hex[:8], text=text, reasons=verdict.reasons,
                         task=run.task, trace_id=run.trace_id)
        self.tracer.event(run.trace_id, "correction_suggested", id=fix.id, text=text,
                          reasons=verdict.reasons)
        why, answer = "", None
        if run.corrections >= self.max_corrections:
            why = f"the limit of {self.max_corrections} corrections per run is reached"
        elif self.reviewer is None:
            why = "no reviewer is set, so nothing can approve it"
        else:
            asked = time.time()
            try:
                answer = self.reviewer(fix)
            except Exception as e:  # noqa: BLE001 - a failed reviewer approves nothing
                why = f"reviewer error: {e}"
            finally:
                _waited(asked)
        # Only True, or the edited text as a string, approves. Anything else is a no.
        edited = answer.strip() if isinstance(answer, str) else ""
        if answer is not True and not edited:
            self.tracer.event(run.trace_id, "correction_rejected", id=fix.id,
                              reason=why or "not approved")
            return
        approved = edited or text
        run.corrections += 1
        # Appended to the turn that carries the tool results, before the model has seen it.
        run.messages[-1]["content"].append({
            "type": "text", "text": f"A reviewer approved this correction: {approved}"})
        if self.lessons is not None:
            self.lessons.add(approved, run.task)
        self.tracer.event(run.trace_id, "correction_applied", id=fix.id, text=approved,
                          edited=approved != text)

    def _ready(self) -> list[str]:
        """O1: in production, the agent's own audit must have no blocking finding."""
        if self._preflight is None:
            self._preflight = ([] if self.env != "production" else
                               [f.id for f in self.audit(self.preflight_ignore).blocking])
        return self._preflight

    def _finish(self, run: _Run, text: str) -> RunResult | None:
        """Check the final answer. Returns None when the agent is sent back to try again."""
        if self.output_validator:  # P8
            try:
                checked = self.output_validator(text)
            except OutputRejected as e:
                if e.fixable and run.verify_attempts < self.verify_retries:
                    self.tracer.event(run.trace_id, "verification_failed", reasons=[str(e)],
                                      retrying=True)
                    return self._send_back(run, text, [str(e)])
                if e.fixable:
                    run.note(_cut(str(e), 300))
                raise
            if checked != text:         # the event says that it happened, never what was removed
                self.tracer.event(run.trace_id, "output_redacted")
            text = checked
        if self.verifier is not None:  # R6
            verdict = self._verify(run, text)
            run.verified, run.artifact = verdict.passed, verdict.artifact
            if not verdict.passed:
                retrying = verdict.fixable and run.verify_attempts < self.verify_retries
                self.tracer.event(run.trace_id, "verification_failed", reasons=verdict.reasons,
                                  retrying=retrying)
                if retrying:
                    return self._send_back(run, text, verdict.reasons or ["no reason given"])
                for reason in verdict.reasons:
                    run.note(reason)
                self.failures.record(run.trace_id, "verify",
                                     "; ".join(verdict.reasons) or "verification failed",
                                     {"task": run.task}, task=run.task)
                return self._stop(run, "verification_failed",
                                  "the result did not pass verification")
            self.tracer.event(run.trace_id, "verification_passed", artifact=verdict.artifact)
        # A source that failed and was never read is a gap in the answer, whatever it says.
        # shortcut: by tool, so a later success with other arguments clears it; a tool that
        # needs more says so itself in ToolResult.unresolved.
        gap = ": the last call did not succeed"
        run.unresolved = [u for u in self._still_open(run)     # this run's own, from before a note
                          if not self.tools.get(u.removesuffix(gap))]
        last = {c["tool"]: c for c in finished_calls(run.messages)}
        for name, call in last.items():
            again = call["result"].startswith(DUPLICATE)        # the action was done; if it was another one, that is noted
            if not call["ok"] and not again and self.tools.get(name) and not any(
                    u.startswith((f"{name}:", f"{name} ")) for u in run.unresolved):
                run.note(name + gap)
        self.memory.add(_own(run.user_id, run.session_id), {"role": "user", "content": run.task})
        self.memory.add(_own(run.user_id, run.session_id), {"role": "assistant", "content": text})
        self._end_event(run, "ok", "completed", text)
        self._save(run.checkpoint, self._state(run, "ok", text, "completed"))
        return self._result(run, text, "ok", "completed")

    def _send_back(self, run: _Run, text: str, reasons: list[str]) -> None:
        self._trouble(run, "the answer did not pass verification")
        run.verify_attempts += 1
        run.messages.append({"role": "assistant", "content": text})
        run.messages.append({"role": "user", "content": (
            "Verification failed:\n" + "\n".join(f"- {r}" for r in reasons)
            + "\nFix this and give your answer again. If a fact is not in your sources, say so "
            "instead of supplying one.")})

    def _check_stall(self, run: _Run, call: dict, result: str) -> None:
        if not self.stall_after and self.route is None:
            return
        this = json.dumps([call["name"], call["input"], result], sort_keys=True, default=str)
        run.repeats = run.repeats + 1 if this == run.last_call else 1
        run.last_call = this
        if run.repeats >= 2:
            self._trouble(run, f"the same result again from {call['name']}")
        if self.stall_after and run.repeats >= self.stall_after:
            self.tracer.event(run.trace_id, "stalled", tool=call["name"], repeats=run.repeats)
            raise Stalled(f"no progress: '{call['name']}' returned the same result "
                          f"{run.repeats} times in a row")

    def _plan(self, call: dict) -> dict:
        """One call the model has asked for and the harness has not yet decided on."""
        t = self.tools.get(call["name"])
        return {"tool": call["name"], "risk": t.risk.value if t else "unknown",
                "args": call.get("input") or {}}

    def audit(self, ignore: list[str] | tuple[str, ...] = ()) -> Any:
        """Check this agent's configuration against the pointers. See `audit.py`."""
        from .audit import audit
        return audit(self, ignore)

    # ------------------------------------------------------------ the loop
    def _execute(self, user_id: str, session_id: str, task: str,
                 checkpoint: Path | None, resumed: dict | None, keys: _Keys | None = None,
                 asker: str = "") -> RunResult:
        user_id, session_id = str(user_id), str(session_id)     # a number or a UUID is fine
        token = _CURRENT.set(_CURRENT.get())    # so this run's own id is undone on the way out
        held = _KEYS.set(_KEYS.get())
        asked = _ASKER.set(asker or user_id)
        opened = _OPEN.set(_OPEN.get())
        job = _JOB.set(_JOB.get())
        try:
            return self._loop(user_id, session_id, task, checkpoint, resumed,
                              keys if keys is not None else self._keys.setdefault(user_id, _Keys()))
        finally:
            _CURRENT.reset(token)
            _KEYS.reset(held)
            _ASKER.reset(asked)
            _OPEN.reset(opened)
            _JOB.reset(job)

    def _loop(self, user_id: str, session_id: str, task: str,
              checkpoint: Path | None, resumed: dict | None, keys: _Keys) -> RunResult:
        parent = _CURRENT.get()
        if resumed:
            run = _Run(resumed["trace_id"], user_id, session_id, task, list(resumed["messages"]),
                       Budget.restore(resumed["budget"]), list(resumed.get("done") or []),
                       checkpoint, keys=keys, asker=_ASKER.get())
            if resumed.get("instructions") == self._instructions():     # changed ones win
                run.system, run.notes = str(resumed.get("system") or ""), str(resumed.get("notes") or "")
            run.unresolved = list(resumed.get("unresolved") or [])
            run.fallbacks = list(resumed.get("fallbacks") or [])
            run.corrections = int(resumed.get("corrections") or 0)
            rung = resumed.get("rung")      # stay on the model the run had reached
            run.rung = rung if isinstance(rung, int) and 0 <= rung < len(self.models) else None
            run.routes = list(resumed.get("routes") or [])
            run.moves = list(resumed.get("moves") or [])
            run.trouble = list(resumed.get("trouble") or [])
            run.bad_calls = int(resumed.get("bad_calls") or 0)
            run.missed = list(resumed.get("missed") or [])
            run.untrusted = bool(resumed.get("untrusted")) or _OUTSIDE.get()
            run.told = str(resumed.get("told") or "")
            keys.take(resumed, *{user_id, session_id})      # before 0.7.0 they were kept by conversation
            step = resumed.get("step")
            if step:        # a step was in flight when the run stopped: finish it first
                run.calls, run.results, run.going = list(step["calls"]), list(step["results"]), step.get("going")
            fork = resumed.get("forked_from")       # a copy is a task of its own in the trace
            self.tracer.event(run.trace_id, "run_start" if fork else "run_resumed",
                              agent=self.name, user=user_id, env=self.env, task=self.tracer.cut(task, 200),
                              in_flight=bool(step), steps=run.budget.steps,
                              **({"forked_from": fork, "tools": [
                                  {"name": t.name, "risk": t.risk.value} for t in self.tools]}
                                 if fork else {}), **run.budget.limits())
            if _killed():
                return self._stop(run, "disabled", "agent temporarily disabled")
            if self._ready():               # a checkpoint made elsewhere gets no pass
                self.tracer.event(run.trace_id, "preflight_failed", findings=self._ready())
                return self._stop(run, "preflight", "the agent's configuration is not safe "
                                  "for production: " + ", ".join(self._ready()))
        else:
            run = _Run(uuid.uuid4().hex[:12], user_id, session_id, task,
                       self.memory.history(_own(user_id, session_id))
                       + [{"role": "user", "content": task}],
                       self.new_budget(), [], checkpoint, keys=keys, asker=_ASKER.get(),
                       untrusted=_OUTSIDE.get())
            self.tracer.event(run.trace_id, "run_start", agent=self.name, user=run.asker,
                              env=self.env, task=self.tracer.cut(task, 200), parent=parent or None,
                              tools=[{"name": t.name, "risk": t.risk.value} for t in self.tools],
                              config=self._config(), **run.budget.limits())
            if _killed():
                return self._stop(run, "disabled", "agent temporarily disabled")
            if self._ready():
                self.tracer.event(run.trace_id, "preflight_failed", findings=self._ready())
                return self._stop(run, "preflight", "the agent's configuration is not safe "
                                  "for production: " + ", ".join(self._ready()))
            if lost := self._left_open(checkpoint, user_id, session_id, keys):     # a new run here would wipe the only record of it
                run.note(f"{lost}: outcome unknown")
                return self._stop(run, "error", "an unfinished run is saved here, and nobody knows whether its "
                                  f"'{lost}' happened. Continue it with resume(), or look the action up and delete the checkpoint")

        trace_id, budget = run.trace_id, run.budget
        _CURRENT.set(trace_id)
        run.job = _JOB.get() or trace_id
        _JOB.set(run.job)
        _KEYS.set(run.keys)
        _OPEN.set((*_OPEN.get(), budget))
        try:
            if not resumed and not self.rate.allow(user_id):
                return self._stop(run, "rate_limited", "rate limit reached, try again shortly")
            run.began = True
            if resumed:                     # a run that stopped at a limit does not get one more call
                self._charge(run, count_step=False)
            else:                           # or `resume` would give the answer of the run before this one
                self._persist(run)
            while True:
                if run.calls is None:
                    if _killed():           # also stops a run already going
                        return self._stop(run, "disabled", "agent temporarily disabled")
                    if budget.steps >= getattr(budget, "max_steps", math.inf):      # before paying for one more
                        raise BudgetExceeded(f"step limit {budget.max_steps} reached")
                    out, model_name = self._model_step(run)
                    self._charge(run, out.get("tokens", 0), dollars=float(out.get("dollars") or 0),
                                 gpu_minutes=float(out.get("gpu_minutes") or 0))
                    self.tracer.event(trace_id, "model_step", model=model_name, step=budget.steps,
                                      tokens=budget.tokens, dollars=budget.dollars,
                                      seconds=round(time.time() - budget.started, 2),
                                      took=out["took"], cost=float(out.get("dollars") or 0),
                                      **{k: out[k] for k in ("served", "usage") if out.get(k)},
                                      tool_calls=[c["name"] for c in out["tool_calls"]],
                                      planned=[self._plan(c) for c in out["tool_calls"]])
                    if cut := unfinished(out.get("stop")):      # half a reply: run none of it
                        self.failures.record(trace_id, "model", f"unfinished reply: {out['stop']}",
                                             {"model": model_name}, task=task)
                        return self._stop(run, "truncated", "the model's reply " + cut)
                    if not out["tool_calls"] and not (out.get("text") or "").strip():
                        self.failures.record(trace_id, "model", "empty reply",
                                             {"model": model_name}, task=task)
                        return self._stop(run, "empty_reply", "the model returned no answer")
                    if not out["tool_calls"]:
                        result = self._finish(run, out["text"])
                        if result is None:      # sent back by the verifier
                            continue
                        return result
                    run.messages.append({"role": "assistant", "content": out.get("text") or "",
                                         "tool_calls": out["tool_calls"], "api": out["api"],
                                         "raw": _plain(out.get("raw"))})
                    run.calls, run.results, run.at = list(out["tool_calls"]), [], -1

                while len(run.results) < len(run.calls):
                    call = run.calls[len(run.results)]
                    run.failed_result = False
                    if _killed():               # also between two calls of one reply
                        return self._stop(run, "disabled", "agent temporarily disabled")
                    run.at = len(run.results)
                    res = self._was_going(run) if run.going else self._run_tool(run, call["name"], call["input"])
                    run.going = None
                    # Shown to people: no wrapper markup, and no text from an untrusted source.
                    said = _cut(res.split("<tool_output ")[0].strip(), 60) or ("failed" if run.failed_result else "finished")
                    run.missed += [len(run.done)] if run.failed_result else []
                    run.done.append(f"{call['name']} -> {said}")
                    run.results.append({"type": "tool_result", "tool_use_id": call["id"],
                                        "content": res, "is_error": run.failed_result})
                    self._persist(run)          # a call that ran is not run again by `resume`
                    if run.over:
                        raise run.over
                    self._charge(run, count_step=False)     # a helper may have used up what was left
                    wrong = run.failed_result and res.startswith(("ERROR: invalid arguments", "ERROR: unknown tool"))
                    run.bad_calls = run.bad_calls + 1 if wrong else 0
                    if run.bad_calls >= 2:
                        self._trouble(run, "two calls in a row were not valid")
                    self._check_stall(run, call, res)
                run.messages.append({"role": "user", "content": run.results})
                run.calls, run.results = None, []
                if self.monitor is not None:
                    self._monitor(run)
                if run.told:
                    run.messages.append({"role": "user", "content": run.told})
                    run.told = ""
                self._persist(run)

        except BudgetExceeded as e:
            self.failures.record(trace_id, "budget", str(e), {"task": task}, task=task)
            return self._stop(run, "budget", str(e))
        except Stalled as e:
            self.failures.record(trace_id, "stall", str(e), {"task": task}, task=task)
            return self._stop(run, "stalled", str(e))
        except OutputRejected as e:
            self.failures.record(trace_id, "output", str(e), {"task": task}, task=task)
            self.tracer.event(trace_id, "output_blocked", reason=self.tracer.cut(str(e), 200))
            return self._stop(run, "output_rejected", "the response failed a safety check")
        except Exception as e:  # noqa: BLE001
            error = f"{type(e).__name__}: {e}"
            self.failures.record(trace_id, "run", error, {"task": task}, task=task)
            self.tracer.event(trace_id, "run_error", error=error)   # the user sees no detail
            return self._stop(run, "error", "an internal error occurred")

    def run(self, user_id: str, session_id: str, task: str,
            checkpoint: str | Path | None = None, *, structured: bool = False) -> str | RunResult:
        result = self._execute(user_id, session_id, task,
                               Path(checkpoint) if checkpoint else None, None)
        return result if structured else result.answer

    def as_tool(self, name: str, description: str) -> Tool:
        """This agent as a tool for another one, its lead (R7).

        Each call is a fresh run that sees only the work package it is given. The lead gets
        the answer, or a failure that says why, and what is still open lands in the lead's
        own `unresolved`. What it spends counts towards the lead's limits. The worker's own
        approver decides on its irreversible tools. It uses the lead's idempotency keys, so
        what one of them has paid, the other does not pay again. In a thread of your own, call it through
        `contextvars.copy_context().run`, or the worker does not know who the work is for, or
        that the lead has read text from outside.
        shortcut: a worker saves nothing while it works; one that must survive a crash in the
        middle of an irreversible call needs its own `run(checkpoint=)`.
        """
        def work(a: _Work) -> ToolResult:
            fresh = uuid.uuid4().hex        # the lead's rate limit already let this work in
            r = self._execute(fresh, fresh, a.task, None, None, keys=_KEYS.get(),
                              asker=_ASKER.get())
            done = r.status == "ok"
            return ToolResult(status="ok" if done else "failed", summary=r.answer,
                              data={"stop_reason": r.stop_reason, "trace_id": r.trace_id,
                                    "steps": r.steps, "cost": round(r.cost, 6)},
                              unresolved=r.unresolved + ([] if done else [
                                  f"not finished ({r.stop_reason})"]) or None)

        tools = list(self.tools)
        return Tool(name, description, _Work, work,
                    Risk.READ if all(t.risk is Risk.READ for t in tools) else Risk.WRITE,
                    untrusted_output=any(t.untrusted_output for t in tools), worker=self)

    def resume(self, path: str | Path, *, note: str = "", fork_to: str | Path | None = None,
               structured: bool = False) -> str | RunResult:
        """Continue a checkpointed run.

        `note` tells the agent what changed since, or what to do next; with one, a run that
        had finished goes on, within what is left of its limits. `fork_to` leaves the
        checkpoint as it is and continues a copy at that path, so two approaches can start
        from the same point. Only the conversation is copied: give each its own worktree.

        If an irreversible call was in flight when the run stopped, it is reconciled, not
        sent again: the tool's `reconcile` decides whether it happened, and without one the
        outcome is reported as unknown.
        """
        file = Path(path)
        if not file.is_file():
            raise FileNotFoundError(path)
        state = json.loads(file.read_text(encoding="utf-8"))
        if fork_to is not None:
            if state.get("step"):       # both copies would try to finish the same action
                raise ValueError("a step was in flight: resume this run before forking it")
            if state.get("status") == "ok" and not note:
                raise ValueError("this run has finished: say what the copy should do in note=")
            file = Path(fork_to)
            if file.exists():
                raise FileExistsError(fork_to)
            state = {**state, "forked_from": state["trace_id"], "trace_id": uuid.uuid4().hex[:12]}
        # The prompt of a paused run stays as it was, so what others noted meanwhile is told.
        news, now = "", self._notes()
        if (note or state.get("status") != "ok") and state.get("system") and state.get("notes", now) != now \
                and state.get("instructions") == self._instructions():
            news = ("The notes kept for this work changed after it started. They now say:\n"
                    + (now or "(nothing)"))
            state["notes"] = now
        said = "\n\n".join(filter(None, (note, news)))
        if note:
            if state.get("status") == "ok":
                state["messages"].append({"role": "assistant", "content": state.get("answer", "")})
                state["task"] += f"\n\nThen: {note}"
        if said:
            if state.get("step"):
                state["told"] = "\n\n".join(filter(None, (state.get("told"), said)))
            else:
                state["messages"].append({"role": "user", "content": said})
            state["status"] = "running"
            self._save(file, state)
        elif fork_to is not None:
            self._save(file, state)
        if state.get("status") == "ok":
            result = RunResult(answer=state.get("answer", ""), trace_id=state["trace_id"],
                               steps=state["budget"]["steps"],
                               cost=state["budget"]["dollars"]
                               + state["budget"].get("helper_dollars", 0.0),
                               gpu_minutes=state["budget"]["gpu_minutes"]
                               + state["budget"].get("helper_gpu_minutes", 0.0), status="ok",
                               stop_reason=state.get("stop_reason") or "completed",
                               unresolved=state.get("unresolved") or [],
                               fallbacks=state.get("fallbacks") or [],
                               routes=state.get("routes") or [],
                               corrections=state.get("corrections") or 0, verified=state.get("verified"),
                               artifact=state.get("artifact"), env=self.env)
            return result if structured else result.answer
        result = self._execute(state["user_id"], state["session_id"], state["task"], file, state)
        return result if structured else result.answer
