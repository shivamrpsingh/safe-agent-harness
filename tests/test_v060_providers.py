"""One history for every provider, so a run can move between vendors and versions."""

import json
from types import SimpleNamespace as NS

import pytest
from pydantic import BaseModel

from safe_agent_harness import (
    AnthropicClient,
    Budget,
    CostBudget,
    Harness,
    MemorySink,
    ModelRefused,
    OllamaClient,
    OpenAIClient,
    Risk,
    Tool,
    ToolRegistry,
    Tracer,
    Verdict,
    ladder,
)


class Args(BaseModel):
    text: str = ""


LOOKUP = Tool("lookup", "look something up", Args, lambda a: "found " + a.text, Risk.READ)
SPEC = [LOOKUP.spec()]


class Chat:
    """Stands in for an OpenAI-format server: replies from a script, keeps what it was sent."""

    def __init__(self, *replies, base_url="http://local/v1"):
        self.replies, self.sent, self.base_url = list(replies), [], base_url
        self.chat = NS(completions=NS(create=self._create))

    def _create(self, **kw):
        self.sent.append(json.loads(json.dumps(kw)))       # also proves the request is plain JSON
        return self.replies.pop(0)


def reply(text=None, calls=(), finish="stop", usage=(100, 20), **message):
    return {"choices": [{"finish_reason": "tool_calls" if calls else finish, "message": {
                "role": "assistant", "content": text, **message,
                "tool_calls": [{"id": i, "type": "function", **extra,
                                "function": {"name": n, "arguments": a}} for i, n, a, extra in calls]}}],
            "usage": usage and {"prompt_tokens": usage[0], "completion_tokens": usage[1]}}


class Claude:
    """Stands in for the Anthropic SDK."""

    def __init__(self, *replies):
        self.replies, self.sent = list(replies), []
        self.messages = NS(create=self._create)

    def _create(self, **kw):
        self.sent.append(json.loads(json.dumps(kw)))
        return self.replies.pop(0)


class Block(BaseModel):
    """The SDK returns pydantic objects; these stand in for them."""
    type: str
    text: str | None = None
    thinking: str | None = None
    signature: str | None = None
    id: str | None = None
    name: str | None = None
    input: dict | None = None


def claude_reply(*blocks):
    made = [Block(type="text", text=b) if isinstance(b, str) else Block(type="tool_use", **b) for b in blocks]
    return NS(content=made, stop_reason="end_turn", stop_details=None, model="claude-sonnet-5-6",
              usage=NS(input_tokens=10, output_tokens=5))


def test_the_request_and_the_reply_use_the_chat_completions_shapes():
    server = Chat(reply("Looking.", [("call_1", "lookup", '{"text": "a"}', {})], usage=(1000, 200)))
    out = OpenAIClient("gpt-x", client=server, price=(2.0, 8.0), effort="low", max_tokens=500,
                       params={"parallel_tool_calls": False}).step("rules", [{"role": "user", "content": "hi"}], SPEC)
    sent = server.sent[0]
    assert sent["messages"] == [{"role": "system", "content": "rules"}, {"role": "user", "content": "hi"}]
    assert sent["tools"][0] == {"type": "function", "function": {
        "name": "lookup", "description": "look something up", "parameters": SPEC[0]["input_schema"]}}
    assert (sent["reasoning_effort"], sent["max_completion_tokens"], sent["parallel_tool_calls"]) == ("low", 500, False)
    assert out["tool_calls"] == [{"id": "call_1", "name": "lookup", "input": {"text": "a"}}]
    assert out["text"] == "Looking." and out["tokens"] == 1200
    assert out["dollars"] == pytest.approx((1000 * 2.0 + 200 * 8.0) / 1e6)


def test_cached_input_a_reported_cost_and_missing_usage_are_all_counted():
    cached = reply("ok", usage=None)
    cached["usage"] = {"prompt_tokens": 1000, "completion_tokens": 0, "prompt_tokens_details": {"cached_tokens": 600}}
    out = OpenAIClient("m", client=Chat(cached), price=(2.0, 8.0, 0.5)).step("s", [], [])
    assert out["dollars"] == pytest.approx((400 * 2.0 + 600 * 0.5) / 1e6)

    billed = reply("ok")
    billed["usage"]["cost"] = 0.0123
    assert OpenAIClient("m", client=Chat(billed)).step("s", [], [])["dollars"] == 0.0123

    silent = OpenAIClient("m", client=Chat(reply("x" * 400, usage=None))).step("s" * 400, [], [])
    assert silent["tokens"] >= 200          # a rough count, so a token limit still works


def test_a_cut_off_reply_a_refusal_and_arguments_that_are_not_json():
    assert OpenAIClient("m", client=Chat(reply("half", finish="length"))).step("s", [], [])["stop"] == "max_tokens"
    with pytest.raises(ModelRefused):
        OpenAIClient("m", client=Chat(reply(None, refusal="I can't help with that"))).step("s", [], [])
    with pytest.raises(ModelRefused):
        OpenAIClient("m", client=Chat(reply(None, finish="content_filter"))).step("s", [], [])

    sink = MemorySink()
    server = Chat(reply(None, [("c1", "lookup", "{text: a", {})]), reply("sorry, done"))
    h = Harness([OpenAIClient("small", client=server, price=(0, 0))], ToolRegistry([LOOKUP]),
                tracer=Tracer(sink), budget=lambda: Budget(max_steps=4), retry_base=0)
    assert h.run("u", "s", "t") == "sorry, done" and sink.of("args_rejected")
    assert "invalid arguments" in server.sent[1]["messages"][-1]["content"]


def test_a_run_moves_from_an_open_model_to_claude_and_back_with_one_history(tmp_path):
    signed = {"extra_content": {"google": {"thought_signature": "sig-1"}}}
    local = Chat(reply("Let me look.", [("call:1", "lookup", '{"text": "a"}', signed)]),
                 reply("All done."))
    claude = Claude(claude_reply("Checking again.", {"id": "toolu_1", "name": "lookup", "input": {"text": "b"}}))
    rounds = iter([False, True, True])
    sink = MemorySink()
    h = Harness([OpenAIClient("open-model", client=local, price=(0, 0)),
                 AnthropicClient("claude-sonnet-5-6", client=claude)], ToolRegistry([LOOKUP]),
                tracer=Tracer(sink), retry_base=0, monitor=lambda v: Verdict(passed=next(rounds), reasons=["wrong"]),
                budget=lambda: CostBudget(max_steps=6, max_dollars=0.0001),
                route=ladder(down_at=0.5))
    out = h.run("u", "s", "find a", checkpoint=tmp_path / "run.json", structured=True)
    assert out.answer == "All done."
    assert [e["model"] for e in sink.of("model_step")] == ["open-model", "claude-sonnet-5-6", "open-model"]

    # Claude was sent the open model's turn rebuilt in its own blocks, with an id it accepts
    to_claude = claude.sent[0]["messages"]
    assert to_claude[1] == {"role": "assistant", "content": [
        {"type": "text", "text": "Let me look."},
        {"type": "tool_use", "id": to_claude[1]["content"][1]["id"], "name": "lookup", "input": {"text": "a"}}]}
    safe = to_claude[1]["content"][1]["id"]         # "call:1" is not an id Claude accepts
    assert safe.startswith("call_1_") and to_claude[2]["content"][0]["tool_use_id"] == safe

    # back on the open model: its own turn as it wrote it (signature kept), Claude's turn rebuilt
    back = local.sent[1]["messages"]
    assert [m["role"] for m in back] == ["system", "user", "assistant", "tool", "assistant", "tool"]
    assert back[2]["tool_calls"][0]["extra_content"] == signed["extra_content"]
    assert back[4] == {"role": "assistant", "content": "Checking again.", "tool_calls": [
        {"id": "toolu_1", "type": "function", "function": {"name": "lookup", "arguments": '{"text": "b"}'}}]}
    assert back[5] == {"role": "tool", "tool_call_id": "toolu_1", "content": back[5]["content"]}
    assert json.loads((tmp_path / "run.json").read_text())["status"] == "ok"   # the checkpoint is plain JSON


def test_state_from_one_endpoint_is_not_sent_to_another():
    a, b = Chat(reply(None, [("c1", "lookup", "{}", {"extra_content": {"k": 1}})]), base_url="http://a/v1"), \
        Chat(reply("done"), base_url="http://b/v1")
    h = Harness([OpenAIClient("m1", client=a, price=(0, 0)), OpenAIClient("m2", client=b, price=(0, 0))],
                ToolRegistry([LOOKUP]), retry_base=0, budget=lambda: Budget(max_steps=4),
                route=lambda view: view["step"] - 1)
    assert h.run("u", "s", "t") == "done"
    assert "extra_content" not in b.sent[0]["messages"][2]["tool_calls"][0]


def test_a_real_sdk_object_in_the_history_does_not_break_a_checkpoint(tmp_path):
    blocks = [Block(type="thinking", signature="abc"), Block(type="tool_use", id="toolu_9", name="lookup", input={})]
    first = NS(content=blocks, stop_reason="tool_use", stop_details=None, model="claude-sonnet-5-6",
               usage=NS(input_tokens=10, output_tokens=5))
    sdk = Claude(first, claude_reply("done"))
    h = Harness([AnthropicClient("claude-sonnet-5-6", client=sdk)], ToolRegistry([LOOKUP]),
                retry_base=0, budget=lambda: Budget(max_steps=4))
    assert h.run("u", "s", "t", checkpoint=tmp_path / "run.json") == "done"
    # its own turn goes back block for block, thinking included, and only the fields it set
    assert sdk.sent[1]["messages"][1]["content"] == [
        {"type": "thinking", "signature": "abc"}, {"type": "tool_use", "id": "toolu_9", "name": "lookup", "input": {}}]


def test_the_audit_says_when_a_dollar_limit_cannot_see_a_model():
    def ids(**kw):
        h = Harness([OpenAIClient("m", client=Chat(), **kw)], ToolRegistry([LOOKUP]),
                    budget=lambda: CostBudget(max_steps=4, max_dollars=1))
        return [f.id for f in h.audit().findings]
    assert "P7.model-not-priced" in ids() and "P7.model-not-priced" not in ids(price=(0, 0))


class Responses:
    """Stands in for the OpenAI Responses API."""

    def __init__(self, *replies):
        self.replies, self.sent, self.base_url = list(replies), [], "https://api.example/v1"
        self.responses = NS(create=self._create)

    def _create(self, **kw):
        self.sent.append(json.loads(json.dumps(kw)))
        return self.replies.pop(0)


REASONING = {"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "opaque"}
FN_CALL = {"type": "function_call", "id": "fc_1", "call_id": "call_9", "name": "lookup",
           "arguments": '{"text": "a"}'}


def said(text):
    return {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": text}]}


def test_the_responses_api_carries_tools_and_returns_reasoning_items_as_they_came():
    server = Responses(
        {"output": [REASONING, FN_CALL], "usage": {"input_tokens": 1000, "output_tokens": 200,
                                                   "input_tokens_details": {"cached_tokens": 400}}},
        {"output": [said("All done.")], "usage": {"input_tokens": 10, "output_tokens": 5}})
    model = OpenAIClient("gpt-reasoning", client=server, responses=True, effort="low",
                         max_tokens=900, price=(2.0, 8.0, 0.2))
    sink = MemorySink()
    h = Harness([model], ToolRegistry([LOOKUP]), tracer=Tracer(sink), retry_base=0,
                budget=lambda: CostBudget(max_steps=4, max_dollars=1))
    assert h.run("u", "s", "find a") == "All done."
    first, second = server.sent
    assert first["store"] is False and first["reasoning"] == {"effort": "low"}
    assert first["max_output_tokens"] == 900 and first["input"] == [{"role": "user", "content": "find a"}]
    assert first["instructions"] and first["tools"][0]["name"] == "lookup" and "function" not in first["tools"][0]
    assert second["input"][1:3] == [REASONING, FN_CALL]
    assert second["input"][3] == {"type": "function_call_output", "call_id": "call_9", "output": second["input"][3]["output"]}
    assert sink.of("model_step")[0]["dollars"] == pytest.approx((600 * 2.0 + 400 * 0.2 + 200 * 8.0) / 1e6)


def test_the_responses_api_reports_a_cut_off_reply_and_a_refusal():
    cut = {"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}, "output": [said("half")]}
    assert OpenAIClient("m", client=Responses(cut), responses=True).step("s", [], [])["stop"] == "max_tokens"
    no = {"output": [{"type": "message", "content": [{"type": "refusal", "refusal": "no"}]}]}
    with pytest.raises(ModelRefused):
        OpenAIClient("m", client=Responses(no), responses=True).step("s", [], [])


FOREIGN = [{"role": "user", "content": "find a"},
           {"role": "assistant", "content": "Looking.", "api": "anthropic", "raw": [{"type": "thinking"}],
            "tool_calls": [{"id": "toolu_1", "name": "lookup", "input": {"text": "a"}},
                           {"id": "toolu_2", "name": "lookup", "input": {"text": "b"}}]},
           {"role": "user", "content": [
               {"type": "tool_result", "tool_use_id": "toolu_1", "content": "found a"},
               {"type": "tool_result", "tool_use_id": "toolu_2", "content": "found b"},
               {"type": "text", "text": "A reviewer approved this correction: also check c"}]}]


def test_a_turn_from_another_vendor_reaches_each_wire_format_in_its_own_shape():
    chat = Chat(reply("ok"))
    skip = {"extra_content": {"google": {"thought_signature": "skip_thought_signature_validator"}}}
    OpenAIClient("gemini", client=chat, unsigned=skip).step("rules", FOREIGN, SPEC)
    calls = chat.sent[0]["messages"][2]["tool_calls"]
    assert calls[0]["extra_content"] == skip["extra_content"] and "extra_content" not in calls[1]
    assert [m["role"] for m in chat.sent[0]["messages"]] == ["system", "user", "assistant", "tool", "tool", "user"]

    flat = Responses({"output": [said("ok")]})
    OpenAIClient("gpt", client=flat, responses=True).step("rules", FOREIGN, SPEC)
    assert [i.get("type") or i["role"] for i in flat.sent[0]["input"]] == [
        "user", "assistant", "function_call", "function_call", "function_call_output",
        "function_call_output", "user"]

    class Local:
        def chat(self, **kw):
            self.sent = kw
            return {"message": {"content": "ok"}}

    local = Local()
    OllamaClient("qwen", client=local, options={"num_ctx": 64000}).step("rules", FOREIGN, SPEC)
    sent = local.sent["messages"]
    assert sent[2]["tool_calls"][0] == {"type": "function", "function": {"name": "lookup", "arguments": {"text": "a"}}}
    assert sent[3] == {"role": "tool", "tool_name": "lookup", "content": "found a"}
    assert sent[5] == {"role": "user", "content": "A reviewer approved this correction: also check c"}
    assert local.sent["tools"][0]["function"]["parameters"] == SPEC[0]["input_schema"]
    assert local.sent["options"] == {"num_ctx": 64000}


def test_ollama_calls_get_ids_that_do_not_repeat_from_step_to_step():
    class Local:
        def chat(self, **kw):
            return {"message": {"content": "", "tool_calls": [{"function": {"name": "lookup", "arguments": {}}}]}}

    model = OllamaClient("qwen", client=Local())
    assert model.step("s", [], [])["tool_calls"][0]["id"] != model.step("s", [], [])["tool_calls"][0]["id"]


def test_reasoning_a_host_wants_back_is_kept_with_the_turn():
    server = Chat(reply(None, [("c1", "lookup", "{}", {})], reasoning_content="thinking...",
                        reasoning_details=[{"type": "reasoning.encrypted", "data": "x"}]), reply("done"))
    h = Harness([OpenAIClient("deep", client=server, price=(0, 0))], ToolRegistry([LOOKUP]),
                retry_base=0, budget=lambda: Budget(max_steps=4))
    assert h.run("u", "s", "t") == "done"
    turn = server.sent[1]["messages"][2]
    assert turn["reasoning_content"] == "thinking..." and turn["reasoning_details"][0]["data"] == "x"


def test_a_reply_cannot_talk_the_cost_down():
    def cost(usage, **kw):
        r = reply("ok", usage=None)
        r["usage"] = usage
        return OpenAIClient("m", client=Chat(r), **kw).step("s", [], [])["dollars"]

    big = {"prompt_tokens": 1_000_000, "completion_tokens": 1_000_000}
    assert cost({**big, "cost": 0}, price=(2.0, 8.0)) == 10.0           # a reported 0 does not win
    assert cost({**big, "cost": -5}, price=(2.0, 8.0)) == 10.0
    assert cost({**big, "cost": {"total": 1}}, price=(2.0, 8.0)) == 10.0
    assert cost({**big, "cost": 25.0}, price=(2.0, 8.0)) == 25.0        # the larger figure is charged
    more_cached_than_sent = {"prompt_tokens": 10, "completion_tokens": 0,
                             "prompt_tokens_details": {"cached_tokens": 10_000_000}}
    assert cost(more_cached_than_sent, price=(2.0, 8.0, 0.0)) == 0.0    # never below zero
    for bad in ((2.0,), (2.0, -1.0), ("2", 8.0)):
        with pytest.raises(ValueError):
            OpenAIClient("m", client=Chat(), price=bad)


def test_a_long_haiku_prompt_is_priced_at_the_higher_rate():
    def dollars(tokens):
        sdk = Claude(NS(content=[Block(type="text", text="ok")], stop_reason="end_turn", stop_details=None,
                        model="claude-haiku-5-5", usage=NS(input_tokens=tokens, output_tokens=0)))
        return AnthropicClient("claude-haiku-5-5", client=sdk).step("s", [], [])["dollars"]
    assert dollars(100_000) == pytest.approx(0.01) and dollars(200_000) == pytest.approx(0.10)


def test_arguments_that_were_not_json_do_not_poison_the_history_for_the_next_model():
    turn = [{"role": "user", "content": "t"},
            {"role": "assistant", "content": " ", "api": "openai-chat:x", "raw": None,
             "tool_calls": [{"id": "fn.x:0", "name": "lookup", "input": "{not json"},
                            {"id": "fn_x_0", "name": "lookup", "input": {"text": "b"}}]},
            {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "fn.x:0", "content": "ERROR: invalid arguments"},
                {"type": "tool_result", "tool_use_id": "fn_x_0", "content": "found b"}]}]
    sdk = Claude(NS(content=[Block(type="text", text="ok")], stop_reason="end_turn", stop_details=None,
                    model="claude-sonnet-5-6", usage=NS(input_tokens=1, output_tokens=1)))
    AnthropicClient("claude-sonnet-5-6", client=sdk).step("s", turn, SPEC)
    blocks = sdk.sent[0]["messages"][1]["content"]
    assert [b["type"] for b in blocks] == ["tool_use", "tool_use"]      # no blank text block
    assert blocks[0]["input"] == {} and blocks[1]["input"] == {"text": "b"}
    assert blocks[0]["id"] != blocks[1]["id"]           # two ids that clean alike stay apart
    assert [b["tool_use_id"] for b in sdk.sent[0]["messages"][2]["content"]] == [b["id"] for b in blocks]

    chat = Chat(reply("ok"))
    OpenAIClient("m", client=chat, base_url="http://other/v1").step("s", turn, SPEC)
    assert chat.sent[0]["messages"][2]["tool_calls"][0]["function"]["arguments"] == "{}"

    class Local:
        def chat(self, **kw):
            self.sent = kw
            return {"message": {"content": "ok"}}

    local = Local()
    OllamaClient("q", client=local).step("s", turn, SPEC)
    assert local.sent["messages"][2]["tool_calls"][0]["function"]["arguments"] == {}
