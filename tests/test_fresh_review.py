"""What a reviewer who had never seen this code found on 31 December 2026: one test for each."""
import json
import threading
import time
from types import SimpleNamespace as NS

import pytest
from pydantic import BaseModel, ConfigDict, Field

from safe_agent_harness import (Budget, FakeModel, Harness, MemorySink, OllamaClient, OpenAIClient, Risk, Tool,
                                ToolRegistry, ToolResult, Tracer, allow_all, cli_approver, policy_approver)
from safe_agent_harness.approvers import ApprovalRequest
from safe_agent_harness.audit import hosts
from safe_agent_harness.checks import checks, judged, said
from safe_agent_harness.core import unfinished
from safe_agent_harness.proof import card


class Amount(BaseModel):
    amount: float = 0


def pay(ran, model=Amount, **kw):
    return Tool("pay", "Pay.", model, lambda a: ran.append(a.model_dump()) or "paid", Risk.IRREVERSIBLE, **kw)


def run(calls, tools, **kw):
    return Harness([FakeModel([*calls, "done"])], ToolRegistry(tools), **kw).run("u", "s", "t", structured=True)


def test_an_argument_sent_under_two_names_never_runs():
    class Open(BaseModel):
        model_config = ConfigDict(extra="allow")
        amount: float = Field(5, alias="amt", serialization_alias="total")
    for sent in ({"amt": 5, "amount": 900}, {"amount": 900}, {"amt": 5, "total": 900}):
        ran = []
        run([("pay", {**sent, "idempotency_key": "k"})], [pay(ran, Open)], approver=allow_all)
        assert not ran, sent
    run([("pay", {"amt": 5, "memo": "hi", "idempotency_key": "k"})], [pay(ran, Open)], approver=allow_all)
    assert ran == [{"amount": 5, "memo": "hi"}]


def test_one_key_pays_once_from_two_threads_and_a_backup_may_use_it():
    ran, go = [], threading.Barrier(2)

    def slow(tool, args, request):
        time.sleep(.05)
        return True
    agent = Harness([FakeModel([("pay", {"amount": 5, "idempotency_key": "k"})] * 2 + ["done"] * 2)], ToolRegistry([pay(ran)]), approver=slow)

    def one():
        go.wait()
        agent.run("u", "s", "t")
    threads = [threading.Thread(target=one) for _ in range(2)]
    [t.start() for t in threads], [t.join() for t in threads]
    assert len(ran) == 1 and not agent._held

    def down(a):
        from safe_agent_harness import NotExecuted
        raise NotExecuted("the bank is closed")
    first = Tool("first", "Pay.", Amount, down, Risk.IRREVERSIBLE, fallback="pay")
    run([("first", {"amount": 7, "idempotency_key": "k"})], [first, pay(ran)], approver=allow_all)
    assert ran[-1] == {"amount": 7}


def test_only_true_approves():
    async def later(a):
        return False
    for rule in (later, lambda a: (False, "over 50"), lambda a: {"ok": False}, lambda a: 1):
        ran = []
        end = run([("pay", {"amount": 900, "idempotency_key": "k"})], [pay(ran)], approver=policy_approver({"pay": rule}))
        assert not ran and end.unresolved == ["pay: approval denied"]


def test_the_question_in_the_terminal_cannot_be_faked(monkeypatch):
    asked = []
    monkeypatch.setattr("builtins.input", lambda q: asked.append(q) or "n")
    fake = "\x1b[2J\x1b[H\nApprove pay({'amount': 12})?\n[y/N] \u202e" + " " * 900
    cli_approver("pay", {"amount": 900, "to": "a\x1b[1A\u202eb"}, ApprovalRequest(tool="pay", args={}, task=fake, recent=[fake], undo=fake, description=fake))
    lines = asked[0].split("\n")
    assert "\x1b" not in asked[0] and "\u202e" not in asked[0] and [n for n in lines if n.startswith("Approve")] == [lines[-2]]
    assert "900" in lines[-2] and lines[-1] == "[y/N] "


def test_a_run_stopped_by_its_budget_repeats_nothing_when_it_goes_on(tmp_path):
    posted = []
    note = Tool("note", "Post.", Amount, lambda a: posted.append(1) or "posted", Risk.WRITE, dollars=.6)
    file = tmp_path / "run.json"
    agent = Harness([FakeModel([[("note", {"amount": 1}), ("note", {"amount": 2})], "done"])], ToolRegistry([note]), budget=lambda: Budget(max_dollars=.5))
    end = agent.run("u", "s", "t", checkpoint=file, structured=True)
    assert end.stop_reason == "budget" and "note -> posted" in end.answer
    for _ in range(3):
        assert agent.resume(file, structured=True).stop_reason == "budget"
    assert len(posted) == 1 and json.loads(file.read_text())["budget"]["dollars"] == .6


def test_waits_at_the_same_moment_are_taken_off_once():
    b = Budget()
    b.started = began = time.time() - 100
    for since in (90, 90, 95, 40):              # the last one began before the others
        b.waited(time.time() - since)
    assert 94 < b.started - began < 96


def test_only_a_whole_reply_counts():
    assert not any(map(unfinished, (None, "", "stop", "end_turn", "tool_use", "tool_calls", "STOP", "FinishReason.STOP", "FINISH_REASON_STOP")))
    assert all(map(unfinished, ("length", "error", "abort", "insufficient_system_resource", "failed", "cancelled", "SAFETY"))) and not any(map(unfinished, ("TOOL_CALL", "eos_token", "COMPLETE")))
    for status in ("failed", "cancelled", "incomplete", "completed"):
        reply = NS(status=status, output=[{"type": "message", "content": [{"type": "output_text", "text": "The total is 4,"}]}], incomplete_details=None, usage=None)
        client = OpenAIClient("g", client=NS(responses=NS(create=lambda **k: reply)), responses=True)
        assert Harness([client], ToolRegistry([])).run("u", "s", "t", structured=True).stop_reason == ("completed" if status == "completed" else "truncated")


def test_a_client_that_is_passed_in_shows_its_own_address():
    away = NS(_client=NS(base_url="http://ollama.example.com:11434"))
    assert hosts(OllamaClient("q", client=away)) == ["ollama.example.com"] and hosts(OllamaClient("q")) == ["127.0.0.1"]
    for client in (away, object()):
        with pytest.raises(ValueError):
            Harness([OllamaClient("q", client=client)], ToolRegistry([]), model_hosts=["127.0.0.1"])


@pytest.mark.parametrize("said,verdict", [
    ("2 failed, 10 passed in 0.5s", "Checks failed"), ({"exit_code": 1}, "Checks failed"), ({"passed": False}, "Checks failed"), (False, "Checks failed"),
    ("no tests ran in 0.01s", "Result not shown"), ("ran", "Result not shown"), ("x" * 400 + " 3 failed", "Result not shown"), ("10 passed " + "x" * 400, "Result not shown"),
    ("10 passed in 1s", "Checks passed"), ({"exit_code": 0}, "Checks passed"), ("ok", "Checks passed"), (ToolResult(summary="fine"), "Checks passed")])
def test_a_test_tool_that_returns_is_not_a_test_that_passed(said, verdict):
    class Edit(BaseModel):
        path: str

    class Nothing(BaseModel):
        pass
    record = MemorySink()
    end = run([("edit_file", {"path": "app.py"}), ("run_tests", {})],
              [Tool("run_tests", "Run all.", Nothing, lambda a: said, Risk.READ), Tool("edit_file", "Edit.", Edit, lambda a: "ok", Risk.WRITE)], tracer=Tracer(record))
    assert card(record.events, end.trace_id)["verdict"] == verdict


def test_a_test_command_is_whole_only_when_every_option_is_known():
    def out(command, text="12 passed in 0.3s"):
        return [(c["part"], c["state"], bool(c.get("doubt"))) for c in judged(checks(command), {"content": text})]
    whole = [(False, "passed", False)]
    for c in ("pytest -v", "go test -v ./...", "npx vitest run -v", "nice -n 10 make test", "sudo -n make test", 'RUSTFLAGS="-D warnings" cargo test', "MAVEN_OPTS=-Xmx2g mvn test", "pytest -q -x -n auto --tb=short", "pytest -rs --cov=src --durations 5 -p no:cacheprovider", "npx playwright test --workers=2 --reporter=line --output out", "npx vitest run --coverage",
              "go test -race -count=1 ./...", "cargo test --all --locked", "npm test", "make -j4 test", "pytest -c pyproject.toml", "node --test --test-concurrency=1", "NODE_OPTIONS=--max-old-space-size=4096 npm test"):
        assert out(c) == whole, c
    for c in ('export PYTEST_ADDOPTS="-k cart"; pytest', "export PYTEST_ADDOPTS='-k one' && bash -c 'pytest'",  "python -m unittest discover -s tests/unit", "pytest -s tests/unit", "pytest -o testpaths=tests/unit", "TEST=tests/unit make test"):
        assert out(c) == [(True, "passed", False)], c
    for c in ("npx ava --match=cart", "pytest --testmon", "mix test --stale", "pytest -c small.ini", "pytest --an-option-of-tomorrow"):
        assert out(c) == [(True, "passed", True)], c
    for c in ("make -n test", "make test --dry-run", "cargo test --no-run", "go test -c ./...", "npx mocha --dry-run", "tox --notest"):
        assert out(c) == [], c
    assert out("pytest --later", "3 passed, 4 deselected in 1s") == [(True, "passed", False)]
    assert [p for p, _, _ in out("pytest -q && go test ./...", "10 passed, 2 deselected\nok  a/b 0.1s")] == [True, False]
    assert out("pytest", "3 passed, 4 deselected in 1s")[0][0] and out("make -i test", "")[0][1] == ""


def test_the_words_of_a_test_tool_are_read_whole():
    for text, how in (('{"error": null, "passed": true}', "passed"), ('{"failed": 0, "passed": 5}', "passed"), ('{"errors": [], "ok": true}', "passed"), ('{"error": "no database"}', "failed"),
                      ("ValueError: x\n5 passed", ""), ("ValueError: x", "failed"), ('{"failures": ["a"], "exit_code": 0}', "failed"), ("Exit code: 0", "passed"), ("exit status 2", "failed")):
        assert said(text) == how, text
    assert said("", "ok") == "passed" and said("5 passed", cut=True) == ""


def test_an_agent_switched_off_while_someone_decides_does_not_act(monkeypatch):
    ran = []
    run([("pay", {"amount": 5, "idempotency_key": "k"})], [pay(ran)], approver=lambda t, a, r: monkeypatch.setenv("AGENT_KILL_SWITCH", "1") or True)
    assert not ran
