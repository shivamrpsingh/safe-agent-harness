"""0.4.0: less boilerplate, a built-in audit, a scaffold, and traces that hold no PII."""

import subprocess
import sys
from typing import Annotated

import pytest
from pydantic import BaseModel, ConfigDict, Field

from safe_agent_harness import (FailureLog, FakeModel, Harness, MemorySink, OutputValidator,
                                Risk, Tool, ToolRegistry, Tracer, allow_all, deny_all,
                                policy_approver, tool)
from safe_agent_harness.cli import main


class Pay(BaseModel):
    order_id: str


def run(script, tools, **kw):
    sink = MemorySink()
    h = Harness([FakeModel(script)], ToolRegistry(tools), tracer=Tracer(sink), retry_base=0, **kw)
    return h, sink


# ---------------------------------------------------------------- the key is in the schema
def test_an_irreversible_tool_tells_the_model_to_send_a_key():
    spec = Tool("pay", "pay", Pay, lambda a: "sent", Risk.IRREVERSIBLE).spec()
    schema = spec["input_schema"]
    assert "idempotency_key" in schema["properties"]
    assert "idempotency_key" in schema["required"]
    assert "retry" in schema["properties"]["idempotency_key"]["description"]


def test_other_tools_are_not_asked_for_a_key():
    schema = Tool("look", "look", Pay, lambda a: "x").spec()["input_schema"]
    assert "idempotency_key" not in schema["properties"]


def test_a_model_that_declares_the_key_keeps_its_own_definition():
    class WithKey(BaseModel):
        order_id: str
        idempotency_key: str = Field(min_length=8, description="mine")

    schema = Tool("pay", "pay", WithKey, lambda a: "sent", Risk.IRREVERSIBLE).spec()["input_schema"]
    assert schema["properties"]["idempotency_key"]["description"] == "mine"


def test_the_key_does_not_break_a_model_that_forbids_extra_fields():
    class Strict(BaseModel):
        model_config = ConfigDict(extra="forbid")
        order_id: str

    sent = []
    h, sink = run([("pay", {"order_id": "A1", "idempotency_key": "pay-A1-1"}), "done"],
                  [Tool("pay", "pay", Strict, lambda a: sent.append(a.order_id) or "sent",
                        Risk.IRREVERSIBLE)], approver=allow_all)
    assert h.run("u", "s", "pay") == "done"
    assert sent == ["A1"] and not sink.of("args_rejected")


# ---------------------------------------------------------------- tools from a signature
def test_a_tool_can_be_made_from_a_typed_function():
    @tool(risk=Risk.WRITE)
    def set_status(order_id: Annotated[str, Field(pattern=r"^[A-Z]\d+$")], status: str = "open"):
        """Set an order's status.

        Not for new orders: use create_order.
        """
        return f"{order_id} is {status}"

    assert set_status.name == "set_status"
    assert set_status.description == ("Set an order's status.\n\n"
                                      "Not for new orders: use create_order.")
    assert set_status.risk is Risk.WRITE
    props = set_status.spec()["input_schema"]["properties"]
    assert set(props) == {"order_id", "status"} and props["order_id"]["pattern"] == r"^[A-Z]\d+$"

    h, sink = run([("set_status", {"order_id": "A1"}), ("set_status", {"order_id": "bad"}), "ok"],
                  [set_status])
    h.run("u", "s", "open A1")
    assert sink.of("tool_result")[0]["result"] == "A1 is open"
    assert len(sink.of("args_rejected")) == 1                # the pattern is enforced


def test_the_bare_decorator_works_for_a_read_tool():
    @tool
    def lookup(order_id: str):
        """Look up an order."""
        return "shipped"

    assert lookup.name == "lookup" and lookup.risk is Risk.READ


def test_a_function_with_no_docstring_or_an_untyped_argument_is_refused():
    with pytest.raises(ValueError, match="docstring"):
        @tool
        def nameless(order_id: str):
            return "x"

    with pytest.raises(TypeError, match="type"):
        @tool
        def untyped(order_id):
            """Look up an order."""
            return "x"


def test_the_original_form_still_works():
    @tool("pay", "Pay an order", Pay, risk=Risk.IRREVERSIBLE)
    def pay(a: Pay):
        return f"paid {a.order_id}"

    assert pay.name == "pay" and pay.args_model is Pay


# ---------------------------------------------------------------- traces hold no PII
def test_trace_events_are_redacted():
    h, sink = run([("look", {"order_id": "jane@example.com"}), "done"],
                  [Tool("look", "look", Pay, lambda a: "card 4111 1111 1111 1111")])
    h.run("u", "s", "find jane@example.com")
    text = str(sink.events)
    assert "jane@example.com" not in text and "4111 1111" not in text       # "4111" alone may be the time
    assert "[REDACTED:email]" in sink.of("run_start")[0]["task"]


def test_redaction_can_be_turned_off_for_a_private_sink():
    sink = MemorySink()
    Harness([FakeModel(["done"])], ToolRegistry(), tracer=Tracer(sink, redact=False),
            retry_base=0).run("u", "s", "find jane@example.com")
    assert "jane@example.com" in sink.of("run_start")[0]["task"]


def test_the_tool_still_receives_the_real_value():
    seen = []
    h, _ = run([("look", {"order_id": "jane@example.com"}), "done"],
               [Tool("look", "look", Pay, lambda a: seen.append(a.order_id) or "ok")])
    h.run("u", "s", "t")
    assert seen == ["jane@example.com"]


# ---------------------------------------------------------------- named agents, planned calls
def test_a_run_names_its_agent_and_lists_what_it_is_about_to_do():
    refund = Tool("refund", "refund", Pay, lambda a: "ok", Risk.IRREVERSIBLE)
    look = Tool("look", "look", Pay, lambda a: "ok")
    h, sink = run([[("look", {"order_id": "A1"}), ("refund", {"order_id": "A1",
                                                              "idempotency_key": "r-A1-1"})],
                   "done"], [look, refund], name="support", approver=allow_all)
    h.run("u", "s", "refund A1")
    assert sink.of("run_start")[0]["agent"] == "support"
    planned = sink.of("model_step")[0]["planned"]
    assert [(p["tool"], p["risk"]) for p in planned] == [("look", "read"), ("refund", "irreversible")]
    assert planned[1]["args"]["order_id"] == "A1"
    assert sink.of("model_step")[1]["planned"] == []


# ---------------------------------------------------------------- audit
class Order(BaseModel):
    order_id: str = Field(pattern=r"^[A-Z]\d+$")


def careful_agent(**kw):
    tools = ToolRegistry([
        Tool("lookup_order", "Look up an order", Order, lambda a: "shipped"),
        Tool("refund", "Refund an order", Order, lambda a: "ok", Risk.IRREVERSIBLE,
             reconcile=lambda a: None, undo="Finance can claw it back."),
    ])
    settings = dict(
        system="You refund damaged orders. Never change prices.",
        approver=policy_approver({"refund": lambda a: True}, escalate=deny_all),
        output_validator=OutputValidator(), stall_after=3,
        verifier=lambda answer, run: True, tracer=Tracer(MemorySink()),
        failures=FailureLog("failures.jsonl"),
    )
    settings.update(kw)
    return Harness([FakeModel(["a"]), FakeModel(["b"])], tools, **settings)


def test_a_careful_agent_passes_its_audit():
    report = careful_agent().audit()
    assert report.blocking == [], report.summary()
    assert report.ok


def test_the_audit_names_what_is_missing_and_how_to_fix_it():
    bare = Harness([FakeModel(["a"])], ToolRegistry([
        Tool("refund", "Refund an order", Pay, lambda a: "ok", Risk.IRREVERSIBLE)]))
    report = bare.audit()
    pointers = {f.pointer for f in report.findings}
    assert {"P1", "P2", "P3", "P4", "P8", "P9", "R4", "R5", "R6"} <= pointers
    by = {f.id: f for f in report.findings}
    assert "reconcile=" in by["R5.no-reconcile:refund"].fix
    assert "refund.order_id" in by["P3.unconstrained:refund.order_id"].message
    assert report.blocking == []                       # nothing here is unsafe, only unfinished
    assert "R5" in report.summary() and "advice" in report.summary()


def test_approving_everything_is_blocking():
    report = careful_agent(approver=allow_all).audit()
    assert [f.id for f in report.blocking] == ["P4.allow-all"]
    assert not report.ok


def test_a_write_named_tool_tagged_read_is_blocking():
    tools = ToolRegistry([Tool("delete_order", "Delete an order", Order, lambda a: "gone")])
    report = Harness([FakeModel(["a"])], tools).audit()
    assert "P4.read-named-write:delete_order" in [f.id for f in report.blocking]


def test_a_tool_that_reads_outside_content_should_be_marked_untrusted():
    tools = ToolRegistry([Tool("fetch_page", "Fetch a web page", Order, lambda a: "<html>")])
    ids = [f.id for f in Harness([FakeModel(["a"])], tools).audit().findings]
    assert "P5.untrusted:fetch_page" in ids


def test_a_word_that_only_contains_an_outside_word_is_not_flagged():
    tools = ToolRegistry([
        Tool("get_brand_profile", "Read the brand name and voice", Order, lambda a: "x"),
        Tool("list_webhooks", "Show the hooks that are set", Order, lambda a: "x"),
    ])
    ids = [f.id for f in Harness([FakeModel(["a"])], tools).audit().findings]
    assert "P5.untrusted:get_brand_profile" not in ids          # "profile" is not "file"
    assert "P5.untrusted:list_webhooks" in ids                  # "webhooks" does start with "web"


def test_a_finding_can_be_accepted_by_id():
    report = careful_agent(approver=allow_all).audit(ignore=["P4.allow-all"])
    assert report.ok


AGENT_FILE = '''
from pydantic import BaseModel
from safe_agent_harness import FakeModel, Harness, Tool, ToolRegistry, allow_all

class Args(BaseModel):
    order_id: str

agent = Harness([FakeModel(["a"])], ToolRegistry([Tool("look", "look", Args, lambda a: "x")]),
                approver=allow_all)

def build():
    return agent
'''


def test_the_audit_command_reports_and_fails_on_a_blocking_finding(tmp_path, capsys):
    path = tmp_path / "my_agent.py"
    path.write_text(AGENT_FILE, encoding="utf-8")
    assert main(["audit", f"{path}:agent"]) == 1
    out = capsys.readouterr().out
    assert "P4.allow-all" in out and "blocking" in out
    assert main(["audit", str(path)]) == 1                        # finds `agent` on its own
    assert main(["audit", f"{path}:build", "--ignore", "P4.allow-all"]) == 0


# ---------------------------------------------------------------- scaffold
def test_new_writes_an_agent_that_runs_tests_and_audits_clean(tmp_path):
    assert main(["new", "invoice helper", "--path", str(tmp_path)]) == 0
    agent, test = tmp_path / "invoice_helper_agent.py", tmp_path / "test_invoice_helper_agent.py"
    assert agent.is_file() and test.is_file()

    result = subprocess.run([sys.executable, "-m", "pytest", "-q", str(test)], cwd=tmp_path,
                            capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr

    assert main(["audit", str(agent)]) == 0                       # no blocking findings
    offline = subprocess.run([sys.executable, str(agent)], cwd=tmp_path, capture_output=True,
                             text=True, timeout=120)
    assert offline.returncode == 0 and "completed" in offline.stdout


def test_new_does_not_overwrite(tmp_path):
    assert main(["new", "helper", "--path", str(tmp_path)]) == 0
    assert main(["new", "helper", "--path", str(tmp_path)]) == 1


def test_the_package_ships_type_information():
    import safe_agent_harness
    from pathlib import Path
    assert (Path(safe_agent_harness.__file__).parent / "py.typed").is_file()
