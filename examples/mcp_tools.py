"""Use an MCP server's tools inside a Harness: only the ones you name, each with a risk tier.

    python examples/mcp_tools.py           # offline, with a stand-in for the server

`call(name, args)` is whatever your MCP client offers for `tools/call`, returning the protocol's
result as a dict: {"content": [{"type": "text", "text": ...}], "isError": false}.
"""
from __future__ import annotations

from typing import Callable

from pydantic import BaseModel, ConfigDict, Field

from safe_agent_harness import FakeModel, Harness, Risk, Tool, ToolRegistry, ToolResult


def mcp_tool(call: Callable[[str, dict], dict], name: str, description: str,
             args_model: type[BaseModel], risk: Risk = Risk.IRREVERSIBLE) -> Tool:
    """One tool of a server. Describe it yourself: the server's own text is not yours to trust,
    and neither is its hint that a tool only reads. Until you know better it is irreversible."""
    def run(a: BaseModel) -> ToolResult:
        out = call(name, a.model_dump(exclude_none=True))
        text = "\n".join(c.get("text", "") for c in out.get("content", []) if c.get("type") == "text")
        # An error can come after the work was done, a timeout for one. "failed" would free the key of a payment.
        broke = "failed" if risk is Risk.READ else "environment_failure"
        return ToolResult(status=broke if out.get("isError") else "ok", summary=text[:4000])
    return Tool(name, description, args_model, run, risk, untrusted_output=True)


class Symbol(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(min_length=1, description="An exact name, for example 'Session.close'")


if __name__ == "__main__":
    def server(name: str, args: dict) -> dict:          # in place of a real session
        if args["symbol"] == "nothing_calls_me":
            return {"content": [{"type": "text", "text": "0 callers"}], "isError": False}
        return {"content": [{"type": "text", "text": "index is being rebuilt"}], "isError": True}

    callers = mcp_tool(server, "find_callers", "List every place that calls one function, across the "
                       "whole repository. For plain text or comments, search the files instead.",
                       Symbol, Risk.READ)
    agent = Harness([FakeModel([("find_callers", {"symbol": "nothing_calls_me"}),
                                ("find_callers", {"symbol": "login"}),
                                "Nothing calls nothing_calls_me. I could not check login."])],
                    ToolRegistry([callers]))
    result = agent.run("dev", "s1", "Which of these two functions is unused?", structured=True)
    print(result.answer, "| open:", result.unresolved)
