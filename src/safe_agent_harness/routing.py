"""Choosing the model for each step: `Harness(models, tools, route=ladder())`.

List the models cheapest first. A rung is any model client, so the same model at a higher
reasoning effort is a rung too, and so is a model from another provider. The harness asks
the route before every model step and gives it a view of the run:

    {"task", "step", "models": [names], "current": rung or None on the first step,
     "trouble": [reasons since the last move], "moves": [{"frm", "to", "why", "step"}],
     "budget": {"steps", "tokens", "dollars", "seconds"},   # each 0..1, or None if unlimited
     "untrusted": True once the run has read a tool marked untrusted_output}

A route returns a rung (its number or its name), or `(rung, why)`, or None to stay. A route
that raises or returns nonsense changes nothing: the run stays on its model and a
`route_error` event is traced.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
from collections.abc import Callable
from pathlib import Path


class RouteMemory:
    """Which rung finished tasks of one kind, kept between runs. For `ladder(memory=...)`.

    Tasks that differ only in numbers or double-quoted text are one kind; pass `kind=` to
    group them your own way. The table belongs to one list of models: change a model, its
    effort, or the order, and learning starts again, because a result for one model version
    says little about the next. Only a hash of the kind is stored, never the task text.
    """

    def __init__(self, path: str | Path | None = None, min_runs: int = 3, retry_every: int = 10,
                 kind: Callable[[str], str] | None = None):
        self.path = Path(path) if path else None
        self.min_runs, self.retry_every, self.kind = min_runs, retry_every, kind
        self._lock = threading.Lock()
        self.table: dict[str, list[list[int]]] = {}     # key -> [runs, ok] for each rung
        if self.path and self.path.is_file():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
            except ValueError:
                loaded = None
            self.table = loaded if isinstance(loaded, dict) else {}    # damaged = a cold start

    def key(self, task: str, models: list[str]) -> str:
        kind = self.kind(task) if self.kind else re.sub(
            r'\d+|"[^"]*"', "#", " ".join(task.lower().split()))
        return hashlib.sha256((kind + "|" + ",".join(models)).encode()).hexdigest()[:16]

    def start(self, task: str, models: list[str]) -> tuple[int, str]:
        """The rung to start on: the lowest one that has not mostly failed this kind of task."""
        rows, rung = self.table.get(self.key(task, models)) or [], 0
        while (rung < len(models) - 1 and rung < len(rows) and rows[rung][0] >= self.min_runs
               and rows[rung][1] * 2 < rows[rung][0]):
            rung += 1
        # Without this a rung that failed early is never tried again, so nobody would notice
        # when the task got easier or the model behind that name got better.
        if rung and self.retry_every and sum(r[0] for r in rows) % self.retry_every == 0:
            return rung - 1, "history: trying the cheaper model again"
        return rung, "history: a cheaper model mostly failed this kind of task" if rung else ""

    def record(self, task: str, models: list[str], rung: int, ok: bool) -> None:
        with self._lock:
            rows = self.table.setdefault(self.key(task, models), [])
            while len(rows) <= rung:
                rows.append([0, 0])
            rows[rung][0] += 1
            rows[rung][1] += int(ok)
            if self.path:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.path.with_suffix(     # its own name: two writers must not share one
                    f"{self.path.suffix}.{os.getpid()}.{threading.get_ident()}.tmp")
                tmp.write_text(json.dumps(self.table), encoding="utf-8")
                tmp.replace(self.path)


def ladder(start: int = 0, up_after: int = 1, down_at: float = 0.8,
           memory: RouteMemory | None = None,
           down_untrusted: bool = True) -> Callable[[dict], tuple[int, str]]:
    """The default route. Models are listed cheapest first.

    - Start on rung `start`, or higher if `memory` says the cheaper rungs mostly fail this
      kind of task.
    - Move up one rung after `up_after` signs of trouble since the last move: a failed
      check, an answer the verifier sent back, two calls in a row that were not valid, or
      the same call giving the same result twice.
    - Move down one rung, once, when `down_at` of the dollar limit is spent, and do not move
      up again in that run. Only a dollar limit triggers this: a cheaper model saves money,
      not steps or tokens. With `down_untrusted=False` a run that has read a tool marked
      `untrusted_output` is not moved down: which model resists planted instructions better
      is something to measure for your own rungs, not assume.

    `up_after=2` gives the cheap model one more try before moving up, which suits tasks
    where the same model passes on one run and fails on the next.

    A run moves at most one rung per step and never moves down except for the budget, so it
    cannot flap between two models. Every further invalid or repeated call after the second
    is one more sign of trouble, so `up_after=2` still moves a model that keeps failing.
    """

    def route(view: dict) -> tuple[int, str]:
        models, now = view["models"], view["current"]
        top = len(models) - 1
        if now is None:                                 # the first step of the run
            rung, why = min(start, top), ""
            if memory is not None:
                learned, reason = memory.start(view["task"], models)
                if learned > rung or reason.endswith("again"):
                    rung, why = max(learned, min(start, top)), reason
            return rung, why
        spent = view["budget"]["dollars"]
        if spent is not None and spent >= down_at:      # money is short: cheaper, and no way back
            if now > 0 and (down_untrusted or not view["untrusted"]) \
                    and not any(m["to"] < m["frm"] for m in view["moves"]):
                return now - 1, f"budget: {spent:.0%} of the dollar limit is spent"
            return now, ""
        if len(view["trouble"]) >= up_after and now < top:
            return now + 1, view["trouble"][-1]
        return now, ""

    if memory is not None:
        def done(view: dict, ok: bool) -> None:
            """Called by the harness when a run ends: remember which rung it took."""
            moves = view["moves"]
            if view["current"] is None or any(m["to"] < m["frm"] for m in moves):
                return                                  # a run moved for money says nothing here
            for m in moves:
                if m["to"] > m["frm"]:
                    memory.record(view["task"], view["models"], m["frm"], False)
            memory.record(view["task"], view["models"], view["current"], ok)

        route.done = done                               # type: ignore[attr-defined]
    return route
