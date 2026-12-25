"""0.3.0: evals report what each case cost, and logged failures become draft cases."""

from pydantic import BaseModel

from safe_agent_harness import (EvalCase, FailureLog, FakeModel, Harness, Tool, ToolRegistry,
                                draft_cases_from_failures, run_evals)
from safe_agent_harness.cli import main


class Order(BaseModel):
    order_id: str


def make_harness(case, tracer):
    tools = ToolRegistry([Tool("lookup", "look up", Order, lambda a: "shipped", dollars=0.25)])
    return Harness([FakeModel(case.model_script, dollars=0.5)], tools, tracer=tracer, retry_base=0)


CASES = [
    EvalCase("one step", "say hi", lambda answer, trace: answer == "hi", ["normal"], ["hi"]),
    EvalCase("two steps", "where is A1", lambda answer, trace: answer == "shipped", ["normal"],
             [("lookup", {"order_id": "A1"}), "shipped"]),
]


# ---------------------------------------------------------------- item 10: cost per case
def test_each_case_reports_steps_cost_and_why_it_stopped():
    report = run_evals(make_harness, CASES)
    one, two = report.results
    assert (one.steps, one.cost, one.stop_reason) == (1, 0.5, "completed")
    assert (two.steps, two.cost) == (2, 1.25)          # two model steps and one paid tool call
    assert two.seconds >= 0


def test_the_report_totals_the_run_so_two_versions_can_be_compared():
    report = run_evals(make_harness, CASES)
    assert report.totals() == {"cases": 2, "passed": 2, "steps": 3, "cost": 1.75,
                               "seconds": report.totals()["seconds"]}
    text = report.summary()
    assert "pass rate: 100% (2/2)" in text
    assert "3 steps" in text and "$1.75" in text


# ---------------------------------------------------------------- item 9: failures to cases
def failures():
    log = FailureLog()
    log.record("t1", "tool:lookup_order", "timeout", {"order_id": "A1"}, task="Where is order A1?")
    log.record("t2", "tool:lookup_order", "timeout", {"order_id": "B2"}, task="Where is order A1?")
    log.record("t3", "budget", "step limit 6 reached", {"task": "Check A1 forever"},
               task="Check A1 forever")
    return log


def test_logged_failures_become_draft_cases():
    source = draft_cases_from_failures(failures())
    compile(source, "drafts.py", "exec")                         # it is valid Python
    assert source.count("EvalCase(") == 2                        # the repeated failure is one case
    assert "'Where is order A1?'" in source and "'Check A1 forever'" in source
    assert "tool:lookup_order" in source and "seen 2 times" in source


def test_a_draft_case_fails_until_someone_writes_its_check():
    namespace = {}
    exec(draft_cases_from_failures(failures()), namespace)
    case = namespace["CASES"][0]
    assert isinstance(case, EvalCase) and "draft" in case.tags
    assert case.check("anything", None) is False


def test_drafts_can_be_made_from_the_failure_file(tmp_path, capsys):
    path = tmp_path / "failures.jsonl"
    log = FailureLog(str(path))
    log.record("t1", "output", "response contains api_key", {"task": "Print the key"},
               task="Print the key")
    assert main(["evals-from-failures", str(path)]) == 0
    assert "'Print the key'" in capsys.readouterr().out


def test_no_failures_gives_an_empty_list():
    namespace = {}
    exec(draft_cases_from_failures([]), namespace)
    assert namespace["CASES"] == []
