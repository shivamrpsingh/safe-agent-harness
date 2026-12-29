"""route=: the harness picks the model for each step, moves up on trouble and down on cost."""

import json

from pydantic import BaseModel

from safe_agent_harness import (
    Budget,
    CostBudget,
    FakeModel,
    Harness,
    MemorySink,
    Risk,
    RouteMemory,
    Tool,
    ToolRegistry,
    Tracer,
    Verdict,
    ladder,
)
from safe_agent_harness.core import TransientError


class Echo(BaseModel):
    text: str = ""


ECHO = Tool("echo", "echo", Echo, lambda a: a.text or "ok", Risk.READ)
CALL = ("echo", {"text": "hi"})


def agent(models, sink=None, **kw):
    kw.setdefault("budget", lambda: Budget(max_steps=8))
    return Harness(models, ToolRegistry([ECHO]), tracer=Tracer(sink or MemorySink()),
                   retry_base=0, **kw)


def who(sink):
    return [e["model"] for e in sink.of("model_step")]


def test_without_a_route_the_first_model_takes_every_step():
    sink = MemorySink()
    h = agent([FakeModel([CALL, "done"], name="small"), FakeModel(["never"], name="large")], sink)
    assert h.run("u", "s", "t", structured=True).routes == []
    assert who(sink) == ["small", "small"] and not sink.of("model_routed")


def test_the_ladder_moves_up_after_a_failed_check_and_says_why():
    sink = MemorySink()
    h = agent([FakeModel([CALL, "never"], name="small"), FakeModel(["done by large"], name="large")],
              sink, route=ladder(), monitor=lambda view: Verdict(passed=False, reasons=["wrong order"]))
    out = h.run("u", "s", "t", structured=True)
    assert out.answer == "done by large" and who(sink) == ["small", "large"]
    assert out.routes == ["small->large: a check failed: wrong order"]
    move = sink.of("model_routed")[0]
    assert (move["frm"], move["to"], move["direction"], move["step"]) == ("small", "large", "up", 2)
    assert out.fallbacks == []                  # a move is not a failure of the first model


def test_two_invalid_calls_in_a_row_or_a_repeated_call_move_the_run_up():
    sink = MemorySink()
    h = agent([FakeModel([("echo", {"text": 5}), ("echo", {"text": [1]}), "never"], name="small"),
               FakeModel(["ok"], name="large")],
              sink, route=ladder())
    assert h.run("u", "s", "t") == "ok" and who(sink) == ["small", "small", "large"]
    assert "not valid" in sink.of("model_routed")[0]["why"]

    sink = MemorySink()
    h = agent([FakeModel([CALL, CALL, "never"], name="small"), FakeModel(["ok"], name="large")],
              sink, route=ladder())
    assert h.run("u", "s", "t") == "ok"
    assert "same result again" in sink.of("model_routed")[0]["why"]


def test_up_after_two_still_moves_a_model_that_keeps_failing():
    for script in ([("echo", {"text": n}) for n in (1, [2], 3)] + ["never"], [CALL, CALL, CALL, "never"]):
        sink = MemorySink()
        h = agent([FakeModel(script, name="small"), FakeModel(["ok"], name="large")], sink,
                  route=ladder(up_after=2))
        assert h.run("u", "s", "t") == "ok" and who(sink) == ["small"] * 3 + ["large"]


def test_the_stronger_model_starts_with_a_clean_stall_count():
    sink = MemorySink()
    h = agent([FakeModel([CALL, CALL, "never"], name="small"), FakeModel([CALL, "done"], name="large")],
              sink, route=ladder(), stall_after=3)
    assert h.run("u", "s", "t", structured=True).stop_reason == "completed"


def test_a_tool_whose_name_starts_with_budget_does_not_switch_the_money_rule_off():
    report = Tool("budget_report", "report", Echo, lambda a: "same", Risk.READ)
    call = ("budget_report", {})
    sink = MemorySink()
    h = Harness([FakeModel(["done"], name="small", dollars=0.01),
                 FakeModel([call, call, call, "never"], name="medium", dollars=0.3),
                 FakeModel(["never"], name="large", dollars=0.3)],
                ToolRegistry([report]), tracer=Tracer(sink), retry_base=0, route=ladder(start=1, up_after=9),
                budget=lambda: CostBudget(max_steps=8, max_dollars=1.0))
    assert h.run("u", "s", "t") == "done"
    assert [e["direction"] for e in sink.of("model_routed")] == ["start", "down"]


def test_a_resumed_run_remembers_that_it_read_untrusted_content(tmp_path):
    web = Tool("fetch", "fetch a page", Echo, lambda a: "page text", Risk.READ, untrusted_output=True)
    path = tmp_path / "run.json"

    def make(script, steps):
        return Harness([FakeModel(["never"], name="small", dollars=0.01),
                        FakeModel(script, name="large", dollars=0.45)], ToolRegistry([web]),
                       tracer=Tracer(sink), retry_base=0, route=ladder(start=1, down_untrusted=False),
                       budget=lambda: CostBudget(max_steps=steps, max_dollars=1.0))

    sink = MemorySink()
    first = make([("fetch", {}), ("fetch", {"text": "2"})], 2).run("u", "s", "t", checkpoint=path, structured=True)
    state = json.loads(path.read_text())
    assert first.stop_reason == "budget" and state["untrusted"] is True
    state["budget"]["max_steps"] = 6
    path.write_text(json.dumps(state))
    sink = MemorySink()
    make(["done"], 6).resume(path)
    assert "small" not in who(sink)         # 90% of the money is spent, and it still stays put


def test_route_memory_does_not_learn_from_an_outage_the_kill_switch_or_a_backup(tmp_path, monkeypatch):
    from safe_agent_harness.core import KILL_SWITCH_ENV
    memory = RouteMemory()

    def run(models):
        return agent(models, route=ladder(memory=memory)).run("u", "s", "t", structured=True)

    down = TransientError("503")
    assert run([FakeModel([down], name="small"), FakeModel([down], name="large")]).stop_reason == "error"
    assert run([FakeModel([down], name="small"), FakeModel(["done"], name="large")]).fallbacks
    monkeypatch.setenv(KILL_SWITCH_ENV, "1")
    assert run([FakeModel(["done"], name="small"), FakeModel(["x"], name="large")]).stop_reason == "disabled"
    assert memory.table == {}


def test_a_memory_file_that_holds_the_wrong_thing_is_a_cold_start(tmp_path):
    for text in ("[]", "null", "{broken"):
        (tmp_path / "routes.json").write_text(text)
        memory = RouteMemory(tmp_path / "routes.json")
        assert memory.start("t", ["a", "b"]) == (0, "")
        memory.record("t", ["a", "b"], 0, True)
        assert json.loads((tmp_path / "routes.json").read_text())


def test_an_answer_the_verifier_sends_back_goes_to_the_stronger_model():
    sink = MemorySink()
    h = agent([FakeModel(["draft"], name="small"), FakeModel(["final"], name="large")], sink,
              route=ladder(), verifier=lambda text, view: text == "final", verify_retries=1)
    out = h.run("u", "s", "t", structured=True)
    assert out.answer == "final" and out.verified and who(sink) == ["small", "large"]


def test_the_ladder_moves_down_once_when_the_money_is_nearly_spent_and_never_back_up():
    sink = MemorySink()
    h = agent([FakeModel([CALL, CALL, "done cheaply"], name="small", dollars=0.01),
               FakeModel([CALL, CALL, "never"], name="large", dollars=0.45)], sink,
              route=ladder(start=1), budget=lambda: CostBudget(max_steps=8, max_dollars=1.0),
              monitor=lambda view: Verdict(passed=False, reasons=["still wrong"]))
    out = h.run("u", "s", "t", structured=True)
    assert who(sink) == ["large", "large", "small", "small", "small"]
    assert out.stop_reason == "completed" and len(out.routes) == 1
    assert out.routes[0].startswith("large->small: budget: 90% of the dollar limit")
    assert [e["direction"] for e in sink.of("model_routed")] == ["start", "down"]


def test_a_run_that_read_untrusted_content_can_be_kept_off_the_cheaper_model():
    web = Tool("fetch", "fetch a page", Echo, lambda a: "page text", Risk.READ, untrusted_output=True)
    # kept on the large model, the run ends at its dollar limit: that is the price of the choice
    for allowed, expected, stop in ((True, ["large", "large", "small"], "completed"),
                                    (False, ["large", "large"], "budget")):
        sink = MemorySink()
        h = Harness([FakeModel(["done"], name="small", dollars=0.01),
                     FakeModel([("fetch", {}), ("fetch", {"text": "2"}), "done"], name="large", dollars=0.45)],
                    ToolRegistry([web]), tracer=Tracer(sink), retry_base=0,
                    route=ladder(start=1, down_untrusted=allowed),
                    budget=lambda: CostBudget(max_steps=8, max_dollars=1.0))
        assert h.run("u", "s", "t", structured=True).stop_reason == stop and who(sink) == expected


def test_with_no_dollar_limit_nothing_moves_down():
    sink = MemorySink()
    h = agent([FakeModel(["never"], name="small"), FakeModel([CALL, CALL, CALL, "done"], name="large")],
              sink, route=ladder(start=1), budget=lambda: Budget(max_steps=5))
    assert h.run("u", "s", "t") == "done" and set(who(sink)) == {"large"}


def test_a_route_that_raises_or_returns_nonsense_changes_nothing():
    for bad in (lambda view: 1 / 0, lambda view: 7, lambda view: "no-such-model", lambda view: True):
        sink = MemorySink()
        h = agent([FakeModel([CALL, "done"], name="small"), FakeModel(["never"], name="large")],
                  sink, route=bad)
        assert h.run("u", "s", "t") == "done" and who(sink) == ["small", "small"]
        assert len(sink.of("route_error")) == 2 and not sink.of("model_routed")


def test_a_route_can_name_the_model_and_see_the_run():
    seen = []

    def route(view):
        seen.append(view)
        return "large" if view["step"] > 1 else None

    sink = MemorySink()
    h = agent([FakeModel([CALL], name="small"), FakeModel(["done"], name="large")], sink, route=route)
    assert h.run("u", "s", "a task") == "done" and who(sink) == ["small", "large"]
    assert seen[0]["current"] is None and seen[0]["models"] == ["small", "large"]
    assert seen[0]["task"] == "a task" and seen[0]["budget"]["dollars"] is None
    assert seen[1]["current"] == 0 and seen[1]["budget"]["steps"] == 1 / 8
    assert sink.of("model_routed")[0]["why"] == "route"


def test_when_the_chosen_model_is_down_a_stronger_one_is_tried_before_a_weaker_one():
    class Down:
        name = "middle"

        def step(self, system, messages, tools):
            raise TransientError("503")

    sink = MemorySink()
    h = agent([FakeModel(["weak"], name="small"), Down(), FakeModel(["strong"], name="large")],
              sink, route=lambda view: 1)
    out = h.run("u", "s", "t", structured=True)
    assert out.answer == "strong" and out.fallbacks == ["model:middle->large"]


def test_the_same_model_at_two_efforts_is_two_rungs():
    low, high = FakeModel([CALL], name="sonnet"), FakeModel(["done"], name="sonnet")
    low.effort, high.effort = "low", "high"
    sink = MemorySink()
    h = agent([low, high], sink, route=ladder(),
              monitor=lambda view: Verdict(passed=False, reasons=["no"]))
    out = h.run("u", "s", "t", structured=True)
    assert out.routes == ["sonnet@low->sonnet@high: a check failed: no"]


def test_a_resumed_run_stays_on_the_model_it_had_reached(tmp_path):
    path = tmp_path / "run.json"
    small, large = FakeModel([CALL, "never"], name="small"), FakeModel([CALL], name="large")
    h = agent([small, large], route=ladder(), budget=lambda: Budget(max_steps=2),
              monitor=lambda view: Verdict(passed=False, reasons=["no"]))
    first = h.run("u", "s", "t", checkpoint=path, structured=True)
    assert first.stop_reason == "budget" and json.loads(path.read_text())["rung"] == 1

    sink = MemorySink()
    again = agent([FakeModel(["never"], name="small"), FakeModel(["finished"], name="large")],
                  sink, route=ladder(), budget=lambda: Budget(max_steps=6))
    state = json.loads(path.read_text())
    state["budget"]["max_steps"] = 6
    path.write_text(json.dumps(state))
    out = again.resume(path, structured=True)
    assert out.answer == "finished" and who(sink) == ["large"]
    assert out.routes == first.routes and not sink.of("model_routed")


def test_route_memory_starts_higher_once_the_cheap_model_keeps_failing_a_kind_of_task(tmp_path):
    memory = RouteMemory(tmp_path / "routes.json", min_runs=3, retry_every=0)
    fail = lambda view: Verdict(passed=False, reasons=["wrong"])

    def run(task, check=fail):
        sink = MemorySink()
        h = agent([FakeModel([CALL, "never"], name="small"), FakeModel(["done"], name="large")],
                  sink, route=ladder(memory=memory), monitor=check)
        h.run("u", "s", task)
        return who(sink)

    for n in (1, 2, 3):                         # three runs: small fails, large finishes
        assert run(f"Refund order {n}") == ["small", "large"]
    assert run("Refund order 4") == ["large"]   # the same kind of task now starts on large
    assert run("Summarise this page") == ["small", "large"]   # another kind starts cheap

    # kept on disk, and tied to this list of models
    again = RouteMemory(tmp_path / "routes.json")
    assert again.start("Refund order 99", ["small", "large"])[0] == 1
    assert again.start("Refund order 99", ["small", "larger-v2"])[0] == 0
    assert "Refund" not in (tmp_path / "routes.json").read_text()   # only a hash is stored


def test_route_memory_tries_the_cheaper_model_again_now_and_then():
    memory = RouteMemory(min_runs=3, retry_every=10)
    models = ["small", "large"]
    for _ in range(3):
        memory.record("task 1", models, 0, False)
    for _ in range(6):
        memory.record("task 1", models, 1, True)
    assert memory.start("task 2", models) == (1, "history: a cheaper model mostly failed this kind of task")
    memory.record("task 3", models, 1, True)    # the tenth record
    assert memory.start("task 4", models) == (0, "history: trying the cheaper model again")


def test_a_run_moved_down_for_money_is_not_remembered_as_a_result_for_either_model():
    memory = RouteMemory()
    h = agent([FakeModel([CALL, "done"], name="small", dollars=0.01),
               FakeModel([CALL, CALL], name="large", dollars=0.45)],
              route=ladder(start=1, memory=memory),
              budget=lambda: CostBudget(max_steps=8, max_dollars=1.0))
    assert h.run("u", "s", "t") == "done" and memory.table == {}


def test_the_checks_after_the_work_note_a_move_and_flag_a_broken_route():
    from safe_agent_harness.evals import run_findings

    sink = MemorySink()
    agent([FakeModel([CALL, "never"], name="small"), FakeModel(["done"], name="large")], sink,
          route=ladder(), monitor=lambda view: Verdict(passed=False, reasons=["no"])).run("u", "s", "t")
    found = run_findings(sink.events)
    assert any(f["level"] == "note" and "moved up to large" in f["text"] for f in found)

    sink = MemorySink()
    agent([FakeModel(["done"], name="small")], sink, route=lambda view: 1 / 0).run("u", "s", "t")
    assert any(f["level"] == "problem" and "route failed" in f["text"] for f in run_findings(sink.events))
