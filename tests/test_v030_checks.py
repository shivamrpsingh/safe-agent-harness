"""0.3.0: structured tool results, an acceptance verifier, and approval requests with evidence."""

import json

from pydantic import BaseModel

from safe_agent_harness import (ApprovalRequest, FailureLog, FakeModel, Harness, MemorySink, Risk,
                                Tool, ToolRegistry, ToolResult, Tracer, Verdict, allow_all,
                                policy_approver)


class Order(BaseModel):
    order_id: str


class Refund(BaseModel):
    order_id: str
    idempotency_key: str


class Spy(FakeModel):
    """Records the messages the model was shown at each step."""

    def step(self, system, messages, tools):
        self.shown = json.dumps(messages, default=str)
        return super().step(system, messages, tools)


# ---------------------------------------------------------------- item 5: tool results
def test_an_environment_failure_is_told_apart_from_a_real_failure():
    def run_checks(args):
        return ToolResult(status="environment_failure", summary="test database did not start",
                          log_ref="logs/run-41.txt", data={"checks_executed": 0})

    sink, failures, model = MemorySink(), FailureLog(), Spy([("checks", {"order_id": "A1"}), "done"])
    h = Harness([model], ToolRegistry([Tool("checks", "run checks", Order, run_checks)]),
                tracer=Tracer(sink), failures=failures, retry_base=0)
    h.run("u", "s", "verify the fix")

    assert "environment_failure" in model.shown and "logs/run-41.txt" in model.shown
    event = sink.of("tool_result")[0]
    assert event["status"] == "environment_failure" and event["log_ref"] == "logs/run-41.txt"
    assert failures.items[0]["where"] == "tool:checks"


def test_a_successful_result_carries_the_resource_it_created():
    sink = MemorySink()
    tools = ToolRegistry([Tool("open_pr", "open a PR", Order,
                               lambda a: ToolResult(summary="opened", resource_id="pr-17"))])
    Harness([FakeModel([("open_pr", {"order_id": "A1"}), "done"])], tools,
            tracer=Tracer(sink), retry_base=0).run("u", "s", "open it")
    event = sink.of("tool_result")[0]
    assert event["status"] == "ok" and event["resource_id"] == "pr-17"


def test_a_plain_string_result_still_works():
    sink = MemorySink()
    tools = ToolRegistry([Tool("lookup", "look up", Order, lambda a: "shipped")])
    Harness([FakeModel([("lookup", {"order_id": "A1"}), "done"])], tools,
            tracer=Tracer(sink), retry_base=0).run("u", "s", "where")
    assert sink.of("tool_result")[0]["result"] == "shipped"


def test_a_failed_result_from_an_irreversible_tool_frees_the_key():
    sent, attempts = [], []

    def refund(args):
        attempts.append(1)
        if len(attempts) == 1:
            return ToolResult(status="failed", summary="order not found")
        sent.append(args.order_id)
        return ToolResult(summary="refunded", resource_id="rf-1")

    call = ("refund", {"order_id": "A1", "idempotency_key": "k1"})
    h = Harness([FakeModel([call, call, "done"])],
                ToolRegistry([Tool("refund", "refund", Refund, refund, Risk.IRREVERSIBLE)]),
                approver=allow_all, retry_base=0)
    assert h.run("u", "s", "refund") == "done"
    assert sent == ["A1"]


# ---------------------------------------------------------------- item 6: verifier
def make(script, **kw):
    return Harness([Spy(script)], ToolRegistry(), retry_base=0, **kw)


def test_without_a_verifier_nothing_is_claimed():
    result = make(["done"]).run("u", "s", "t", structured=True)
    assert result.verified is None


def test_a_failed_verification_is_not_reported_as_finished():
    sink = MemorySink()
    h = make(["the fix is in"], verifier=lambda answer, run: False, tracer=Tracer(sink))
    result = h.run("u", "s", "fix login", structured=True)
    assert result.status == "degraded" and result.stop_reason == "verification_failed"
    assert result.verified is False
    assert sink.of("verification_failed")


def test_the_agent_is_sent_back_with_the_reasons_and_can_pass():
    def verifier(answer, run):
        if "SSO" in answer:
            return Verdict(passed=True, artifact="commit-abc123")
        return Verdict(passed=False, reasons=["SSO login was not checked"])

    h = make(["password login works", "password and SSO login work"], verifier=verifier,
             verify_retries=1)
    result = h.run("u", "s", "fix login", structured=True)
    assert result.answer == "password and SSO login work"
    assert result.status == "ok" and result.verified is True and result.artifact == "commit-abc123"
    assert "SSO login was not checked" in h.models[0].shown


def test_retries_run_out():
    h = make(["a", "b", "c"], verify_retries=1,
             verifier=lambda answer, run: Verdict(passed=False, reasons=["still wrong"]))
    result = h.run("u", "s", "t", structured=True)
    assert result.stop_reason == "verification_failed"
    assert "still wrong" in result.unresolved


def test_a_verifier_that_crashes_fails_closed():
    def broken(answer, run):
        raise RuntimeError("verifier is down")

    result = make(["done"], verifier=broken).run("u", "s", "t", structured=True)
    assert result.verified is False and result.stop_reason == "verification_failed"


def test_the_verifier_sees_the_task_and_what_was_done():
    seen = {}

    def verifier(answer, run):
        seen.update(run)
        return True

    tools = ToolRegistry([Tool("lookup", "look up", Order, lambda a: "shipped")])
    Harness([FakeModel([("lookup", {"order_id": "A1"}), "done"])], tools, retry_base=0,
            verifier=verifier).run("u", "s", "where is A1")
    assert seen["task"] == "where is A1" and seen["done"] and seen["trace_id"]


# ---------------------------------------------------------------- item 7: approval requests
REFUND = ("refund", {"order_id": "A1", "idempotency_key": "k1"})


def refund_tools():
    return ToolRegistry([
        Tool("lookup", "look up", Order, lambda a: "A1: delivered damaged"),
        Tool("refund", "Refund an order in full", Refund, lambda a: "refunded", Risk.IRREVERSIBLE,
             undo="Cannot be undone. Contact finance to claw it back."),
    ])


def test_an_approver_can_ask_for_the_evidence():
    got = []

    def approver(tool, args, request):
        got.append(request)
        return True

    Harness([FakeModel([("lookup", {"order_id": "A1"}), REFUND, "done"])], refund_tools(),
            approver=approver, retry_base=0).run("u", "s", "A1 arrived broken, refund it")

    request = got[0]
    assert isinstance(request, ApprovalRequest)
    assert request.tool == "refund" and request.args["order_id"] == "A1"
    assert request.task == "A1 arrived broken, refund it"
    assert request.description == "Refund an order in full"
    assert "Cannot be undone" in request.undo
    assert any("lookup" in step for step in request.recent)
    assert request.trace_id


def test_a_two_argument_approver_still_works():
    sink = MemorySink()
    Harness([FakeModel([REFUND, "done"])], refund_tools(), approver=lambda tool, args: True,
            tracer=Tracer(sink), retry_base=0).run("u", "s", "refund")
    assert sink.of("approval_requested") and sink.of("approval_granted")


def test_policy_approver_hands_the_request_to_the_person_it_escalates_to():
    got = []

    def human(tool, args, request):
        got.append(request)
        return False

    approver = policy_approver({"refund": lambda a: False}, escalate=human)
    Harness([FakeModel([REFUND, "done"])], refund_tools(), approver=approver,
            retry_base=0).run("u", "s", "refund A1")
    assert got and got[0].tool == "refund"
