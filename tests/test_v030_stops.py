"""0.3.0: every run names why it stopped, and a run that makes no progress stops early."""

from pydantic import BaseModel

from safe_agent_harness import (KILL_SWITCH_ENV, Budget, FakeModel, Harness, MemorySink,
                                OutputValidator, RateLimiter, Risk, Tool, ToolRegistry, Tracer)


class Order(BaseModel):
    order_id: str


class Refund(BaseModel):
    order_id: str
    idempotency_key: str


def make(script, sink=None, **kw):
    tools = ToolRegistry([
        Tool("lookup", "look up", Order, lambda a: f"{a.order_id}: shipped"),
        Tool("refund", "refund", Refund, lambda a: "refunded", Risk.IRREVERSIBLE),
    ])
    return Harness([FakeModel(script)], tools, tracer=Tracer(sink or MemorySink()),
                   retry_base=0, **kw)


LOOKUP = ("lookup", {"order_id": "A1"})


# ---------------------------------------------------------------- item 3: stop reasons
def test_a_finished_run_reports_completed():
    result = make(["all good"]).run("u", "s", "task", structured=True)
    assert result.status == "ok" and result.stop_reason == "completed"
    assert result.unresolved == []


def test_budget_stop_is_named():
    result = make([LOOKUP], budget=lambda: Budget(max_steps=2)).run("u", "s", "t", structured=True)
    assert result.status == "degraded" and result.stop_reason == "budget"


def test_rate_limit_stop_is_named():
    h = make(["hi"], rate_limiter=RateLimiter(limit=1))
    h.run("u", "s", "a")
    assert h.run("u", "s", "b", structured=True).stop_reason == "rate_limited"


def test_kill_switch_stop_is_named(monkeypatch):
    monkeypatch.setenv(KILL_SWITCH_ENV, "1")
    assert make(["hi"]).run("u", "s", "a", structured=True).stop_reason == "disabled"


def test_rejected_output_stop_is_named():
    h = make(["key sk-abcdefghijklmnopqrstu"], output_validator=OutputValidator())
    assert h.run("u", "s", "x", structured=True).stop_reason == "output_rejected"


def test_internal_error_stop_is_named():
    tools = ToolRegistry()
    h = Harness([FakeModel([RuntimeError("503")])], tools, retry_base=0)
    assert h.run("u", "s", "x", structured=True).stop_reason == "error"


def test_a_denied_approval_is_listed_as_unresolved():
    script = [("refund", {"order_id": "A1", "idempotency_key": "k1"}), "I could not refund it."]
    result = make(script).run("u", "s", "refund A1", structured=True)     # default approver denies
    assert result.stop_reason == "completed"
    assert result.unresolved == ["refund: approval denied"]


def test_every_run_ends_with_a_run_end_event_that_names_the_stop():
    sink = MemorySink()
    make([LOOKUP], sink, budget=lambda: Budget(max_steps=2)).run("u", "s", "t")
    end = sink.of("run_end")
    assert len(end) == 1 and end[0]["stop_reason"] == "budget" and end[0]["status"] == "degraded"


def test_a_finished_checkpoint_remembers_its_stop_reason(tmp_path):
    path = tmp_path / "done.json"
    make(["saved"]).run("u", "s", "task", checkpoint=path)
    result = make(["other"]).resume(path, structured=True)
    assert result.answer == "saved" and result.stop_reason == "completed"


# ---------------------------------------------------------------- item 4: stall detection
def test_repeating_the_same_call_with_the_same_result_is_a_stall():
    sink = MemorySink()
    h = make([LOOKUP], sink, stall_after=3, budget=lambda: Budget(max_steps=20))
    result = h.run("u", "s", "check forever", structured=True)
    assert result.stop_reason == "stalled" and result.status == "degraded"
    assert result.steps <= 4, "the run kept going long after it stopped making progress"
    assert sink.of("stalled")[0]["tool"] == "lookup"
    assert "no progress" in result.answer


def test_a_changing_result_is_not_a_stall():
    count = []

    def poll(args):
        count.append(1)
        return f"attempt {len(count)}"

    tools = ToolRegistry([Tool("poll", "poll", Order, poll)])
    script = [("poll", {"order_id": "A1"})] * 4 + ["ready"]
    h = Harness([FakeModel(script)], tools, retry_base=0, stall_after=3)
    assert h.run("u", "s", "wait") == "ready"


def test_stall_detection_is_off_unless_asked_for():
    result = make([LOOKUP], budget=lambda: Budget(max_steps=5)).run("u", "s", "t", structured=True)
    assert result.stop_reason == "budget"
