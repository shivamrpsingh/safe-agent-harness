"""Model adapters. The harness only depends on the ModelClient protocol."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from typing import Any

# Dollars per million tokens: (input, output, cache read). A cache write bills at 1.25x input,
# or 2x when it is kept for an hour. Read on 30 December 2026.
# Anthropic first-party rates; check https://platform.claude.com/docs/en/about-claude/pricing.
_PRICES = {
    "claude-fable-5-2": (8.0, 40.0, 0.20),
    "claude-fable-5-1": (10.0, 50.0, 0.25),
    "claude-fable-5": (10.0, 50.0, 1.0),
    "claude-opus-5-6": (4.0, 20.0, 0.20),
    "claude-opus-5-5": (4.0, 20.0, 0.20),
    "claude-opus-5": (5.0, 25.0, 0.50),
    "claude-opus-4-8": (5.0, 25.0, 0.50),
    "claude-opus-4-7": (5.0, 25.0, 0.50),
    "claude-opus-4-6": (5.0, 25.0, 0.50),
    "claude-opus-4-5": (5.0, 25.0, 0.50),
    "claude-opus-4-1": (15.0, 75.0, 1.50),
    "claude-sonnet-5-6": (2.0, 10.0, 0.10),
    "claude-sonnet-5-5": (2.0, 10.0, 0.10),
    "claude-sonnet-5": (2.0, 10.0, 0.20),
    "claude-sonnet-4-6": (3.0, 15.0, 0.30),
    "claude-sonnet-4-5": (3.0, 15.0, 0.30),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),     # up to 100K prompt tokens
    "claude-haiku-4-5": (1.0, 5.0, 0.10),
}
# An unknown model is priced at the most expensive known rate, so a budget errs on the safe side.
_UNKNOWN = max(_PRICES.values(), key=lambda p: p[0] + p[1])
# (prompt tokens, input, output, cache read): a longer prompt is billed at these rates.
_LONG = {"claude-haiku-5-5": (100_000, 0.50, 2.50, 0.05)}
CACHE_WRITE_X, CACHE_HOUR_X = 1.25, 2.0
REGIONAL_X = 1.1        # US-only inference, and any Bedrock endpoint that is not global
FAST_X = 2.0
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class ModelRefused(RuntimeError):
    """The model declined (stop_reason "refusal"). The harness falls back to its next model."""


def _plain(model: str) -> str:
    """"us.anthropic.claude-haiku-4-5-20251001-v1:0" and "claude-haiku-4-5@20251001" are one model."""
    return re.sub(r"([-@]\d{8})?(-v\d+(:\d+)?)?$", "", re.split(r"anthropic[./]", model)[-1])


def _price(model: str, input_tokens: int, output_tokens: int, cache_read: int = 0,
           cache_write: int = 0, hour_write: int = 0, times: float = 1.0) -> float:
    """`hour_write` is the part of `cache_write` that is kept for an hour.

    shortcut: a Google Cloud region is not part of the model name, so its 10% is not added;
    give that agent a lower dollar limit.
    """
    name = _plain(model)
    if "anthropic." in model and not model.startswith("global."):
        times *= REGIONAL_X
    pin, pout, pread = _PRICES.get(name, _UNKNOWN)
    limit, *long = _LONG.get(name, (float("inf"),))
    if input_tokens + cache_read + cache_write > limit:
        pin, pout, pread = long
    dollars = input_tokens * pin + output_tokens * pout + cache_read * pread
    dollars += pin * (cache_write * CACHE_WRITE_X + hour_write * (CACHE_HOUR_X - CACHE_WRITE_X))
    return dollars * times / 1_000_000


def _field(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _safe_id(call_id: Any) -> str:
    """A tool-call id every provider accepts: another provider may have issued it."""
    given = str(call_id)
    clean = re.sub(r"[^a-zA-Z0-9_-]", "_", given)
    if clean == given and clean:
        return clean                    # the hash keeps two ids that clean alike apart
    return f"{clean or 'call'}_{hashlib.sha256(given.encode()).hexdigest()[:8]}"


def _args(call: dict) -> dict:
    """Arguments for a rebuilt turn. A model may have written something that is not JSON;
    the harness already answered that, and no provider accepts it in the history."""
    return call["input"] if isinstance(call["input"], dict) else {}


class AnthropicClient:
    """Claude via the Anthropic SDK. Needs `pip install safe-agent-harness[anthropic]`.

    effort:       "low" | "medium" | "high" | "xhigh" | "max"; sent as output_config.effort.
    cache:        reuse everything sent so far at the cheap cache rate, on every step after the
                  first. Worth it for a run of two steps or more; writing costs a quarter extra.
    cache_system: the same for the tools and the system prompt only.
    fallbacks:    "default" turns on the server-side refusal fallback (beta endpoint).
    params:       any other request field, sent as given. For output held to a JSON schema:
                  {"output_config": {"format": {"type": "json_schema", "schema": {...}}}}.
    A refusal that survives raises ModelRefused, so the harness tries its next model.
    Thinking blocks come back in "raw" and are sent back unchanged on the next turn. A turn
    written by another provider's model is rebuilt from its text and tool calls.
    """

    def __init__(self, model: str, max_tokens: int = 1024, client: Any = None, *,
                 effort: str | None = None, cache_system: bool = False, cache: bool = False,
                 fallbacks: str | None = None, params: dict | None = None):
        if client is None:
            import anthropic
            client = anthropic.Anthropic()
        self.client, self.name, self.max_tokens = client, model, max_tokens
        self.effort, self.fallbacks, self.cache = effort, fallbacks, cache
        self.cache_system = cache_system or cache
        self.params = dict(params or {})

    api = "anthropic"

    def _messages(self, messages: list[dict]) -> list[dict]:
        out = []
        for m in messages:
            content = m["content"]
            if "tool_calls" in m:
                if m.get("api") == self.api and m.get("raw"):
                    content = m["raw"]
                else:
                    content = [{"type": "text", "text": content}] if content.strip() else []
                    content += [{"type": "tool_use", "id": _safe_id(c["id"]), "name": c["name"],
                                 "input": _args(c)} for c in m["tool_calls"]]
            elif isinstance(content, list):     # tool results, maybe with a correction after
                content = [{**b, "tool_use_id": _safe_id(b["tool_use_id"])}
                           if b.get("type") == "tool_result" else b for b in content]
            out.append({"role": m["role"], "content": content})
        return out

    def step(self, system: str, messages: list[dict], tools: list[dict]) -> dict:
        kwargs: dict[str, Any] = {"model": self.name, "max_tokens": self.max_tokens,
                                  "system": system, "messages": self._messages(messages)}
        if tools:                       # a judge calls with none
            kwargs["tools"] = tools
        if self.cache_system and system:
            kwargs["system"] = [{"type": "text", "text": system,
                                 "cache_control": {"type": "ephemeral"}}]
        if self.cache:
            # Marks on the last blocks work on every platform; the automatic field does not. The
            # turn before is marked too: a step with many calls puts it out of reach otherwise.
            sent = kwargs["messages"]
            for i in [i for i, m in enumerate(sent) if m["role"] == "user" and m["content"]][-2:]:
                said = sent[i]["content"]
                blocks = [{"type": "text", "text": said}] if isinstance(said, str) else list(said)
                blocks[-1] = {**blocks[-1], "cache_control": {"type": "ephemeral"}}
                sent[i] = {**sent[i], "content": blocks}
        if self.effort:
            kwargs["output_config"] = {"effort": self.effort}
        for name, value in self.params.items():     # effort and a schema share output_config
            kwargs[name] = ({**kwargs[name], **value} if name == "output_config"
                            and name in kwargs else value)
        if self.fallbacks:
            kwargs["betas"] = [FALLBACK_BETA, *kwargs.get("betas", [])]
            kwargs["fallbacks"] = self.fallbacks
        if "betas" in kwargs:
            resp = self.client.beta.messages.create(**kwargs)
        else:
            resp = self.client.messages.create(**kwargs)
        if _field(resp, "stop_reason") == "refusal":
            details = _field(resp, "stop_details")
            raise ModelRefused(f"{self.name} declined ({_field(details, 'category', 'unknown')})")
        calls = [{"id": b.id, "name": b.name, "input": b.input}
                 for b in resp.content if b.type == "tool_use"]
        text = "".join(b.text for b in resp.content if b.type == "text")
        usage = resp.usage
        incoming, outgoing = usage.input_tokens, usage.output_tokens
        read = _field(usage, "cache_read_input_tokens", 0) or 0
        write = _field(usage, "cache_creation_input_tokens", 0) or 0
        served = _field(resp, "model", None) or self.name  # a fallback model bills at its rate
        # Bedrock answers with the plain name, so the endpoint is read from the one we asked for.
        priced = self.name if _plain(self.name) == _plain(served) else served
        hour = _field(_field(usage, "cache_creation"), "ephemeral_1h_input_tokens", 0) or 0
        times = ((REGIONAL_X if "us" in (_field(usage, "inference_geo"), kwargs.get("inference_geo"))
                  else 1.0) * (FAST_X if _field(usage, "speed") == "fast" else 1.0))
        return {"text": text, "tool_calls": calls, "raw": resp.content,
                "stop": _field(resp, "stop_reason"),    # core.UNFINISHED says which are not whole
                "tokens": incoming + outgoing + read + write,
                "served": served, "usage": {"input": incoming, "cache_read": read,
                                            "cache_write": write, "output": outgoing},
                "dollars": _price(priced, incoming, outgoing, read, write, hour, times),
                "gpu_minutes": 0.0}


def _as_dict(item: Any) -> dict:
    return item if isinstance(item, dict) else item.model_dump(mode="json", exclude_unset=True)


def _function_tools(tools: list[dict], flat: bool = False) -> list[dict]:
    made = [{"name": t["name"], "description": t.get("description", ""),
             "parameters": t["input_schema"]} for t in tools]
    return [{"type": "function", **m} if flat else {"type": "function", "function": m} for m in made]


class OpenAIClient:
    """Any model behind the OpenAI wire formats.

    That is OpenAI's own models and, with `base_url`, every server that speaks Chat
    Completions: Gemini's OpenAI-compatible endpoint, OpenRouter, DeepSeek and other hosts,
    and local servers such as vLLM, llama.cpp, LM Studio and Ollama's /v1.
    Needs `pip install safe-agent-harness[openai]` unless a client is injected.

    responses:  use the Responses API instead of Chat Completions. OpenAI's current
                reasoning models take tools only there. Sent with store=False: the harness
                keeps the history, and reasoning items go back to the model as returned.
                OpenAI's guide says they carry their encrypted content by default; an API
                version that does not needs params={"include": ["reasoning.encrypted_content"]}.
    price:      (input, output) or (input, output, cached input), in dollars per million
                tokens. Without it calls count as $0 and a dollar limit cannot stop them;
                the audit reports that. Use (0, 0) for a model you run yourself. If the
                host also reports a cost for the call, the larger figure is charged.
    effort:     the reasoning effort, for models that take it.
    max_tokens: the output limit (max_completion_tokens, or max_output_tokens with
                responses). For a server that only knows the older name, leave it out and
                pass params={"max_tokens": 1024}.
    params:     any other request field, sent as given, so a new model's setting does not
                need a new release: for example {"parallel_tool_calls": False}.
    unsigned:   merged into the first tool call of a turn that another provider's model
                wrote. Gemini 3 and later reject tool calls without a thought signature, so
                a run that moves to one of them mid-way needs
                {"extra_content": {"google": {"thought_signature": "skip_thought_signature_validator"}}}.
                Google calls that a last resort that lowers quality.

    What a server wants back unchanged is kept and returned only to the endpoint that sent
    it: a signature on a tool call, `reasoning_content`, `reasoning_details`, reasoning items.
    """

    def __init__(self, model: str, client: Any = None, *, base_url: str | None = None,
                 api_key: str | None = None, responses: bool = False,
                 max_tokens: int | None = None, effort: str | None = None,
                 price: tuple | None = None, params: dict | None = None,
                 unsigned: dict | None = None):
        if client is None:
            import openai
            client = openai.OpenAI(base_url=base_url, api_key=api_key)
        if price is not None and not (len(price) in (2, 3) and all(
                isinstance(p, (int, float)) and p >= 0 for p in price)):
            raise ValueError("price is (input, output) or (input, output, cached input), "
                             "in dollars per million tokens")
        self.client, self.name, self.max_tokens = client, model, max_tokens
        self.effort, self.price, self.params = effort, price, dict(params or {})
        self.responses, self.unsigned = responses, dict(unsigned or {})
        kind = "responses" if responses else "chat"
        self.api = f"openai-{kind}:{base_url or getattr(client, 'base_url', '')}"

    def _history(self, system: str, messages: list[dict]) -> list[dict]:
        """The shared history as chat messages, or as input items for the Responses API."""
        flat = self.responses
        out: list[dict] = [] if flat or not system else [{"role": "system", "content": system}]
        for m in messages:
            content = m["content"]
            if "tool_calls" in m:
                if m.get("api") == self.api and m.get("raw"):
                    out += m["raw"] if flat else [m["raw"]]
                    continue
                calls = [{"type": "function_call", "call_id": str(c["id"]), "name": c["name"],
                          "arguments": json.dumps(_args(c))} if flat else
                         {"id": str(c["id"]), "type": "function",
                          "function": {"name": c["name"], "arguments": json.dumps(_args(c))}}
                         for c in m["tool_calls"]]
                if calls:
                    calls[0] = {**calls[0], **self.unsigned}
                if flat:
                    out += ([{"role": "assistant", "content": content}] if content else []) + calls
                else:
                    out.append({"role": "assistant", "content": content or None, "tool_calls": calls})
            elif isinstance(content, list):     # tool results, maybe with a correction after
                said = []
                for b in content:
                    if b.get("type") != "tool_result":
                        said.append(b.get("text", ""))
                    elif flat:
                        out.append({"type": "function_call_output", "call_id": str(b["tool_use_id"]),
                                    "output": b["content"]})
                    else:
                        out.append({"role": "tool", "tool_call_id": str(b["tool_use_id"]),
                                    "content": b["content"]})
                if said:
                    out.append({"role": m["role"], "content": "\n".join(said)})
            else:
                out.append({"role": m["role"], "content": content})
        return out

    def _call(self, name: str, written: Any, call_id: Any) -> dict:
        try:
            args = json.loads(written or "{}") if isinstance(written, str) else written
        except ValueError:
            args = written              # not JSON: the harness answers "invalid arguments"
        return {"id": call_id or f"call_{uuid.uuid4().hex[:12]}", "name": name or "", "input": args}

    def _result(self, text: str, calls: list[dict], raw: Any, stop: Any, usage: Any,
                sent: list[dict], names: tuple[str, str, str]) -> dict:
        incoming = int(_field(usage, names[0], 0) or 0)
        outgoing = int(_field(usage, names[1], 0) or 0)
        if not incoming + outgoing:     # some servers send no usage: a rough count beats none
            incoming, outgoing = len(json.dumps(sent, default=str)) // 4, len(text) // 4
        cached = min(int(_field(_field(usage, names[2]), "cached_tokens", 0) or 0), incoming)
        pin, pout, *rest = self.price or (0.0, 0.0)
        dollars = ((incoming - cached) * pin + cached * (rest[0] if rest else pin)
                   + outgoing * pout) / 1_000_000
        # A host may report what it charged. The run is charged the larger figure, so a
        # reply cannot talk the cost down: whatever it says, cost never falls below `price`.
        charged = _field(usage, "cost")
        if isinstance(charged, (int, float)) and not isinstance(charged, bool):
            dollars = max(dollars, float(charged))
        return {"text": text, "tool_calls": calls, "raw": raw, "stop": stop,
                "usage": {"input": incoming - cached, "cache_read": cached, "cache_write": 0,
                          "output": outgoing},
                "tokens": incoming + outgoing, "dollars": dollars, "gpu_minutes": 0.0}

    def step(self, system: str, messages: list[dict], tools: list[dict]) -> dict:
        sent = self._history(system, messages)
        if self.responses:
            return self._step_responses(system, sent, tools)
        kwargs: dict[str, Any] = {"model": self.name, "messages": sent}
        if tools:
            kwargs["tools"] = _function_tools(tools)
        if self.max_tokens:
            kwargs["max_completion_tokens"] = self.max_tokens
        if self.effort:
            kwargs["reasoning_effort"] = self.effort
        resp = self.client.chat.completions.create(**{**kwargs, **self.params})
        choice = _field(resp, "choices")[0]
        message, stop = _field(choice, "message"), _field(choice, "finish_reason")
        if _field(message, "refusal") or stop == "content_filter":
            raise ModelRefused(f"{self.name} declined")
        calls, kept = [], []
        for call in _field(message, "tool_calls") or []:
            fn = _field(call, "function")
            calls.append(self._call(_field(fn, "name"), _field(fn, "arguments"), _field(call, "id")))
            kept.append({**_as_dict(call), "id": calls[-1]["id"]})
        text = _field(message, "content") or ""
        raw = {"role": "assistant", "content": text or None, "tool_calls": kept}
        for extra in ("reasoning_content", "reasoning_details"):    # some hosts want these back
            if _field(message, extra) is not None:
                raw[extra] = _field(message, extra)
        return self._result(text, calls, raw, "max_tokens" if stop == "length" else stop,
                            _field(resp, "usage"), sent,
                            ("prompt_tokens", "completion_tokens", "prompt_tokens_details"))

    def _step_responses(self, system: str, sent: list[dict], tools: list[dict]) -> dict:
        kwargs: dict[str, Any] = {"model": self.name, "input": sent, "store": False}
        if system:
            kwargs["instructions"] = system
        if tools:
            kwargs["tools"] = _function_tools(tools, flat=True)
        if self.max_tokens:
            kwargs["max_output_tokens"] = self.max_tokens
        if self.effort:
            kwargs["reasoning"] = {"effort": self.effort}
        resp = self.client.responses.create(**{**kwargs, **self.params})
        items = [_as_dict(item) for item in _field(resp, "output") or []]
        why, status = _field(_field(resp, "incomplete_details"), "reason"), _field(resp, "status")
        if not why and status not in (None, "completed"):       # failed, cancelled, or incomplete without a reason
            why = str(status)
        text, calls = "", []
        for item in items:
            if item.get("type") == "function_call":
                calls.append(self._call(item.get("name"), item.get("arguments"), item.get("call_id")))
            for part in (item.get("content") or []) if item.get("type") == "message" else []:
                if part.get("type") == "refusal":
                    why = "content_filter"
                text += part.get("text") or ""
        if why == "content_filter":
            raise ModelRefused(f"{self.name} declined")
        return self._result(text, calls, items, "max_tokens" if why == "max_output_tokens" else why,
                            _field(resp, "usage"), sent,
                            ("input_tokens", "output_tokens", "input_tokens_details"))


class FakeModel:
    """Scripted model for tests, evals, and offline demos.

    Script items:
      "text"                -> final answer
      ("tool", {args})      -> one tool call
      [("t1", {}), ...]     -> several tool calls in one step
      Exception instance    -> raised (tests model fallback)
    The last item repeats if the script runs out.
    """

    def __init__(self, script: list, name: str = "fake", dollars: float = 0.0,
                 gpu_minutes: float = 0.0):
        self.script, self.name, self.i = script, name, 0
        self.dollars, self.gpu_minutes = dollars, gpu_minutes

    def step(self, system: str, messages: list[dict], tools: list[dict]) -> dict:
        item = self.script[min(self.i, len(self.script) - 1)]
        self.i += 1
        if isinstance(item, Exception):
            raise item
        if isinstance(item, str):
            return {"text": item, "tool_calls": [], "tokens": 100,
                    "dollars": self.dollars, "gpu_minutes": self.gpu_minutes}
        calls = item if isinstance(item, list) else [item]
        return {"text": "", "tokens": 150, "dollars": self.dollars, "gpu_minutes": self.gpu_minutes,
                "tool_calls": [{"id": f"call_{self.i}_{n}", "name": c[0], "input": c[1]}
                               for n, c in enumerate(calls)]}


class OllamaClient:
    """Ollama's own chat API. Needs `pip install safe-agent-harness[ollama]` unless a client is injected.

    options: sent as given. Ollama's default context is small, and a long agent run is cut
             short without warning; set {"num_ctx": 64000} or more for tool work.
    """

    api = "ollama"

    def __init__(self, model: str, client: Any = None, host: str | None = None,
                 dollars_per_minute: float = 0.0, options: dict | None = None):
        # a client that is passed in has an address of its own, so none is assumed for it
        self.name, self.client = model, client
        self.host = host or (None if client is not None else "http://127.0.0.1:11434")
        self.dollars_per_minute, self.options = dollars_per_minute, options

    def _messages(self, system: str, messages: list[dict]) -> list[dict]:
        out: list[dict] = [{"role": "system", "content": system}]
        tool_of: dict[str, str] = {}        # Ollama matches a result to its call by tool name
        for m in messages:
            content = m["content"]
            if "tool_calls" in m:
                tool_of.update({str(c["id"]): c["name"] for c in m["tool_calls"]})
                out.append({"role": "assistant", "content": content, "tool_calls": [
                    {"type": "function", "function": {"name": c["name"], "arguments": _args(c)}}
                    for c in m["tool_calls"]]})
            elif isinstance(content, list):
                said = []
                for b in content:
                    if b.get("type") == "tool_result":
                        out.append({"role": "tool", "content": b["content"],
                                    "tool_name": tool_of.get(str(b["tool_use_id"]), "")})
                    else:
                        said.append(b.get("text", ""))
                if said:
                    out.append({"role": m["role"], "content": "\n".join(said)})
            else:
                out.append({"role": m["role"], "content": content})
        return out

    def step(self, system: str, messages: list[dict], tools: list[dict]) -> dict:
        if self.client is None:
            import ollama
            self.client = ollama.Client(host=self.host)
        kwargs: dict[str, Any] = {"model": self.name, "messages": self._messages(system, messages),
                                  "tools": _function_tools(tools) or None}
        if self.options:
            kwargs["options"] = self.options
        resp = self.client.chat(**kwargs)
        message = _field(resp, "message", {}) or {}
        calls = []
        for call in _field(message, "tool_calls", []) or []:
            fn = _field(call, "function", call)
            calls.append({
                "id": f"call_{uuid.uuid4().hex[:12]}",      # Ollama gives a call no id
                "name": _field(fn, "name", ""),
                "input": _field(fn, "arguments", {}) or {},
            })
        tokens = int(_field(resp, "prompt_eval_count", 0) or 0) + int(_field(resp, "eval_count", 0) or 0)
        gpu_minutes = float(_field(resp, "total_duration", 0) or 0) / 60_000_000_000
        return {
            "text": _field(message, "content", "") or "",
            "tool_calls": calls,
            "stop": _field(resp, "done_reason"),    # "length": cut off at num_predict or the context
            "tokens": tokens,
            "dollars": gpu_minutes * self.dollars_per_minute,
            "gpu_minutes": gpu_minutes,
        }
