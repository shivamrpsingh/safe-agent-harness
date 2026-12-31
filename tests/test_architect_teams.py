"""Rules between tools, agents that work for another agent, and picking up earlier work."""
import json

import pytest

from safe_agent_harness import (AnthropicClient, Budget, EvalCase, FakeModel, Harness, MemorySink,
                                Risk, TaskRecord, ToolRegistry, ToolResult, Tracer, run_evals,
                                stratified_sample, tool)


class Spy(FakeModel):
    """Also keeps every conversation it was sent."""

    def __init__(self, script):
        super().__init__(script)
        self.seen = []

    def step(self, system, messages, tools):
        self.seen.append(json.loads(json.dumps(messages)))
        return super().step(system, messages, tools)


@tool
def run_tests():
    """Run the test suite and report how many tests failed."""
    return "0 failed"


@tool(risk=Risk.IRREVERSIBLE)
def deploy(version: str):
    """Release one version to every user."""
    return f"deployed {version}"


def key(version):
    return {"version": version, "idempotency_key": version}


def after_tests(name, args, view):
    passed = any(c["tool"] == "run_tests" and "0 failed" in c["result"] for c in view["calls"])
    return None if name != "deploy" or passed else "run the tests first"


# ---------------------------------------------------------------- a rule between tools
def test_a_rule_holds_the_order_and_no_one_is_asked_to_approve_what_it_refuses():
    asked = []
    model = Spy([("deploy", key("1")), ("run_tests", {}), ("deploy", key("1")), "released"])
    result = Harness([model], ToolRegistry([run_tests, deploy]), before_tool=after_tests,
                     approver=lambda n, a: asked.append(n) or True).run("u", "s", "t", structured=True)
    assert model.seen[1][-1]["content"][0]["content"] == "BLOCKED: run the tests first"
    assert asked == ["deploy"] and result.unresolved == []

    result = Harness([FakeModel([("deploy", key("1")), "released"])], ToolRegistry([deploy]),
                     before_tool=after_tests, approver=lambda n, a: True).run("u", "s", "t", structured=True)
    assert result.unresolved == ['deploy {"idempotency_key": "1", "version": "1"}: it did not happen']


def test_a_broken_rule_refuses_and_a_broken_clean_up_keeps_the_result():
    def broken(*a):
        raise KeyError("x")

    model = Spy([("run_tests", {}), "done"])
    Harness([model], ToolRegistry([run_tests]), before_tool=broken).run("u", "s", "t")
    assert "BLOCKED" in model.seen[1][-1]["content"][0]["content"]

    model = Spy([("run_tests", {}), "done"])
    Harness([model], ToolRegistry([run_tests]), after_tool=broken).run("u", "s", "t")
    assert model.seen[1][-1]["content"][0]["content"] == "0 failed"

    model = Spy([("run_tests", {}), "done"])
    Harness([model], ToolRegistry([run_tests]), after_tool=lambda n, a, r: {"failed": int(r[0])}).run("u", "s", "t")
    assert model.seen[1][-1]["content"][0]["content"] == "{'failed': 0}"


def test_a_person_can_say_why_not():
    model = Spy([("deploy", key("1")), "stopped"])
    Harness([model], ToolRegistry([deploy]), approver=lambda n, a: "wait for Monday").run("u", "s", "t")
    assert "Reason: wait for Monday" in model.seen[1][-1]["content"][0]["content"]


# ---------------------------------------------------------------- agents that work for another
class Costly(FakeModel):
    def step(self, *a):
        return {**super().step(*a), "dollars": 0.6}


def worker(script, model=FakeModel, tools=(), **kw):
    return Harness([model(script)], ToolRegistry(list(tools)), **kw)


def test_a_workers_failure_reaches_the_lead_and_a_retry_settles_it():
    calls = [("scan", {"task": "a"}), ("scan", {"task": "b"}), "nothing calls it"]
    team = worker(["found 2", ""]).as_tool("scan", "Search one package for callers.")
    result = Harness([FakeModel(calls)], ToolRegistry([team])).run("u", "s", "t", structured=True)
    assert result.unresolved == ['scan {"task": "b"}: not finished (empty_reply)']

    team = worker(["", "found 2"]).as_tool("scan", "Search one package for callers.")
    result = Harness([FakeModel([calls[0], calls[0], "ok"])], ToolRegistry([team])).run("u", "s", "t", structured=True)
    assert result.unresolved == []


def test_a_leads_limit_covers_its_workers_and_each_dollar_is_counted_once():
    sink = MemorySink()
    team = worker(["one", "two", "three"], Costly, tracer=Tracer(sink)).as_tool("scan", "Search one package.")
    script = [("scan", {"task": "a"}), ("scan", {"task": "b"}), ("scan", {"task": "c"}), "done"]
    result = Harness([FakeModel(script)], ToolRegistry([team]), tracer=Tracer(sink),
                     budget=lambda: Budget(max_dollars=1)).run("u", "s", "t", structured=True)
    assert result.stop_reason == "budget" and result.cost == pytest.approx(1.2)
    assert sum(e["dollars"] for e in sink.events if e["event"] == "run_end") == pytest.approx(1.2)


def test_a_worker_is_as_risky_and_as_untrusted_as_its_tools():
    @tool(untrusted_output=True)
    def fetch(url: str):
        """Read one web page."""
        return url

    assert worker([], tools=[run_tests]).as_tool("a", "b").risk is Risk.READ
    team = worker([], tools=[fetch, deploy]).as_tool("a", "b")
    assert team.risk is Risk.WRITE and team.untrusted_output


# ---------------------------------------------------------------- earlier work
def finished(tmp_path, script):
    path = tmp_path / "run.json"
    Harness([FakeModel(script)], ToolRegistry([run_tests])).run("u", "s", "check it", checkpoint=path)
    return path


def test_a_finished_run_goes_on_with_a_note(tmp_path):
    path, model = finished(tmp_path, [("run_tests", {}), "all pass"]), Spy(["still fine"])
    agent = Harness([model], ToolRegistry([run_tests]))
    assert agent.resume(path) == "all pass" and not model.seen
    assert agent.resume(path, note="a.py changed") == "still fine"
    assert [m["content"] for m in model.seen[0][-2:]] == ["all pass", "a.py changed"]


def test_two_copies_leave_the_first_run_alone(tmp_path):
    path = finished(tmp_path, [("run_tests", {}), "all pass"])
    before = path.read_bytes()
    agent = Harness([FakeModel(["A", "B"])], ToolRegistry([run_tests]))
    a = agent.resume(path, note="try A", fork_to=tmp_path / "a.json", structured=True)
    b = agent.resume(path, note="try B", fork_to=tmp_path / "b.json", structured=True)
    assert (a.answer, b.answer) == ("A", "B") and a.trace_id != b.trace_id
    assert path.read_bytes() == before
    with pytest.raises(FileExistsError):
        agent.resume(path, note="again", fork_to=tmp_path / "a.json")
    with pytest.raises(ValueError):
        agent.resume(path, fork_to=tmp_path / "c.json")


def test_a_note_waits_for_the_step_in_flight_which_cannot_be_forked(tmp_path):
    path = finished(tmp_path, [("run_tests", {}), "all pass"])
    state = json.loads(path.read_text())
    call = state["messages"][1]["tool_calls"][0]
    state.update(status="running", messages=state["messages"][:2], step={"calls": [call], "results": []})
    path.write_text(json.dumps(state))
    model = Spy(["done"])
    agent = Harness([model], ToolRegistry([run_tests]))
    with pytest.raises(ValueError):
        agent.resume(path, fork_to=tmp_path / "a.json")
    agent.resume(path, note="a.py changed")
    assert model.seen[0][-2]["content"][0]["content"] == "0 failed"
    assert model.seen[0][-1]["content"] == "a.py changed"


def test_a_recorded_fact_says_where_it_can_be_checked(tmp_path):
    record = TaskRecord(tmp_path / "r.json")
    record.confirm("timeout is 45 s", source="app.toml:3", as_of="4f2c")
    assert "- timeout is 45 s (app.toml:3, as of 4f2c)" in TaskRecord(tmp_path / "r.json").render()


# ---------------------------------------------------------------- measuring
def test_one_weak_kind_of_case_fails_the_gate():
    cases = [EvalCase(f"c{i}", "t", lambda a, s, ok=i > 0: ok, ["docs" if i > 1 else "migration"])
             for i in range(20)]
    make = lambda case, tracer: Harness([FakeModel(["x"])], ToolRegistry([]), tracer=tracer)  # noqa: E731
    report = run_evals(make, cases, threshold=0.9)
    assert report.by_tag() == {"docs": (18, 18), "migration": (1, 2)}
    for tag in ("migration", "never tested"):
        with pytest.raises(AssertionError, match=tag):
            run_evals(make, cases, threshold=0.9, min_by_tag={tag: 0.9})


def test_a_sample_takes_the_same_number_from_every_kind():
    items = [("docs", i) for i in range(50)] + [("migration", i) for i in range(3)]
    picked = stratified_sample(items, lambda x: x[0], 5, seed=1)
    assert [sum(k == kind for k, _ in picked) for kind in ("docs", "migration")] == [5, 3]
    assert picked == stratified_sample(items, lambda x: x[0], 5, seed=1)


def test_a_claude_request_can_carry_a_schema_and_an_effort():
    sent = {}

    class Client:
        class messages:
            @staticmethod
            def create(**kw):
                sent.update(kw)
                raise RuntimeError("stop here")

    with pytest.raises(RuntimeError):
        AnthropicClient("m", client=Client, effort="low", params={
            "output_config": {"format": {"type": "json_schema"}}}).step("", [], [])
    assert sent["output_config"] == {"effort": "low", "format": {"type": "json_schema"}}
