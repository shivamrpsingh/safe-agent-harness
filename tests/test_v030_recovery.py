"""0.3.0: recovery. An irreversible action must not run twice, and a paused run must resume."""

import pytest
from pydantic import BaseModel

from safe_agent_harness import (Budget, FakeModel, Harness, MemorySink, Risk, Tool,
                                ToolRegistry, Tracer, allow_all)
from safe_agent_harness import core


class Pay(BaseModel):
    order_id: str
    idempotency_key: str


class Ping(BaseModel):
    note: str = "ok"


class Crash(BaseException):
    """Stands in for the process dying: it is not an Exception, so the harness cannot catch it."""


PAY_K1 = ("pay", {"order_id": "A1", "idempotency_key": "k1"})


def harness(script, tools, sink=None, **kw):
    return Harness([FakeModel(script)], ToolRegistry(tools), approver=allow_all,
                   tracer=Tracer(sink or MemorySink()), retry_base=0, **kw)


def ping_tool():
    return Tool("ping", "ping", Ping, lambda a: "pong")


# ---------------------------------------------------------------- item 1: no double execution
def test_crash_after_the_action_ran_does_not_run_it_again_on_resume(tmp_path):
    path, sent = tmp_path / "run.json", []

    def pay_then_die(args):
        sent.append(args.order_id)       # the external system acted...
        raise Crash()                    # ...and the process died before the reply arrived

    first = harness([("ping", {}), PAY_K1], [ping_tool(), Tool("pay", "pay", Pay, pay_then_die,
                                                               Risk.IRREVERSIBLE)])
    with pytest.raises(Crash):
        first.run("u", "s", "pay A1", checkpoint=path)
    assert sent == ["A1"]

    sink = MemorySink()
    second = harness([PAY_K1, "done"],
                     [ping_tool(), Tool("pay", "pay", Pay, lambda a: sent.append(a.order_id) or "sent",
                                        Risk.IRREVERSIBLE)], sink)
    second.resume(path)

    assert sent == ["A1"], "the payment was sent a second time after the restart"
    assert sink.of("outcome_unknown")


def test_lost_reply_does_not_let_the_same_key_run_twice():
    sent = []

    def pay_then_timeout(args):
        sent.append(args.order_id)
        raise TimeoutError("no reply")   # the action happened; only the reply was lost

    sink = MemorySink()
    h = harness([PAY_K1, PAY_K1, "done"],
                [Tool("pay", "pay", Pay, pay_then_timeout, Risk.IRREVERSIBLE)], sink)
    result = h.run("u", "s", "pay A1", structured=True)

    assert sent == ["A1"], "a retry with the same key ran the payment again"
    assert sink.of("outcome_unknown")
    assert any("pay" in item for item in result.unresolved)


def test_reconcile_confirms_an_action_that_already_happened(tmp_path):
    path, sent = tmp_path / "run.json", []

    def pay_then_die(args):
        sent.append(args.order_id)
        raise Crash()

    def look_up(args):                   # asks the external system what happened
        return f"payment for {args.order_id} exists" if args.order_id in sent else None

    def tools(fn):
        return [ping_tool(), Tool("pay", "pay", Pay, fn, Risk.IRREVERSIBLE, reconcile=look_up)]

    with pytest.raises(Crash):
        harness([("ping", {}), PAY_K1], tools(pay_then_die)).run("u", "s", "pay", checkpoint=path)

    sink = MemorySink()
    second = harness(["done"], tools(lambda a: sent.append(a.order_id) or "sent"), sink)
    assert second.resume(path) == "done"

    assert sent == ["A1"]
    assert sink.of("reconciled")[0]["happened"] is True
    assert not sink.of("outcome_unknown")


def test_reconcile_lets_an_action_that_never_happened_run_once(tmp_path):
    path, sent = tmp_path / "run.json", []

    def die_before_sending(args):
        raise Crash()

    def tools(fn):
        return [ping_tool(), Tool("pay", "pay", Pay, fn, Risk.IRREVERSIBLE,
                                  reconcile=lambda a: None)]      # nothing found: it did not happen

    with pytest.raises(Crash):
        harness([("ping", {}), PAY_K1], tools(die_before_sending)).run("u", "s", "pay",
                                                                      checkpoint=path)
    assert sent == []

    second = harness(["done"], tools(lambda a: sent.append(a.order_id) or "sent"))
    assert second.resume(path) == "done"
    assert sent == ["A1"]


def test_not_executed_releases_the_key_for_a_retry():
    sent, attempts = [], []

    def pay(args):
        attempts.append(1)
        if len(attempts) == 1:
            raise core.NotExecuted("card declined before charging")
        sent.append(args.order_id)
        return "sent"

    h = harness([PAY_K1, PAY_K1, "done"], [Tool("pay", "pay", Pay, pay, Risk.IRREVERSIBLE)])
    assert h.run("u", "s", "pay A1") == "done"
    assert sent == ["A1"] and len(attempts) == 2


def test_a_confirmed_key_is_still_rejected_as_a_duplicate():
    sent, sink = [], MemorySink()
    h = harness([PAY_K1, PAY_K1, "done"],
                [Tool("pay", "pay", Pay, lambda a: sent.append(a.order_id) or "sent",
                      Risk.IRREVERSIBLE)], sink)
    assert h.run("u", "s", "pay A1") == "done"
    assert sent == ["A1"]
    assert [e["reason"] for e in sink.of("idempotency_rejected")] == ["duplicate"]


# ---------------------------------------------------------------- item 2: paused time
def test_time_spent_paused_does_not_count_against_the_time_limit(tmp_path, monkeypatch):
    path = tmp_path / "run.json"

    class Stop(FakeModel):
        def step(self, system, messages, tools):
            if self.i == 0:
                self.i += 1
                return {"text": "", "tokens": 1, "dollars": 0, "gpu_minutes": 0,
                        "tool_calls": [{"id": "c1", "name": "ping", "input": {}}]}
            raise RuntimeError("stop the run")

    first = Harness([Stop([])], ToolRegistry([ping_tool()]), retry_base=0,
                    budget=lambda: Budget(max_seconds=60))
    first.run("u", "s", "overnight", checkpoint=path)

    real = core.time.time
    monkeypatch.setattr(core.time, "time", lambda: real() + 3600)     # an hour passes

    second = Harness([FakeModel(["finished"])], ToolRegistry([ping_tool()]), retry_base=0)
    assert second.resume(path) == "finished"


def test_active_time_still_counts_after_a_resume():
    budget = Budget(max_seconds=60)
    budget.started -= 50                                  # 50 seconds already used
    restored = Budget.restore(budget.snapshot())
    restored.charge(0)                                    # 50 s used: within the limit
    restored.started -= 20                                # 20 more seconds of work
    with pytest.raises(core.BudgetExceeded):
        restored.charge(0)
