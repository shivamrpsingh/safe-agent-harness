"""The CI example fails closed: only a finished review with nothing blocking passes."""
import importlib.util
import json
import re
from pathlib import Path

import pytest

from safe_agent_harness.cli import main as cli

CI = Path(__file__).parent.parent / "examples" / "ci"
spec = importlib.util.spec_from_file_location("check_findings", CI / "check_findings.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def finding(**kw):
    return {"file": "a.py", "line": 3, "severity": "advice", "category": "bug",
            "problem": "Off by one", "failure": "n=0", "fix": "use >=", **kw}


def run(tmp_path, found=(), prior=None, **kw):
    (tmp_path / "run.json").write_text(json.dumps(
        {"subtype": "success", "is_error": False, "structured_output": {"findings": list(found)}, **kw}))
    args = [str(tmp_path / "run.json")]
    if prior is not None:
        (tmp_path / "prior.json").write_text(json.dumps(prior))
        args.append(str(tmp_path / "prior.json"))
    return check.main(args)


def test_only_a_finished_review_with_nothing_blocking_passes(tmp_path):
    assert run(tmp_path) == 0 and run(tmp_path, [finding()]) == 0
    assert run(tmp_path, [finding(severity="blocking")]) == 1


@pytest.mark.parametrize("broken", [{"structured_output": None}, {"subtype": "error_max_turns"},
                                    {"is_error": True}, {"structured_output": {"findings": [{}]}}, {"structured_output": []},
                                    {"structured_output": {"findings": [finding(problem=3)]}}])
def test_a_review_that_did_not_happen_fails(tmp_path, broken):
    assert run(tmp_path, **broken) == 2
    (tmp_path / "empty.json").write_text("")
    assert check.main([str(tmp_path / "empty.json")]) == 2 == check.main([str(tmp_path / "none")])


def test_a_known_finding_is_not_posted_again_but_still_blocks(tmp_path, capsys):
    old = finding(severity="blocking")
    assert run(tmp_path, [finding(severity="blocking", line=9), finding(file="b.py")], [old]) == 1
    assert [f["file"] for f in json.loads(capsys.readouterr().out)] == ["b.py"]


def test_the_workflow_keeps_its_limits_and_cannot_write():
    text = (CI / "agent-review.yml").read_text()
    assert not re.search(r"^    if:", text, re.M)       # a skipped job counts as a pass
    for part in (" -p ", "--text", '> "$RUNNER_TEMP/pr.diff"', "--json-schema", "--max-turns", "--max-budget-usd", "timeout-minutes",
                 'contents: read', '--tools "Read"', "origin/$BASE:"):
        assert part in text
    assert ": write" not in text


def test_the_audit_prints_json(tmp_path, capsys):
    (tmp_path / "agent.py").write_text(
        "from safe_agent_harness import FakeModel, Harness, ToolRegistry\n"
        "agent = Harness([FakeModel([])], ToolRegistry([]))\n")
    assert cli(["audit", str(tmp_path / "agent.py"), "--json"]) == 0
    assert any(f["id"] == "P1.single-model" for f in json.loads(capsys.readouterr().out)["findings"])
