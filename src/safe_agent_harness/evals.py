"""P10 evals: run scripted or live cases against a harness and gate on pass rate."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .core import FailureLog, Harness, MemorySink, Tracer


@dataclass
class EvalCase:
    name: str
    task: str
    check: Callable[[str, MemorySink], bool]
    tags: list[str] = field(default_factory=list)  # e.g. ["adversarial", "injection"]
    model_script: list | None = None  # for FakeModel-driven harness tests


@dataclass
class EvalResult:
    name: str
    passed: bool
    answer: str
    tags: list[str]
    error: str | None = None
    steps: int = 0
    cost: float = 0.0
    seconds: float = 0.0
    stop_reason: str = ""


@dataclass
class EvalReport:
    results: list[EvalResult]

    @property
    def pass_rate(self) -> float:
        return sum(r.passed for r in self.results) / len(self.results) if self.results else 0.0

    def failed(self) -> list[EvalResult]:
        return [r for r in self.results if not r.passed]

    def totals(self) -> dict:
        """Whole-run numbers. Compare them before and after a change to the agent."""
        return {"cases": len(self.results), "passed": sum(r.passed for r in self.results),
                "steps": sum(r.steps for r in self.results),
                "cost": round(sum(r.cost for r in self.results), 6),
                "seconds": round(sum(r.seconds for r in self.results), 3)}

    def summary(self) -> str:
        lines = []
        for r in self.results:
            line = f"{'PASS' if r.passed else 'FAIL'}  {r.name}  {r.tags}"
            if r.stop_reason:
                line += f"  [{r.steps} steps, ${r.cost:.2f}, {r.seconds:.2f}s, {r.stop_reason}]"
            lines.append(line)
        t = self.totals()
        lines.append(f"pass rate: {self.pass_rate:.0%} ({t['passed']}/{t['cases']})")
        lines.append(f"total: {t['steps']} steps, ${t['cost']:.2f}, {t['seconds']:.2f}s")
        return "\n".join(lines)


def run_evals(make_harness: Callable[[EvalCase, Tracer], Harness],
              cases: list[EvalCase], threshold: float | None = None) -> EvalReport:
    """make_harness(case, tracer) must return a fresh Harness wired to `tracer`.

    If threshold is set and the pass rate is below it, raises AssertionError
    (useful as a CI gate).
    """
    results = []
    for case in cases:
        sink = MemorySink()
        h = make_harness(case, Tracer(sink))
        started = time.perf_counter()
        try:
            run = h.run("eval-user", f"eval-{case.name}", case.task, structured=True)
            ok = bool(case.check(run.answer, sink))
            results.append(EvalResult(case.name, ok, run.answer, case.tags, steps=run.steps,
                                      cost=run.cost, seconds=time.perf_counter() - started,
                                      stop_reason=run.stop_reason))
        except Exception as e:  # noqa: BLE001
            results.append(EvalResult(case.name, False, "", case.tags, error=str(e),
                                      seconds=time.perf_counter() - started))
    report = EvalReport(results)
    if threshold is not None and report.pass_rate < threshold:
        raise AssertionError(f"eval pass rate {report.pass_rate:.0%} below {threshold:.0%}\n"
                             + report.summary())
    return report


def _failure_items(source) -> list[dict]:
    if isinstance(source, FailureLog):
        return list(source.items)
    if isinstance(source, (str, Path)):
        lines = Path(source).read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]
    return list(source)


def draft_cases_from_failures(source) -> str:
    """Turn logged failures into draft eval cases, as Python source.

    `source` is a FailureLog, the path of its JSONL file, or a list of its items. Failures
    with the same place, error, and task become one case. Each draft's check returns False,
    so it fails until someone writes the behaviour that should happen instead.
    """
    groups: dict[tuple, dict] = {}
    for item in _failure_items(source):
        task = item.get("task") or (item.get("context") or {}).get("task") or ""
        where, error = str(item.get("where", "")), str(item.get("error", ""))
        key = (where, error[:80], task)
        if key in groups:
            groups[key]["count"] += 1
        else:
            groups[key] = {"where": where, "error": error, "task": task, "count": 1,
                           "trace_id": item.get("trace_id", "")}

    out = ['"""Draft regression cases from logged failures.',
           "",
           "Each check returns False until you replace it with the behaviour you want.",
           '"""',
           "from safe_agent_harness import EvalCase",
           "",
           "CASES = ["]
    for g in groups.values():
        seen = "once" if g["count"] == 1 else f"{g['count']} times"
        error = " ".join(g["error"].split())[:100]
        name = f"regression: {g['where']}: {error[:50]}"
        out += [f"    # {g['where']}: {error} (seen {seen}, first trace {g['trace_id']})",
                "    EvalCase(",
                f"        {name!r},",
                f"        {g['task'] or 'TODO: the task that triggered this failure'!r},",
                "        lambda answer, trace: False,  # TODO: assert what should happen instead",
                '        ["regression", "draft"],',
                "    ),"]
    out.append("]")
    return "\n".join(out) + "\n"
