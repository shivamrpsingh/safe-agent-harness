"""Where a model may send the work, a worker's own faults, and the page for the next team."""
import re
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from safe_agent_harness import (AnthropicClient, Budget, FakeModel, Harness, Judge, OllamaClient, OpenAIClient, Risk,
                                ToolRegistry, allow_all, policy_approver, tool)
from safe_agent_harness.audit import outside
from safe_agent_harness.cli import main
from safe_agent_harness.handoff import END, OPEN, STOPS, page, problems

ROOT = Path(__file__).resolve().parents[1]
EU = "bedrock-runtime.eu-central-1.amazonaws.com"


def at(url, name="claude-opus-5-6"):
    return AnthropicClient(name, client=NS(base_url=url))


@tool
def look(q: str):
    """Look an order up by its number and return its state, date and total."""


@tool(risk=Risk.IRREVERSIBLE, undo="Ask finance to void it the same day.")
def refund(order: str):
    """Refund an order in full to the card it was paid with. SECRET"""


def make(models=None, tools=(look, refund), **kw):
    return Harness(models or [FakeModel([], name="big"), FakeModel([], name="small")], ToolRegistry(list(tools)),
                   name="desk", system="Help with orders. Never promise a date.", env="dev", **kw)


def test_every_model_stays_inside_the_boundary():
    eu, us = at(f"https://{EU}/"), at("https://api.anthropic.com")
    make([eu, at(f"https://{EU}/", "eu.anthropic.claude-sonnet-5-6")], model_hosts=[EU])
    make([OllamaClient("q", client=object()), OpenAIClient("g", client=NS(base_url="https://eu.api.openai.com/v1"))],
         model_hosts=["127.0.0.1", "openai.com"])           # a listed name covers its subdomains
    for wrong, said in (({"models": [eu, us]}, "api.anthropic.com"),
                        ({"models": [eu], "verifier": Judge(us)}, "api.anthropic.com"),
                        ({"models": [eu], "tools": [make([us]).as_tool("helper", "Helps.")]}, "api.anthropic.com"),
                        ({"models": [at(f"https://{EU}/", "global.anthropic.claude-opus-5-6")]}, "anywhere"),
                        ({"models": [at(f"https://{EU}/", "arn:aws:bedrock:eu-central-1:1:inference-profile/global.anthropic.x")]}, "anywhere"),
                        ({"models": [NS(name="m", host=EU, client=NS(base_url="https://us.example"))]}, "us.example"),
                        ({"models": [at(f"https://{EU}.evil.example/")]}, "evil"),
                        ({"models": [FakeModel([])]}, "does not say")):
        with pytest.raises(ValueError, match=said):
            make(**wrong, model_hosts=[EU])
    for host in ("api.example.com", "https://API.Example.com/v1", "api.example.com:8443"):
        assert outside(make([OllamaClient("q", client=object(), host=host)]), (a for a in ["b.com", "API.example.com"])) == []
    with pytest.raises(ValueError, match="list"):
        make([eu], model_hosts=EU)


def test_the_audit_looks_inside_a_worker_and_at_the_names_in_a_policy():
    lead = make(tools=[make(approver=allow_all).as_tool("helper", "Helps with refunds of all kinds, by order number.")])
    assert [f.id for f in lead.audit().blocking] == ["P4.allow-all@helper"]
    typo = make(approver=policy_approver({"refnud": lambda a: True}))
    assert "P4.rule-for-unknown-tool:refnud" in [f.id for f in typo.audit().advice]

    class Own:                              # an approver of your own, with its own idea of rules
        rules = [{"tool": "refund", "max": 50}]

        def escalate(self):
            """Something else entirely."""

        def __call__(self, tool, args, request):
            return False
    assert make(approver=Own()).run("u", "s", "t") and "`Own`" in page(make(approver=Own()))
    assert "nobody: it always goes through" in page(make(approver=policy_approver({}, escalate=allow_all)))
    lead = make(tools=[make(approver=allow_all, preflight_ignore=["P4.allow-all"]).as_tool("helper", "Helps.")])
    top = make(tools=[lead.as_tool("mid", "Leads the helper.")])
    assert "P4.allow-all@helper@mid" in [f.id for f in top.audit().advice]
    assert not lead.audit().blocking        # accepted for the worker, so still named but not blocking
    # one approver for the whole team: its rules apply to whoever has the tool
    team = policy_approver({"refund": lambda a: True, "look": lambda a: True, "refnud": lambda a: True})
    lead = make(tools=[refund, make(tools=[look], approver=team).as_tool("helper", "Helps.")], approver=team)
    assert [f.id for f in lead.audit().advice if "unknown" in f.id] == ["P4.rule-for-unknown-tool:refnud"]
    # lead and grandchild share one approver; the worker between them has its own, with a mistake in it
    low = make(tools=[look], approver=team)
    mid = make(tools=[refund, low.as_tool("low", "Helps.")], approver=policy_approver({"lok": lambda a: True}))
    lead = make(tools=[refund, mid.as_tool("mid", "Helps.")], approver=team)
    assert sorted(f.id for f in lead.audit().advice if "unknown" in f.id) == [
        "P4.rule-for-unknown-tool:lok@mid", "P4.rule-for-unknown-tool:refnud"]


def test_the_page_says_who_decides():
    def row(h, name):
        return next(line for line in page(h).splitlines() if line.startswith(f"| `{name}`"))
    assert "nobody: it is refused" in row(make(), "refund") and "| the model |" in row(make(), "look")
    assert "nobody: it always goes through" in row(make(approver=allow_all), "refund")

    def slack(tool, args, request):
        return False
    policy = make(approver=policy_approver({"refund": lambda a: False}, escalate=slack), before_tool=lambda *a: None)
    assert "a rule in code, then the approval rule, else `slack`" in row(policy, "refund")
    assert "a person must check" in row(policy, "refund") and "Ask finance" in row(policy, "refund")

    @dataclass
    class Desk:                             # has no hash
        def __call__(self, tool, args, request):
            return False
    assert "`Desk`" in row(make(approver=Desk()), "refund")

    @tool(risk=Risk.WRITE, fallback="look")
    def note(q: str):
        """Write a note about an order for the next colleague to read."""
    assert "may have happened; `look` is used" in row(make(tools=[look, note]), "note")
    assert "| 1,000,001 |" in page(make(budget=lambda: Budget(max_tokens=1_000_001)))
    said = page(make())
    assert "`small` answers" in said and "never promise" in said.lower() and all(f"`{s}`" in said for s in STOPS)


def test_the_page_keeps_what_people_wrote_and_notices_what_changed():
    first = page(make())
    assert first == page(make()) and len(problems(make(), first)) == 8
    theirs = first.replace(OPEN, "Ada, ada's team")
    assert problems(make(), theirs) == []
    now = make(tools=[look])
    assert "no longer matches" in problems(now, theirs)[0]
    again = page(now, theirs)
    with pytest.raises(ValueError, match="no mark"):        # never thrown away
        page(now, theirs.replace(END, ""))
    assert problems(now, again) == [] and "Ada, ada's team" in again and again.count(END) == 1


def test_the_command_writes_checks_and_leaves_a_foreign_file_alone(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AGENT_ENV", "dev")          # the command sets it for the agent's file
    agent, out = tmp_path / "desk.py", tmp_path / "docs" / "HANDOFF.md"
    key = "sk-ant-" + "a1" * 12
    agent.write_text(f"from safe_agent_harness import *\nagent = Harness([FakeModel(['x'])], ToolRegistry([]), system='Use {key}')\n")
    assert main(["handoff", str(agent), "-o", str(out), "--check"]) == 1       # there is no page yet
    assert not out.exists()
    assert main(["handoff", str(agent), "-o", str(out)]) == 0
    assert "**production**" in out.read_text() and key not in out.read_text()
    assert main(["handoff", str(agent), "-o", str(out), "--check"]) == 1 and "still open: Owner" in capsys.readouterr().out
    out.write_text(out.read_text().replace(OPEN, "known"))
    assert main(["handoff", str(agent), "-o", str(out), "--check"]) == 0
    out.write_text("# My own notes")
    assert main(["handoff", str(agent), "-o", str(out)]) == 1 and out.read_text() == "# My own notes"


def test_the_professional_guide_covers_all_39_decisions_and_names_only_what_exists():
    import safe_agent_harness as sah
    guide = (ROOT / "skills/sarathi/references/professional.md").read_text()
    want = {f"{d}.{n}" for d, count in enumerate((6, 6, 8, 7, 6, 3, 3), 1) for n in range(1, count + 1)}
    assert sorted(re.findall(r"^\*\*(\d\.\d) ", guide, re.M)) == sorted(want)
    source = "".join(p.read_text() for p in (ROOT / "src/safe_agent_harness").glob("*.py"))
    for name in re.findall(r"`(\w+)(?:\(\)|=|\()", guide):
        assert hasattr(sah, name) or re.search(rf"\b{name}\b", source), name
