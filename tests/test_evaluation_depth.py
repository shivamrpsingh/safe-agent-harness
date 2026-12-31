"""Evals that say what they cannot see, two versions compared, and a judge checked against people."""
import random

import pytest

from safe_agent_harness import (EvalCase, EvalReport, FakeModel, Harness, Judge, MemorySink,
                                ToolRegistry, Tracer, compare_evals, judge_agreement, run_evals, tool)
from safe_agent_harness.evals import EvalResult, run_check
from safe_agent_harness.viz import LiveView, wire


class Real:
    """Stands for a provider: the suite must not take it for a script."""

    def __init__(self, script):
        self.fake, self.name = FakeModel(script), "real"

    def step(self, *a):
        return self.fake.step(*a)


def _suite(rates, runs=3, seed=1, tags=("normal",), lost=0, **kw):
    pick = random.Random(seed)
    return EvalReport([EvalResult(f"case {n}", pick.random() < rate and n >= lost, "", list(tags), lost=n < lost, **kw)
                       for n, rate in enumerate(rates) for _ in range(runs)])


def _case(name, tags=("safety",), good=True, **kw):
    return EvalCase(name, "do it", lambda answer, trace: good, list(tags), **kw)


def _agent(model=FakeModel, script=("done",)):
    return lambda case, tracer: Harness([model(list(script))], ToolRegistry([]), tracer=tracer)


def test_a_suite_says_what_it_cannot_see():
    report = run_evals(_agent(), [_case("a")])
    assert report.not_measured() == ["accuracy", "groundedness", "security", "cost", "latency"]
    assert "not the prompt or the model" in report.summary()
    real = run_evals(_agent(Real), [_case("a", ("adversarial", "normal", "pii", "sources"))], max_cost=1, max_seconds=60)
    assert real.not_measured() == [] and not real.scripted and "scripted" not in real.summary()


def test_a_dear_or_slow_case_fails_and_an_outage_is_not_a_wrong_answer():
    class Dear(Real):
        def step(self, *a):
            return {**super().step(*a), "dollars": 2.0}

    class Down(Real):
        def step(self, *a):
            raise ConnectionError("no answer")

    dear = run_evals(_agent(Dear), [_case("a")], max_cost=1)
    assert dear.pass_rate == 0 and "limit $1" in dear.summary() and not dear.results[0].lost
    slow = run_evals(_agent(Real), [_case("a")], max_seconds=0)
    assert slow.pass_rate == 0 and "limit 0.0s" in slow.summary()
    down = run_evals(_agent(Down), [_case("a", good=False)])
    assert down.results[0].lost and "no answer from the model: 1" in down.summary()
    crash = run_evals(_agent(Down), [EvalCase("a", "x", lambda *a: 1 / 0)])
    assert crash.results[0].lost                            # the check fell over an outage
    broken = run_evals(_agent(Real), [EvalCase("a", "x", lambda *a: 1 / 0)])
    assert not broken.results[0].lost                       # the case's own check broke


def test_two_versions_are_compared_case_by_case():
    even = [0.5] * 40
    assert compare_evals(_suite([0.2] * 40), _suite([0.9] * 40))["verdict"] == "better"
    assert compare_evals(_suite([0.9] * 40), _suite([0.2] * 40))["verdict"] == "worse"
    assert compare_evals(_suite([1.0] * 60), _suite([1.0] * 60))["verdict"] == "not worse"
    few = compare_evals(_suite([1.0] * 40), _suite([1.0] * 40))     # 40 cases can miss one in 20
    assert few["verdict"] == "cannot tell" and few["range"][0] == -0.075
    from safe_agent_harness.evals import EvalReport, EvalResult

    def ten(passed):                                                # 20 cases, 10 runs each
        return EvalReport([EvalResult(f"c{i}", k < p, "", [])
                                                for i, p in enumerate(passed) for k in range(10)])
    assert compare_evals(ten([10] * 20), ten([9] + [10] * 19))["verdict"] == "cannot tell"   # a small loss proves nothing
    assert compare_evals(ten([5] * 20), ten([6] * 20))["verdict"] == "better"               # every case gained
    assert compare_evals(_suite(even, seed=1), _suite(even, seed=2))["verdict"] == "cannot tell"
    got = compare_evals(_suite([1.0] * 40), _suite([1.0] * 39 + [0.0]))
    assert got["worse_cases"] == ["case 39"]


@pytest.mark.parametrize("old, new, why", [
    (_suite([0.0] * 10), _suite([1.0] * 10), "too few"),
    (_suite([0.0] * 30), _suite([1.0] * 31), "same cases"),
    (_suite([0.0] * 30, scripted=True), _suite([1.0] * 30), "scripted"),
    (_suite([0.0] * 30), EvalReport(_suite([1.0] * 30).results + [EvalResult("case 1", False, "", [], lost=True)] * 9), "lost more"),
])
def test_a_comparison_that_would_mislead_gives_no_verdict(old, new, why):
    got = compare_evals(old, new)
    assert got["verdict"] == "cannot tell" and why in got["why"]


def test_luck_alone_is_seldom_called_a_difference():
    wrong = sum(compare_evals(_suite([0.7] * 40, seed=s), _suite([0.7] * 40, seed=s + 1000))["verdict"]
                in ("better", "worse") for s in range(300))
    assert wrong / 300 < 0.09                                # about 1 in 20 by design


def _says(text, **more):
    class Says(FakeModel):
        def step(self, *a):
            return {"text": text, "tool_calls": [], "raw": text, "tokens": 1, **more}
    return Judge(Says([]))


def test_a_judge_may_say_it_cannot_tell_and_a_cut_off_reply_is_named():
    unsure = _says('{"reasons": [], "passed": null, "score": 0.5}')("answer", {"task": "t"})
    assert not unsure.passed and unsure.undecided and "not enough" in unsure.reasons[0]
    cut = _says('{"reasons": ["it', stop="max_tokens")("answer", {"task": "t"})
    assert not cut.passed and "max_tokens" in cut.reasons[0]
    judge = _says("{}")
    assert judge.system.index('"reasons"') < judge.system.index('"passed"') and "longer" in judge.system
    assert judge.version != Judge(judge.model, rubric="be kind").version


def test_a_lenient_judge_is_caught_by_people():
    work = [("a", {"task": "t"}, True)] * 9 + [("b", {"task": "t"}, False)]
    got = judge_agreement(_says('{"reasons": [], "passed": true, "score": 1}'), work)
    assert got["agreement"] == 0.9 and got["beyond_chance"] == 0 and got["wrongly_passed"] == (1, 1)
    cut = judge_agreement(_says('{"reasons": ["it', stop="max_tokens"), work)
    assert cut["undecided"] == 10 and cut["wrongly_passed"] == (0, 0)      # it judged nothing
    unsure = judge_agreement(_says('{"reasons": [], "passed": null}'), work)
    assert unsure["undecided"] == 10 and unsure["agreement"] == 0


def test_no_model_judges_its_own_work_unseen():
    a, b = FakeModel(["x"], name="a"), FakeModel(["x"], name="b")
    own = Harness([a], ToolRegistry([]), verifier=Judge(a)).audit()
    other = Harness([a], ToolRegistry([]), verifier=Judge(b)).audit()
    assert "O4.judge-is-the-agent" in [f.id for f in own.advice]
    alone = Harness([a], ToolRegistry([]), verifier=Judge(a))
    wire(alone, LiveView(), eval="full")
    assert [f.id for f in alone.audit().advice].count("O4.judge-is-the-agent") == 1
    alone.verifier = None
    assert "O4.judge-is-the-agent" in [f.id for f in alone.audit().advice]     # seen through the page's monitor
    assert "O4.judge-is-the-agent" not in [f.id for f in other.advice]
    record = MemorySink()
    Harness([a], ToolRegistry([]), verifier=_says('{"passed": true}'), tracer=Tracer(record)).run("u", "s", "t")
    assert [e["judge"] for e in record.events if e["event"] == "eval"] == [_says("").version]


def test_a_trace_shows_that_the_agent_was_changed_and_that_nothing_was_looked_up():
    @tool
    def search(q: str) -> str:
        """Search."""
        return "found"

    def config(system, script=("hello",)):
        record = MemorySink()
        Harness([FakeModel(list(script))], ToolRegistry([search]), system=system, tracer=Tracer(record)).run("u", "s", "t")
        return record.events[0]["config"], run_check(record.events)

    (one, idle), (same, _), (other, _) = config("be brief"), config("be brief"), config("refund twice")
    assert one == same != other
    assert idle[0] == [] and "without using a tool" in idle[1][0]       # a note, never a problem
    assert config("x", [("search", {"q": "a"}), "found"])[1][1] == []


def test_full_checks_use_another_model_when_there_is_one():
    a, b = FakeModel(["x"], name="a"), FakeModel(['{"passed": true}'], name="b")
    agent = Harness([a, b], ToolRegistry([]))
    wire(agent, LiveView(), eval="full")
    agent.monitor({"done": [], "messages": [], "task": "t"})
    assert (a.i, b.i) == (0, 1)                # the last in the list was asked, not the agent's own
