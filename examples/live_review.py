"""Approve actions and corrections from the live view. No API key and no network.

    python examples/live_review.py

Open the address it prints. The run stops twice and waits for you: once on a correction
the monitor suggests, and once before the refund is sent. Every event is also kept in
runs.jsonl, so the page shows earlier runs after a restart. The model here is scripted
(`FakeModel`), so token and cost figures are placeholders: swap in
`AnthropicClient("claude-opus-5-6")` and the same page shows real usage.
"""
from typing import Annotated

from pydantic import Field

from safe_agent_harness import (CostBudget, FakeModel, Harness, Lessons, LiveView,
                                OutputValidator, Risk, ToolRegistry, Tracer, Verdict, tool)

OrderId = Annotated[str, Field(pattern=r"^[A-Z]\d{1,6}$")]


@tool
def lookup_order(order_id: OrderId):
    """Look up an order."""
    return f"{order_id}: delivered, reported damaged, total $42.00"


@tool(risk=Risk.IRREVERSIBLE, undo="Finance can reverse a refund within 24 hours.")
def refund(order_id: OrderId, amount: Annotated[float, Field(gt=0, le=1000)]):
    """Refund an order."""
    return f"refunded ${amount:.2f} for {order_id}"


def monitor(run) -> Verdict | None:
    """A check after each tool step. Here: a refund must not be larger than the order."""
    if any("lookup_order" in step for step in run["done"]) and len(run["done"]) == 1:
        return Verdict(passed=False, score=0.5, reasons=["The order total is $42.00."],
                       suggestion="Refund at most the order total, $42.00.")
    return None


SCRIPT = [("lookup_order", {"order_id": "A1"}),
          ("refund", {"order_id": "A1", "amount": 42.0, "idempotency_key": "refund-A1-1"}),
          "Order A1 was refunded $42.00."]

if __name__ == "__main__":
    view = LiveView(store="runs.jsonl")
    print("Open", view.serve(open_browser=True))
    agent = Harness(
        [FakeModel(SCRIPT)], ToolRegistry([lookup_order, refund]), name="support",
        system="You refund damaged orders. Never refund more than the order total.",
        tracer=Tracer(view), approver=view.approver,       # a person approves on the page
        monitor=monitor, reviewer=view.reviewer,           # and approves each correction
        lessons=Lessons("lessons.jsonl"),                  # approved corrections are kept
        output_validator=OutputValidator(), budget=lambda: CostBudget(max_steps=6, max_dollars=1))
    view.attach(agent)                                     # a task box on the page starts runs
    result = agent.run("user-1", "session-1", "Order A1 arrived damaged. Refund it.",
                       structured=True)
    print(result.stop_reason, "-", result.answer)
    input("Type another task on the page to run it again. Press Enter here to close. ")
    view.close()
