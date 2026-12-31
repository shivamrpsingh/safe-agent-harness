"""The coding-agent examples do what they say, and the guide covers every decision once."""
import importlib.util
import json
import re
from pathlib import Path

import pytest

from safe_agent_harness import FakeModel, Harness, Risk, ToolRegistry

ROOT = Path(__file__).parent.parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "examples" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


code, team, mcp = load("code_agent"), load("review_team"), load("mcp_tools")


@pytest.fixture
def use(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\ny = 1\n")
    (tmp_path / ".env").write_text("KEY=x\n")
    (tmp_path / "bin").write_bytes(b"\xff\xfex = 1")
    tools = {t.name: t for t in code.code_tools(tmp_path)}
    return lambda name, **args: tools[name].fn(tools[name].args_model(**args))


def test_an_agent_that_changed_nothing_is_not_verified(tmp_path):
    (tmp_path / "app.py").write_text("x = 1\n")
    r = code.coding_agent(FakeModel(["All fixed."]), tmp_path).run("u", "s", "fix x", structured=True)
    assert (r.verified, r.stop_reason, r.steps) == (False, "verification_failed", 2)


def test_an_edit_changes_exactly_one_place_or_says_why_not(use, tmp_path):
    assert "appears 2 times" in use("edit_file", path="a.py", old="= 1", new="= 2").summary
    assert use("edit_file", path="a.py", old="", new="z").status == "failed"
    assert "nothing would change" in use("edit_file", path="a.py", old="x = 1", new="x = 1").summary
    assert (tmp_path / "a.py").read_text() == "x = 1\ny = 1\n"
    assert use("edit_file", path="a.py", old="x = 1", new="x = 2").status == "ok"
    assert (tmp_path / "a.py").read_text() == "x = 2\ny = 1\n"


def test_no_path_leaves_the_project_and_nothing_found_is_not_an_error(use):
    for call in (("read_file", {"path": "../x"}), ("read_file", {"path": "/etc/hosts"}),
                 ("find_files", {"pattern": "../*"}), ("search_code", {"text": "x", "pattern": "/etc/*"})):
        with pytest.raises(PermissionError):
            use(call[0], **call[1])
    assert use("search_code", text="nowhere").status == "ok"
    assert use("search_code", text="KEY").data["matches"] == []
    assert "1 binary files not searched" in use("search_code", text="x = 1").summary


def test_a_link_out_of_the_project_and_hidden_files_stay_shut(use, tmp_path, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside")
    (outside / "secret.txt").write_text("TOPSECRET")
    (tmp_path / "link").symlink_to(outside)
    assert use("search_code", text="TOPSECRET", pattern="link/*").data["matches"] == []
    (tmp_path / ".env").write_text("KEY=TOPSECRET")
    (tmp_path / "notes.txt").symlink_to(tmp_path / ".env")
    assert use("search_code", text="TOPSECRET", pattern="*").data["matches"] == []
    for path in (".env", ".GIT/config", "link/secret.txt"):
        with pytest.raises(PermissionError):
            use("read_file", path=path)
    marked = {t.name for t in code.code_tools(tmp_path) if t.untrusted_output}
    assert marked == {"search_code", "read_file", "run_tests"}


def test_a_broken_caller_outside_the_change_is_reported():
    ok = json.dumps({"findings": [], "interfaces": []})
    found = json.dumps({"interfaces": [], "findings": [{"file": "api.py", "line": 4, "severity": "blocking",
                                                        "claim": "old order", "evidence": "login(e, p)"}]})
    report = team.review({"auth.py": "+1"}, lambda name: FakeModel([ok if name == "auth.py" else found]))
    assert [f.file for f in report.findings] == ["api.py"]


def test_an_untested_edit_is_sent_back(tmp_path):
    (tmp_path / "app.py").write_text("n = 1\n")
    (tmp_path / "test_app.py").write_text("from app import n\nassert n == 3\n")
    edit = ("edit_file", {"path": "app.py", "old": "n = 1", "new": "n = 2"})
    fix = ("edit_file", {"path": "app.py", "old": "n = 2", "new": "n = 3"})
    run = lambda *s: code.coding_agent(FakeModel(list(s)), tmp_path).run("u", "s", "t", structured=True)  # noqa: E731
    assert run(edit, "done", ("run_tests", {}), "done").stop_reason == "verification_failed"
    assert run(fix, "done", ("run_tests", {}), "done").verified is True


def test_a_reader_that_failed_is_a_named_gap():
    ok = json.dumps({"findings": [], "interfaces": []})
    report = team.review({"a.py": "+1", "b.py": "+2"},
                         lambda name: FakeModel(["not json", "still not"] if name == "b.py" else [ok]))
    assert report.reviewed == ["a.py"] and report.not_reviewed == {"b.py": "output_rejected"}


def test_a_server_tool_is_irreversible_until_you_say_otherwise():
    tool = mcp.mcp_tool(lambda n, a: {"content": [], "isError": True}, "x", "Does a thing.", mcp.Symbol)
    assert tool.risk is Risk.IRREVERSIBLE and tool.untrusted_output
    result = Harness([FakeModel([("x", {"symbol": "a", "idempotency_key": "1"}), "done"])],
                     ToolRegistry([tool]), approver=lambda n, a: True).run("u", "s", "t", structured=True)
    assert result.unresolved == ["x: outcome unknown (idempotency_key 1)"]


def test_the_guide_and_the_pictures_cover_all_thirty_decisions():
    want = {f"{d}.{n}" for d, count in enumerate((7, 5, 6, 6, 6), 1) for n in range(1, count + 1)}
    guide = (ROOT / "skills/sarathi/references/architect.md").read_text()
    assert sorted(re.findall(r"^\*\*(\d\.\d) ", guide, re.M)) == sorted(want)
    pictures = "".join(re.findall(r"```mermaid(.+?)```", (ROOT / "docs/architect.md").read_text(), re.S))
    assert want - set(re.findall(r"\b\d\.\d\b", pictures)) == set()


def test_every_file_the_guide_names_exists():
    text = "".join((ROOT / p).read_text() for p in ("skills/sarathi/references/architect.md", "skills/sarathi/SKILL.md"))
    for path in re.findall(r"`(examples/[\w./]+)`", text):
        assert (ROOT / path).exists(), path
