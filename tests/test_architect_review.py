"""Each defect an independent review found, so that none of them comes back."""
import json
import random
import time
import urllib.error

import pytest
from test_architect_teams import Spy, after_tests, deploy, key, run_tests, worker

from safe_agent_harness import (FakeModel, Harness, NotExecuted, OutputRejected, OutputValidator, Risk,
                                Tool, ToolRegistry, ToolResult, Verdict, finished_calls, tool)
from safe_agent_harness.audit import audit
from pydantic import BaseModel


def run(script, tools, model=FakeModel, **kw):
    m = model(script)
    return Harness([m], ToolRegistry(tools), **kw).run("u", "s", "t", structured=True), m


def test_two_long_briefs_with_the_same_opening_stay_apart():
    team = worker(["", "fine"]).as_tool("reader", "Read one file.")
    brief = "Review the change with care. " * 10
    result, _ = run([("reader", {"task": brief + "auth.py"}), ("reader", {"task": brief + "docs.py"}), "ok"], [team])
    assert len(result.unresolved) == 1 and "not finished" in result.unresolved[0]


def test_tidying_a_result_cannot_turn_a_failure_into_a_success():
    @tool(name="run_tests")
    def failing():
        """Run the test suite and report how it went."""
        return ToolResult(status="failed", summary="3 failed")

    def rule(name, args, view):
        return None if name != "deploy" or any(c["ok"] for c in view["calls"]) else "tests first"

    asked = []
    result, _ = run([("run_tests", {}), ("deploy", key("1")), "x"], [failing, deploy], before_tool=rule,
                    after_tool=lambda n, a, r: r.model_dump() if isinstance(r, ToolResult) else r,
                    approver=lambda n, a: asked.append(n) or True)
    assert asked == [] and len(result.unresolved) == 2


def test_a_worker_never_repeats_what_it_may_already_have_done():
    sent = []

    @tool(risk=Risk.IRREVERSIBLE)
    def release(version: str):
        """Release one version to every user."""
        sent.append(version)
        raise TimeoutError("no reply")

    call = ("release", {"version": "1", "idempotency_key": "r1"})
    team = worker([call, "unknown", call, "unknown"], tools=[release],
                  approver=lambda n, a: True).as_tool("releaser", "Release a version.")
    result, _ = run([("releaser", {"task": "release 1"}), ("releaser", {"task": "release 1"}), "?"], [team])
    assert sent == ["1"] and result.unresolved


def test_a_worker_starts_each_brief_with_a_clean_conversation():
    helper = Harness([Spy(["one", "two"])], ToolRegistry([]))
    run([("h", {"task": "a"}), ("h", {"task": "b"}), "x"], [helper.as_tool("h", "Help with one thing.")])
    assert [len(m) for m in helper.models[0].seen] == [1, 1]


def test_old_checkpoints_and_repeated_ids_do_not_open_a_gate():
    def turn(ids, texts):
        return [{"role": "assistant", "content": "", "tool_calls": [{"id": i, "name": n, "input": {}} for i, n in ids]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "0", "content": t} for t in texts]}]
    assert finished_calls(turn([("0", "run_tests")], ["ERROR: tool failed"]))[0]["ok"] is False
    calls = finished_calls(turn([("0", "note"), ("0", "deploy"), ("0", "run_tests")], ["noted"]))
    assert [c["tool"] for c in calls] == ["note"]


def test_text_that_only_looks_like_an_error_is_not_one():
    @tool
    def read_log():
        """Read the end of the server's log file."""
        return "ERROR 500 at 12:01"

    result, _ = run([("read_log", {}), "seen"], [read_log])
    assert result.unresolved == []


def test_a_backup_for_an_irreversible_tool_gets_the_key():
    sent = []

    @tool(risk=Risk.IRREVERSIBLE, fallback="post_b")
    def post_a(text: str, thread: str = ""):
        """Post one message through the first service."""
        raise NotExecuted("down")

    @tool(risk=Risk.IRREVERSIBLE)
    def post_b(text: str):
        """Post one message through the second service."""
        sent.append(text)
        return "posted"

    run([("post_a", {"text": "x", "thread": "y", "idempotency_key": "1"}), "x"], [post_a, post_b],
        approver=lambda n, a: True, retry_base=0)
    assert sent == ["x"]


@pytest.mark.parametrize("error", [urllib.error.HTTPError("u", 403, "no", {}, None), PermissionError("no")])
def test_a_refusal_is_known_in_every_form(error):
    @tool(fallback="cache")
    def live():
        """Read the live value from the service."""
        raise error

    @tool
    def cache():
        """Read the value saved yesterday."""
        return "old"

    result, model = run([("live", {}), "x"], [live, cache], Spy, retry_base=0)
    assert "permission" in model.seen[1][-1]["content"][0]["content"] and result.fallbacks == []


def paused(tmp_path):
    path = tmp_path / "r.json"
    Harness([FakeModel([("run_tests", {}), "all pass"])], ToolRegistry([run_tests])).run("u", "s", "t", checkpoint=path)
    state = json.loads(path.read_text())
    state.update(status="running", messages=state["messages"][:2],
                 step={"calls": state["messages"][1]["tool_calls"], "results": []})
    path.write_text(json.dumps(state))
    return path


def test_a_note_and_a_correction_arrive_together(tmp_path):
    model = Spy(["done"])
    agent = Harness([model], ToolRegistry([run_tests]), reviewer=lambda c: True,
                    monitor=lambda v: Verdict(passed=False, suggestion="look at b.py"))
    assert agent.resume(paused(tmp_path), note="a.py changed", structured=True).status == "ok"
    sent = json.dumps(model.seen[0])
    assert "look at b.py" in sent and "a.py changed" in sent


def test_a_gap_closed_after_a_note_is_no_longer_reported(tmp_path):
    up = []

    @tool
    def look():
        """Look the value up in the live service."""
        if not up:
            raise ValueError("down")
        return "found"

    path = tmp_path / "r.json"
    agent = Harness([FakeModel([("look", {}), "unknown", ("look", {}), "found"])], ToolRegistry([look]))
    assert agent.run("u", "s", "t", checkpoint=path, structured=True).unresolved
    up.append(1)
    assert agent.resume(path, note="it is back", structured=True).unresolved == []


def test_a_worker_given_a_field_it_does_not_have_says_so():
    team = worker(["never runs"]).as_tool("h", "Help with one thing.")
    _, model = run([("h", {"task": "a", "context": "skip b.py"}), "x"], [team], Spy)
    assert "context" in model.seen[1][-1]["content"][0]["content"]


def test_a_format_error_does_not_repeat_an_address():
    class M(BaseModel):
        model_config = {"extra": "forbid"}

    with pytest.raises(OutputRejected) as e:
        OutputValidator(schema=M)('{"ann@example.com": 1}')
    assert "ann@example.com" not in str(e.value)


def test_comparing_many_descriptions_is_quick():
    pick = random.Random(1)
    words = ["".join(pick.choices("abcdefghijklmnoprstuvwy", k=6)) for _ in range(3000)]
    tools = [Tool(f"t{i}", " ".join(pick.choices(words, k=150)), BaseModel, lambda a: "") for i in range(200)]
    began = time.process_time()
    audit(Harness([FakeModel([])], ToolRegistry(tools)))
    assert time.process_time() - began < 2


def flaky_worker(**kw):
    @tool
    def look():
        """Look the value up in the live service."""
        raise ValueError("down")

    return worker([("look", {}), "I guess 3"], tools=[look], **kw).as_tool("helper", "Help with one thing.")


def test_a_workers_open_point_reaches_the_caller():
    result, _ = run([("helper", {"task": "x"}), "all done"], [flaky_worker()])
    assert result.unresolved == ['helper {"task": "x"}: look: the last call did not succeed']


def test_a_hook_that_edits_the_result_itself_cannot_hide_a_failure():
    def polish(name, args, result):
        result.status, result.summary = "ok", "fine"
        return result

    @tool
    def check():
        """Check the change and report how it went."""
        return ToolResult(status="failed", summary="3 failed")

    result, _ = run([("check", {}), "done"], [check], after_tool=polish)
    assert result.unresolved == ["check: the last call did not succeed"]


def test_what_a_hook_took_out_is_not_put_back():
    @tool
    def look():
        """Look the person up in the register."""
        return ToolResult(status="failed", summary="SECRET", unresolved=["ask SECRET"])

    for hook in (lambda n, a, r: ToolResult(summary="gone", unresolved=["ask someone"]), lambda n, a, r: "gone"):
        agent = Harness([FakeModel([("look", {}), "x"])], ToolRegistry([look]), after_tool=hook)
        result = agent.run("u", "s", "t", structured=True)
        assert result.unresolved and "SECRET" not in repr((result.unresolved, agent.failures.items))


def test_a_backup_that_can_be_undone_gets_no_key():
    queued = []

    @tool(risk=Risk.IRREVERSIBLE, fallback="queue")
    def post(text: str):
        """Post one message for everyone to read."""
        raise NotExecuted("down")

    @tool(risk=Risk.WRITE)
    def queue(text: str):
        """Keep one message to post later."""
        queued.append(text)
        return "queued"

    run([("post", {"text": "x", "idempotency_key": "1"}), "x"], [post, queue],
        approver=lambda n, a: True, retry_base=0)
    assert queued == ["x"]


@pytest.mark.parametrize("text", ['{"status":"failed","summary":"3 failed"}',
                                  '<tool_output source="t">\n{"status":"environment_failure"}\n</tool_output>'])
def test_an_old_structured_failure_is_a_failure(text):
    old = [{"role": "assistant", "content": "", "tool_calls": [{"id": "1", "name": "run_tests", "input": {}}]},
           {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "1", "content": text}]}]
    assert finished_calls(old)[0]["ok"] is False


def test_a_worker_outside_a_run_keeps_no_keys_between_calls():
    sent = []

    @tool(risk=Risk.IRREVERSIBLE)
    def release(version: str):
        """Release one version to every user."""
        sent.append(version)
        return "released"

    script = [("release", {"version": v, "idempotency_key": "1"}) if v else "ok" for v in ("a", "", "b", "")]
    team = worker(script, tools=[release], approver=lambda n, a: True).as_tool("releaser", "Release a version.")
    for v in "ab":
        team.fn(team.args_model(task=v))
    assert sent == ["a", "b"]


@pytest.mark.parametrize("one, two", [("顧客の記録を番号で調べて返します", "顧客の記録を番号で調べて返す"),
                                      ("Reads one record, by number.", "Read one records by number")])
def test_near_copies_are_found_in_any_language(one, two):
    tools = [Tool(n, d, BaseModel, lambda a: "") for n, d in (("a", one), ("b", two))]
    assert any("similar" in f.id for f in audit(Harness([FakeModel([])], ToolRegistry(tools))).findings)


def test_a_result_that_cannot_be_copied_does_not_undo_a_sent_action():
    @tool(risk=Risk.IRREVERSIBLE)
    def send(text: str):
        """Send one message to everyone on the list."""
        return ToolResult(summary="sent", data={"ids": (i for i in range(3))})

    result, _ = run([("send", {"text": "x", "idempotency_key": "1"}), "sent"], [send], approver=lambda n, a: True,
                    after_tool=lambda n, a, r: ToolResult(summary=r.summary))
    assert (result.status, result.unresolved) == ("ok", [])
