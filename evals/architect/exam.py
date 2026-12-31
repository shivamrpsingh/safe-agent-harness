"""Score a model on multiple-choice architect questions, with or without the Sarathi notes.

    python evals/architect/exam.py questions.jsonl --model claude-haiku-5-5
    python evals/architect/exam.py questions.jsonl --model claude-haiku-5-5 --notes notes.md

Code marks the answers. Options are shuffled per question, so a letter pattern in the file
cannot help. Without --notes the model gets the bare question. With --notes the same model
runs inside a Harness, with the notes as its system prompt and a checked output schema.
Models are called through the `claude` command, so no API key is needed.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import subprocess
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import BaseModel

from safe_agent_harness import Budget, Harness, OutputValidator, ToolRegistry

LETTERS = "ABCD"
PLAIN = ("You answer multiple-choice questions about building production systems with Claude. "
         "Pick the one best option for each question.")
ASK = ('\n\nReply with JSON only: {"answers": [{"id": "<question id>", "answer": "<A, B, C or D>"}]}'
       ", one entry per question.")


class Answer(BaseModel):
    id: str
    answer: str


class Answers(BaseModel):
    answers: list[Answer]


class ClaudeCommand:
    """A ModelClient over `claude -p`, with no tools and none of the machine's own settings."""

    def __init__(self, model: str, effort: str | None = None):
        self.name, self.effort = model, effort

    def step(self, system: str, messages: list[dict], tools: list[dict]) -> dict:
        prompt = "\n\n".join(m["content"] for m in messages if isinstance(m["content"], str))
        cmd = ["claude", "-p", "--safe-mode", "--strict-mcp-config", "--no-session-persistence",
               "--tools", "", "--model", self.name, "--system-prompt", system,
               "--output-format", "json"]
        if self.effort:
            cmd += ["--effort", self.effort]
        with tempfile.TemporaryDirectory() as empty:        # no CLAUDE.md to read
            done = subprocess.run(cmd, input=prompt, cwd=empty, capture_output=True, text=True,
                                  timeout=900)
        try:
            out = json.loads(done.stdout)
        except ValueError:
            raise RuntimeError((done.stderr or done.stdout or "no output")[:300]) from None
        if out.get("is_error"):
            raise RuntimeError(str(out.get("result"))[:300])
        usage = out.get("usage", {})
        return {"text": out["result"], "tool_calls": [], "raw": None,
                "stop": out.get("stop_reason"), "dollars": out.get("total_cost_usd", 0.0),
                "tokens": usage.get("input_tokens", 0) + usage.get("output_tokens", 0)}


def shuffled(q: dict, seed: int) -> tuple[dict, str]:
    """The options in a new order, and the letter the right one moved to."""
    order = list(LETTERS)
    random.Random(f"{seed}:{q['id']}").shuffle(order)
    return ({new: q["options"][old] for new, old in zip(LETTERS, order)},
            LETTERS[order.index(q["answer"])])


def read_answers(text: str) -> dict[str, str]:
    """{question id: letter}. A reply that is not the asked JSON counts as no answers."""
    try:
        found = Answers.model_validate_json(text[text.index("{"):text.rindex("}") + 1])
    except ValueError:
        return {}
    return {a.id: a.answer.strip().upper()[:1] for a in found.answers}


def interval(right: int, total: int) -> tuple[float, float]:
    """The 95% Wilson range for a share."""
    if not total:
        return 0.0, 1.0
    z, p = 1.96, right / total
    mid, spread = p + z * z / (2 * total), z * math.sqrt(p * (1 - p) / total
                                                         + z * z / (4 * total * total))
    return (mid - spread) / (1 + z * z / total), (mid + spread) / (1 + z * z / total)


def ask(batch: list[dict], model: ClaudeCommand, notes: str, seed: int) -> dict[str, str]:
    prompt = "\n\n".join(
        f"[{q['id']}] {q['scenario']}\n{q['question']}\n"
        + "\n".join(f"{k}. {v}" for k, v in shuffled(q, seed)[0].items()) for q in batch) + ASK
    if not notes:
        return read_answers(model.step(PLAIN, [{"role": "user", "content": prompt}], [])["text"])
    agent = Harness([model], ToolRegistry([]), system=f"{PLAIN}\n\n{notes}",
                    output_validator=OutputValidator(max_chars=100_000),
                    budget=lambda: Budget(max_steps=3, max_seconds=1800))
    done = agent.run("exam", "exam", prompt, structured=True)
    if done.status != "ok":
        print(f"  a batch ended {done.status} ({done.stop_reason})", file=sys.stderr)
        return {}
    return read_answers(done.answer)


def score(questions: list[dict], given: dict[str, str], seed: int) -> dict:
    """Marks by domain, and every miss. No answer is a miss, and is counted apart as well."""
    domains, misses = defaultdict(lambda: [0, 0]), []
    for q in questions:
        right = given.get(q["id"]) == shuffled(q, seed)[1]
        domains[q["domain"]][0] += right
        domains[q["domain"]][1] += 1
        if not right:
            options = shuffled(q, seed)[0]
            misses.append({"id": q["id"], "statement": q["statement"],
                           "chose": options.get(given.get(q["id"], ""))})
    right = sum(d[0] for d in domains.values())
    return {"right": right, "total": len(questions), "range": interval(right, len(questions)),
            "domains": {k: tuple(v) for k, v in sorted(domains.items())},
            "unanswered": sum(q["id"] not in given for q in questions), "misses": misses}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("questions", nargs="+", type=Path)
    p.add_argument("--model", required=True)
    p.add_argument("--effort")
    p.add_argument("--notes", nargs="*", type=Path, default=[])
    p.add_argument("--batch", type=int, default=10)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--out", type=Path, help="write the marks and the ids missed, as JSON")
    a = p.parse_args()
    questions = [json.loads(line) for f in a.questions for line in f.read_text().splitlines()
                 if line.strip()]
    random.Random(a.seed).shuffle(questions)
    notes = "\n\n".join(f.read_text() for f in a.notes)
    model = ClaudeCommand(a.model, a.effort)
    batches = [questions[i:i + a.batch] for i in range(0, len(questions), a.batch)]

    def one(batch: list[dict]) -> dict[str, str]:
        for attempt in (1, 2):              # a dropped call is not a wrong answer: ask once more
            try:
                got = ask(batch, model, notes, a.seed)
                if got:
                    return got
            except (RuntimeError, subprocess.TimeoutExpired) as e:
                print(f"  call failed ({attempt}/2): {e}", file=sys.stderr)
        return {}

    given: dict[str, str] = {}
    with ThreadPoolExecutor(4) as pool:
        for got in pool.map(one, batches):
            given.update(got)
    result = {"model": a.model, "effort": a.effort, "notes": [f.name for f in a.notes],
              "seed": a.seed, **score(questions, given, a.seed)}
    low, high = result["range"]
    print(f"{a.model}{' + Sarathi' if notes else ' alone'}: {result['right']} of "
          f"{result['total']} ({100 * result['right'] / result['total']:.1f}%, 95% range "
          f"{100 * low:.1f} to {100 * high:.1f}); unanswered {result['unanswered']}")
    print("  " + "  ".join(f"D{k} {r}/{t}" for k, (r, t) in result["domains"].items()))
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
