"""Failures an agent can act on: what kind it was, and whether the reply was even whole."""
import pytest

from safe_agent_harness import (CircuitBreaker, FakeModel, Harness, MemorySink, OllamaClient,
                                ToolRegistry, ToolResult, Tracer, TransientError, tool)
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
    assert (told["content"], "is_error" in told, len(calls)) == ("3 callers", False, 3)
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

    assert "is_error" not in ask([callers], "callers")[0]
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
