"""Failures an agent can act on: what kind it was, and whether the reply was even whole."""
import pytest
from pydantic import BaseModel

from safe_agent_harness import (CircuitBreaker, FakeModel, Harness, Judge, MemorySink,
                                OllamaClient, OutputValidator, Risk, ToolRegistry, ToolResult,
                                Tracer, TransientError, Verdict, tool)
from safe_agent_harness.audit import audit
from safe_agent_harness.cli import main
from safe_agent_harness.core import UNFINISHED


class Spy(FakeModel):
    def step(self, system, messages, tools):
        self.seen = messages
        return super().step(system, messages, tools)


def ask(tools, call, **kw):
    model, sink = Spy([(call, {}), "done"]), MemorySink()
    agent = Harness([model], ToolRegistry(tools), tracer=Tracer(sink), retry_base=0, **kw)
    result = agent.run("u", "s", "t", structured=True)
    return model.seen[-1]["content"][0], result, sink


@tool
def old_index():
    """Search last week's copy of the code index."""
    return "3 callers"


class Http403(Exception):
    class response:
        status_code = 403


@pytest.mark.parametrize("error", [PermissionError("no access"), Http403("forbidden")])
def test_refused_access_is_reported_and_never_hidden_behind_a_fallback(error):
    @tool(fallback="old_index")
    def index():
        """Search the live code index."""
        raise error

    breaker = CircuitBreaker(threshold=1)
    told, result, sink = ask([index, old_index], "index", breaker=breaker)
    assert "[permission, not retryable" in told["content"] and told["is_error"] is True
    assert result.fallbacks == [] and not sink.of("tool_fallback") and breaker.state() == {}


def test_an_outage_still_uses_the_fallback_and_its_answer_is_not_an_error():
    calls = []

    @tool(fallback="old_index")
    def index():
        """Search the live code index."""
        calls.append(1)
        raise TransientError("timed out")

    told, result, _ = ask([index, old_index], "index")
    assert (told["content"], told["is_error"], len(calls)) == ("3 callers", False, 3)
    assert result.fallbacks == ["tool:index->old_index"]


def test_found_nothing_is_a_success_and_a_reported_failure_is_not():
    @tool
    def callers():
        """List the callers of a function."""
        return ToolResult(summary="no callers", data={"matches": []})

    @tool
    def push():
        """Push the branch."""
        return ToolResult(status="failed", category="business", retryable=False,
                          summary="the branch is protected: open a pull request")

    assert ask([callers], "callers")[0]["is_error"] is False
    told = ask([push], "push")[0]
    assert told["is_error"] is True and '"category":"business","retryable":false' in told["content"]


@pytest.mark.parametrize("stop", sorted(UNFINISHED))
def test_a_reply_that_is_not_whole_is_never_taken_for_the_answer(stop):
    class Cut(FakeModel):
        def step(self, *a):
            return {**super().step(*a), "stop": stop}

    result = Harness([Cut(["Half an ans"])], ToolRegistry([])).run("u", "s", "t", structured=True)
    assert (result.status, result.stop_reason) == ("degraded", "truncated")
    assert UNFINISHED[stop] in result.answer


def test_an_open_model_that_hits_its_limit_says_so():
    class Client:
        def chat(self, **kw):
            return {"message": {"content": "Half an ans"}, "done_reason": "length"}

    result = Harness([OllamaClient("m", client=Client())], ToolRegistry([])).run(
        "u", "s", "t", structured=True)
    assert result.stop_reason == "truncated"


def test_the_audit_names_thin_and_look_alike_descriptions():
    @tool
    def search_code():
        """Searches the project."""

    @tool
    def search_docs():
        """Searches the projects."""

    @tool
    def read_file():
        """Read one file by its path from the repository root. Use search_code to find the path."""

    ids = {f.id for f in audit(Harness([FakeModel([])], ToolRegistry(
        [search_code, search_docs, read_file]))).findings}
    assert {"R2.thin-description:search_code", "R2.similar-tools:search_code,search_docs"} <= ids
    assert not any("read_file" in i for i in ids if i.startswith("R2."))


def test_setup_for_claude_keeps_the_rules_a_team_already_has(tmp_path):
    (tmp_path / "AGENTS.md").write_text("Run make lint.\n")
    for _ in range(2):
        assert main(["init", "--all", "--path", str(tmp_path)]) == 0
    text = (tmp_path / "CLAUDE.md").read_text()
    assert text.startswith("@AGENTS.md\n") and text.count("@AGENTS.md") == 1
    assert (tmp_path / ".agents/skills/sarathi/SKILL.md").exists()
    assert ".agents/skills/sarathi/SKILL.md" in (tmp_path / "AGENTS.md").read_text()


# ---------------------------------------------------------------- answers that need another try
class Bug(BaseModel):
    file: str
    line: int | None


def answer(script, verify_retries=1, **kw):
    model = Spy(script)
    agent = Harness([model], ToolRegistry([]), verify_retries=verify_retries, **kw)
    return agent.run("u", "s", "t", structured=True), model


def test_a_wrong_format_goes_back_with_the_exact_error():
    result, model = answer(['{"file": "a.py", "line": "secret-value"}', '{"file": "a.py", "line": 3}'],
                           output_validator=OutputValidator(schema=Bug))
    assert result.status == "ok" and "line: Input should be a valid integer" in model.seen[-1]["content"]
    assert "secret-value" not in model.seen[-1]["content"]

    result, _ = answer(["not json"], verify_retries=0, output_validator=OutputValidator(schema=Bug))
    assert result.stop_reason == "output_rejected" and "not JSON" in result.unresolved[0]


def test_a_leaked_key_is_never_sent_back_for_another_try():
    result, model = answer(["key AKIAABCDEFGHIJKLMNOP", "clean"], output_validator=OutputValidator())
    assert result.stop_reason == "output_rejected" and len(model.seen) == 1


def test_a_missing_fact_is_not_asked_for_twice():
    result, model = answer(["no commit named", "abc123"], verify_retries=3, verifier=lambda text, view:
                           Verdict(passed=False, fixable=False, reasons=["the log has no commit"]))
    assert result.stop_reason == "verification_failed" and result.unresolved == ["the log has no commit"]
    assert len(model.seen) == 1


def test_a_misspelled_argument_is_refused_and_a_simpler_backup_still_runs():
    ran = []

    @tool(risk=Risk.WRITE)
    def set_flag(name: str, value: bool = True):
        """Turn a feature flag on or off."""
        ran.append((name, value))

    model = Spy([("set_flag", {"name": "beta", "valeu": False}), "done"])
    Harness([model], ToolRegistry([set_flag])).run("u", "s", "t")
    assert ran == [] and "valeu" in model.seen[-1]["content"][0]["content"]

    @tool(fallback="grep")
    def index(text: str, limit: int = 5):
        """Search the live code index."""
        raise TransientError("down")

    @tool
    def grep(text: str):
        """Search the files directly."""
        return f"found {text}"

    model = Spy([("index", {"text": "x", "limit": 2}), "done"])
    Harness([model], ToolRegistry([index, grep]), retry_base=0).run("u", "s", "t")
    assert model.seen[-1]["content"][0]["content"] == "found x"


def test_the_judge_reads_what_the_tools_returned():
    @tool
    def run_tests():
        """Run the test suite."""
        return "collected 40 items " + "." * 100 + " 1 failed: test_login"

    judge = Spy(['{"passed": false, "reasons": ["a test failed"]}'])
    agent = Harness([FakeModel([("run_tests", {}), "all pass"])], ToolRegistry([run_tests]),
                    verifier=Judge(judge))
    assert agent.run("u", "s", "t", structured=True).verified is False
    assert "1 failed: test_login" in judge.seen[0]["content"]
