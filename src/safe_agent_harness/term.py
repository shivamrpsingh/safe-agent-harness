"""The live view in a terminal: one lane for each run, on one shared clock.

    safe-agent-harness watch --term [trace.jsonl]

It reads the same events as the browser view and needs no browser and no dependency. Each
run is a line. Across the line, time runs from left to right for every run alike, so runs
that work at the same time sit under each other, and a run handed over by another sits
under its caller and starts where that one called it. A mark is the most serious thing that
happened in that slice of time. Under the lanes, the run that most needs a reader is told
stage by stage.

Nothing is drawn that was not recorded: a tool that was asked for and has not run is not a
call, a paused tool that was passed over did not fail, and a run that waits or is still
working is never told as ended.
"""
from __future__ import annotations

import json
import os
import queue
import re
import shutil
import signal
import sys
import textwrap
import threading
import time
from typing import Any, TextIO

# event kind -> (mark, tone). Tones: info, good, warn, wait, bad. The mark alone says how
# it went; color only repeats it.
MARKS: dict[str, tuple[str, str]] = {
    "run_start": ("▸", "info"), "run_resumed": ("▸", "info"),
    "model_step": ("✦", "info"), "model_routed": ("↕", "info"),
    "model_failed": ("✗", "bad"), "model_fallback": ("⇄", "warn"), "model_skipped": ("⇄", "warn"),
    "route_error": ("✗", "bad"), "degraded": ("!", "warn"),
    "approval_requested": ("‖", "wait"), "decision_requested": ("‖", "wait"),
    "approval_granted": ("✓", "good"), "decision_made": ("·", "info"),
    "approval_denied": ("✗", "bad"), "approver_error": ("✗", "bad"), "args_rejected": ("✗", "bad"),
    "idempotency_rejected": ("✗", "bad"), "unknown_tool": ("✗", "bad"), "env_blocked": ("✗", "bad"),
    "tool_blocked": ("✗", "bad"), "after_tool_error": ("!", "warn"),
    "preflight_failed": ("✗", "bad"), "tool_skipped": ("!", "warn"), "tool_retry": ("↻", "warn"), "model_retry": ("↻", "warn"),
    "tool_submitted": ("◆", "info"), "tool_call": ("○", "info"), "tool_result": ("✓", "good"),
    "tool_failed": ("✗", "bad"), "tool_fallback": ("⇄", "warn"), "reconciled": ("✓", "good"),
    "reconcile_error": ("✗", "bad"), "outcome_unknown": ("?", "bad"), "output_redacted": ("!", "warn"),
    "output_blocked": ("✗", "bad"), "injection_suspected": ("!", "warn"),
    "eval": ("✓", "good"), "verification_failed": ("✗", "bad"), "verification_passed": ("✓", "good"),
    "monitor_error": ("✗", "bad"), "stalled": ("!", "bad"),
    "correction_suggested": ("↻", "warn"), "correction_applied": ("↻", "good"), "correction_rejected": ("↻", "info"),
    "run_end": ("●", "good"), "run_error": ("■", "bad"),
}
RISK = {"read": "○", "write": "◇", "irreversible": "◆"}       # a tool is drawn by what it can do
# Trouble the counts in the flow line do not speak for is told there in words: kind -> (stage, words).
NOTES = {
    "model_failed": ("Model", "a model call failed"), "route_error": ("Model", "routing error"),
    "env_blocked": ("Gate", "blocked in this environment"), "preflight_failed": ("Gate", "preflight failed"),
    "approver_error": ("Gate", "approver error"), "tool_blocked": ("Gate", "a rule refused a call"),
    "after_tool_error": ("Tools", "a result could not be tidied"),
    "injection_suspected": ("Tools", "injection suspected"), "reconcile_error": ("Tools", "could not reconcile"),
    "output_blocked": ("Checks", "answer blocked"), "output_redacted": ("Checks", "answer redacted"),
    "stalled": ("Checks", "no progress"), "monitor_error": ("Checks", "monitor error"),
}
LEGEND = ("▸ start  ✦ model  ○ ◇ ◆ tool: reads, writes, cannot be undone  ✓ went well  ✗ failed or refused  "
          "‖ waits for a person  ! needs a look  ↻ correction  ⇄ backup  ● answer  ■ stopped  ─ at work")
PLAIN = str.maketrans("▸✦↕↑↓✗⇄‖✓·◆○◇↻●■─└›“”…┬", ">*^^vx=|v.#o+~@X-`>\"\"~+")   # for a terminal without UTF-8
TICKS = (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 21600, 43200, 86400)   # where the clock may be marked
ZOOM = (15.0, 60.0, 300.0, 900.0, 3600.0, 0.0)     # the windows the + and - keys step through; 0 is everything
SERIOUS = ["info", "good", "warn", "wait", "bad"]
COLOR = {"good": "32", "warn": "33", "wait": "1;33", "bad": "31", "dim": "2", "bold": "1"}
STOPS = {  # the same words as the browser view
    "budget": "stopped: a limit was reached", "stalled": "stopped: no progress",
    "rate_limited": "stopped: rate limit reached", "disabled": "stopped: kill switch is on",
    "output_rejected": "stopped: the answer failed a safety check",
    "verification_failed": "stopped: the answer failed verification", "error": "stopped: internal error",
    "interrupted": "stopped: interrupted by you", "quiet": "stopped: the session went quiet",
    "truncated": "stopped: the model's reply was cut off", "empty_reply": "stopped: the model returned no answer",
    "preflight": "stopped: the configuration is not safe for production",
}
WAITING = "waiting for approval"           # this view cannot answer, so it does not say "for you"
Line = list[tuple[str, str]]                # a line is pieces of (text, tone), clipped to the width before it is colored


def _mark(e: dict) -> tuple[str, str]:
    kind = e.get("event", "")
    mark, tone = MARKS.get(kind, ("·", "info"))
    if kind in ("tool_call", "tool_submitted"):
        mark = RISK.get(e.get("risk", ""), mark)
    elif kind == "tool_result" and e.get("status") == "failed":
        mark, tone = "✗", "bad"
    elif kind == "tool_result" and e.get("check"):       # a test, lint or build command that says how it went
        mark, tone = ("✗", "bad") if e["check"] == "failed" else ("!", "warn") if e.get("note") else ("✓", "good")
    elif (kind == "tool_result" and e.get("status") == "environment_failure") or (kind == "eval" and not e.get("passed")):
        mark, tone = "!", "warn"
    elif kind == "verification_failed" and e.get("retrying"):
        tone = "warn"
    elif kind == "model_routed":
        mark = {"up": "↑", "down": "↓"}.get(e.get("direction", ""), mark)
    elif kind == "run_end" and e.get("status") != "ok":
        mark, tone = "■", "bad"
    return mark, tone


class Board:
    """What the events say so far, run by run. Feed it events; ask it for a frame."""

    def __init__(self) -> None:
        self.runs: dict[str, dict[str, Any]] = {}
        self.last = 0.0                     # the time of the newest event

    def add(self, e: dict) -> None:
        rid, kind = e.get("trace_id"), e.get("event", "")
        if not rid or not isinstance(rid, str):
            return
        try:
            ts = float(e.get("ts") or 0)
        except (TypeError, ValueError):
            ts = self.last
        self.last = max(self.last, ts)
        r = self.runs.get(rid)
        if r is None:                       # a run met part-way through still gets a lane
            r = self.runs[rid] = {
                "id": rid, "agent": str(e.get("agent") or rid[:8]), "task": e.get("task") or "", "user": e.get("user") or "",
                "parent": e.get("parent") or "", "t0": ts, "end": 0.0, "status": "running", "stop": "", "asked": 0.0,
                "steps": 0, "tokens": 0, "dollars": 0.0, "marks": [], "open": set(), "unsure": set(), "skipping": "",
                "model": "", "via": str(e.get("source") or ""), "used": {},
                "unresolved": [], "backups": 0, "verified": "", "notes": {},
                "tally": dict.fromkeys(("calls", "failed", "skipped", "environment", "unknown", "approved", "refused",
                                        "passed", "flagged", "fixed"), 0)}
        mark, tone = _mark(e)
        t, was_open, tool = r["tally"], bool(r["open"]), str(e.get("tool"))
        if kind == "tool_failed" and r["skipping"] == tool:      # a paused tool is recorded as skipped and then as
            mark, tone, kind = "!", "warn", "tool_passed_over"   # failed: it did not run, so it did not fail
        r["skipping"] = tool if kind == "tool_skipped" else ""
        r["marks"].append((ts, mark, tone))
        if kind in ("tool_result", "tool_failed"):
            r["doing"] = ""                 # between calls it is the model's turn
        if kind in NOTES:
            stage, words = NOTES[kind]
            if words not in r["notes"].setdefault(stage, []):
                r["notes"][stage].append(words)
        if kind == "run_resumed":           # it is at work again: its earlier stop is no longer how it stands
            r.update(status="running", stop="", end=0.0, agent=str(e.get("agent") or r["agent"]), task=e.get("task") or r["task"])
        elif kind == "model_step":
            r["steps"], r["tokens"], r["dollars"] = e.get("step", r["steps"]), e.get("tokens", r["tokens"]), e.get("dollars", r["dollars"])
            r["model"] = _model(e.get("model")) or r["model"]
        elif kind == "model_fallback":
            r["backups"] += 1
        elif kind == "degraded":            # why it is about to stop, in the harness's words
            r["why"] = str(e.get("reason") or "")
        elif kind == "tool_call":           # recorded when the tool runs, after any approval
            t["calls"] += 1
            r["used"][tool] = r["used"].get(tool, 0) + 1
            args = e.get("args") if isinstance(e.get("args"), dict) else {}
            what = next((str(args[k]) for k in ("description", "file_path", "path", "pattern", "query", "url", "command")
                         if args.get(k)), "")
            r["doing"] = tool + (": " + " ".join(what.split()) if what else "")
        elif kind == "tool_skipped":
            t["skipped"] += 1
        elif kind == "tool_failed" or (kind == "tool_result" and e.get("status") == "failed"):
            t["failed"] += 1
        elif kind == "tool_result" and e.get("status") == "environment_failure":
            t["environment"] += 1
        elif kind == "outcome_unknown":     # one call can be reported as unconfirmed more than once
            r["unsure"].add(e.get("key") or tool)
            t["unknown"] = len(r["unsure"])
        elif kind == "approval_requested":
            r["open"].add("tool:" + tool)
        elif kind == "decision_requested":
            r["open"].add(str(e.get("id")))
        elif kind == "decision_made":
            r["open"].discard(str(e.get("id")))
        elif kind in ("approval_granted", "approval_denied"):
            r["open"].discard("tool:" + tool)
            t["approved" if kind == "approval_granted" else "refused"] += 1
        elif kind in ("args_rejected", "idempotency_rejected", "unknown_tool", "tool_blocked"):
            t["refused"] += 1
        elif kind == "eval":
            t["passed" if e.get("passed") else "flagged"] += 1
        elif kind == "correction_applied":
            t["fixed"] += 1
        elif kind == "verification_failed":
            r["verified"] = "verification failed, sent back" if e.get("retrying") else "verification failed"
        elif kind == "verification_passed":
            r["verified"] = "verified after a retry" if r["verified"] else "verified"
        elif kind == "run_end":
            r.update(status=e.get("status") or "ended", stop=e.get("stop_reason") or "", end=ts,
                     steps=e.get("steps", r["steps"]), tokens=e.get("tokens", r["tokens"]),
                     dollars=e.get("dollars", r["dollars"]), unresolved=e.get("unresolved") or [])
            r["open"].clear()
        if r["open"] and not was_open:
            r["asked"] = ts                 # it has been waiting for a person since now

    # ---------- how a run stands, in words
    @staticmethod
    def state(r: dict) -> tuple[str, str, str]:
        """(mark, tone, words) for where a run stands now."""
        if r["status"] == "running":
            return ("‖", "wait", WAITING) if r["open"] else ("─", "info", r.get("doing") or "at work")
        if r["status"] != "ok":
            return "■", "bad", "stopped: " + r["why"] if r["stop"] == "budget" and r.get("why") else STOPS.get(r["stop"], "stopped")
        if r["unresolved"]:
            return "!", "warn", "completed with open items"
        if r["backups"]:
            return "!", "warn", "completed on a backup"
        return "●", "good", "completed"

    def flow(self, r: dict) -> list[tuple[str, str]]:
        """The run stage by stage, as the browser view tells it: (stage, what happened there)."""
        t, giver = r["tally"], self.runs.get(r["parent"])
        waiting = r["status"] == "running" and bool(r["open"])

        def told(stage: str, *parts: Any, quiet: str = "") -> tuple[str, str]:
            return stage, ", ".join([p for p in parts if p] + r["notes"].get(stage, [])) or quiet

        def some(n: int, one: str, many: str) -> str:
            return f"{n} {one if n == 1 else many}" if n else ""

        most = sorted(r["used"].items(), key=lambda x: -x[1])    # which tools, the most used first
        which = " (" + ", ".join(f"{name} {n}" for name, n in most[:4]) + (f", +{len(most) - 4} more" if len(most) > 4 else "") + ")" if most else ""
        stages = [
            ("Asked", giver["agent"] if giver else "another run" if r["parent"] else (r["user"] or "your code")),
            told("Model", f"{r['steps']} turn{'' if r['steps'] == 1 else 's'}", r["backups"] and "backup used"),
            told("Gate", waiting and WAITING, t["approved"] and f"{t['approved']} approved",
                 t["refused"] and f"{t['refused']} refused", quiet="nothing held"),
            told("Tools", some(t["calls"], "call", "calls") + which, t["failed"] and f"{t['failed']} failed",
                 t["skipped"] and f"{t['skipped']} skipped", some(t["environment"], "environment problem", "environment problems"),
                 t["unknown"] and f"{t['unknown']} not confirmed", quiet="none used"),
            told("Checks", t["passed"] and f"{t['passed']} passed", t["flagged"] and f"{t['flagged']} flagged",
                 t["fixed"] and f"{t['fixed']} corrected", r["verified"], quiet="none run"),
            ("Outcome", ("waiting" if waiting else "not yet") if r["status"] == "running" else self.state(r)[2]),
        ]
        # A coding tool's session file says nothing of a gate or of checks, so they are not told as "nothing".
        return [s for s in stages if not (r["via"] and s[0] in ("Gate", "Checks"))]

    # ---------- one frame
    def frame(self, width: int = 100, height: int = 30, now: float | None = None, color: bool = False,
              utf8: bool = True, source: str = "", window: float = 60.0, keys: bool = False) -> list[str]:
        """The lanes as lines of text, none wider than `width` and no more than `height` of them.

        `window` is how many seconds the clock covers; 0 is the whole trace.
        """
        width, height, window = max(width, 20), max(height, 4), max(window, 0.0)
        runs = sorted(self.runs.values(), key=lambda r: r["t0"])
        live = [r for r in runs if r["status"] == "running"]
        # A trace that stopped being written is read at its own last moment, not stretched to today.
        clock = time.time() if now is None else now
        fresh = bool(live) and clock - self.last <= 30
        now = clock if fresh else self.last
        waiting = sum(1 for r in live if r["open"])
        head: list[Line] = [[(_clip(f"✦ Sarathi  {len(live) - waiting} at work · {waiting} {WAITING} · {len(runs) - len(live)} ended"
                                    + (f"   {source}" if source else ""), width), "bold")], []]
        if not runs:
            return self._emit([*head, [("  No run yet. Lanes appear here as agents start.", "dim")]], width, height, color, utf8)
        # Which model each agent is on (that of its latest run that says), and how many agents each model has.
        on: dict[str, str] = {}
        for r in runs:
            on[r["agent"]] = r["model"] or on.get(r["agent"], "")
        busy = {r["agent"] for r in live}
        count = {m: sum(1 for x in on.values() if x == m) for m in on.values() if m}
        if count and height >= 10:
            parts = []
            for m in sorted(count, key=lambda m: (-count[m], m)):
                at_work = sum(1 for a, x in on.items() if x == m and a in busy)
                parts.append(f"{m} {count[m]} agent{'s' if count[m] != 1 else ''}" + (f", {at_work} at work" if at_work else ""))
            fits = [p for i, p in enumerate(parts) if len(" · ".join(parts[:i + 1])) <= width - 20] or parts[:1]   # whole models only
            more = f" · +{len(parts) - len(fits)} more" if len(parts) > len(fits) else ""
            head.insert(1, [("  models  ", "dim"), (_clip(" · ".join(fits) + more, width - 10), "")])

        lo = now - window if window else 0.0            # runs that ended before the clock begins have no lane
        inside = [r for r in runs if (r["end"] or now) >= lo] or runs[-1:]
        # the run that most needs a reader: one that waits, else one at work, else the newest
        focus = next((r for r in reversed(inside) if r["status"] == "running" and r["open"]),
                     next((r for r in reversed(inside) if r["status"] == "running"), inside[-1]))
        cost = (f"{focus['model']} · " if focus["model"] else "") + f"turn {focus['steps']} · {int(focus['tokens'] or 0):,} tokens" \
            + ("" if focus["via"] else f" · ${float(focus['dollars'] or 0):.2f}")
        task = " ".join(str(focus["task"]).split())
        about: list[Line] = [[], [("  ", ""), (_clip(focus["agent"], 24), "bold"),
                                  (f"  {cost}  “{_clip(task, max(12, width - 30 - len(cost) - min(len(focus['agent']), 24)))}”", "")]]
        about += [[("  " + line, "")] for line in textwrap.wrap(" › ".join(f"{s} {t}" for s, t in self.flow(focus)), width - 4)]
        legend: list[Line] = [[], *([("  " + line, "dim")] for line in textwrap.wrap(LEGEND, width - 4))]
        if keys:                                        # only where a key can be read
            legend.append([("  + - zoom the clock · 0 everything · q quit      showing "
                            + (f"the last {_ago(window)}" if window else "everything"), "dim")])
        # What does not fit goes in this order: the legend, the flow line, the line about the run, then lanes.
        want = min(3, len(inside))
        lanes_in = len({(r["agent"], r["parent"] and self.runs.get(r["parent"], r)["agent"]) for r in inside})
        if height - len(head) - 1 - len(about) - len(legend) < max(want, lanes_in):     # an agent's lane before the key to the marks
            legend = []
        if height - len(head) - 1 - len(about) < want:
            about = about[:2]
        if height - len(head) - 1 - len(about) < want:
            about = []
        room = height - len(head) - 1 - len(about) - len(legend)
        if lanes_in > room > 1:
            room -= 1                                   # a line to say how many are not shown
        shown = sorted(inside, key=lambda r: (r["status"] == "running", r["t0"]))[-max(1, room):]   # those at work, then the newest
        if focus not in shown:
            shown = [focus, *shown[1:]]
        kept = {focus["id"]}
        for r in list(shown):                           # the agent a shown lane works for is shown too, in place of the oldest other
            boss = self.runs.get(r["parent"])
            if boss and boss in inside and boss not in shown:
                called = {x["parent"] for x in shown}    # a lane others work for is not the one to give up its place
                spare = next((x for x in shown if x["id"] not in kept and x is not r and x["id"] not in called), None)
                if spare:
                    shown[shown.index(spare)] = boss
                    kept.add(boss["id"])
        shown.sort(key=lambda r: r["t0"])

        ids, order, seen = {r["id"] for r in shown}, [], set()

        def walk(r: dict, depth: int) -> None:          # a run handed over by another sits under it, at any depth
            if r["id"] in seen:
                return
            seen.add(r["id"])
            order.append((r, depth))
            for c in shown:
                if c["parent"] == r["id"]:
                    walk(c, depth + 1)

        for r in shown:
            if r["parent"] not in ids or r["parent"] == r["id"]:
                walk(r, 0)
        for r in shown:                                 # two runs that name each other: neither is lost
            walk(r, 0)

        # An agent's runs that follow each other share one lane: a lane is an agent, not a turn.
        rows: list[dict] = []
        row_of: dict[str, int] = {}
        for r, depth in order:
            mark = (depth, r["agent"], row_of.get(r["parent"], -1) if depth else -1)
            row = next((x for x in rows if x["mark"] == mark and 0 < x["runs"][-1]["end"] <= r["t0"]), None)
            if row is None:
                row = {"mark": mark, "runs": [], "label": ("  " * (depth - 1) + "└ " if depth else "") + r["agent"]}
                rows.append(row)
            row["runs"].append(r)
            row_of[r["id"]] = rows.index(row)
        names = min(max(len(x["label"]) for x in rows), 24 if width < 120 else 34, width // 4)
        words = min(max(len(self.state(x["runs"][-1])[2]) for x in rows) + 2, max(8, width // 3))
        tags = [next((r["model"] for r in reversed(x["runs"]) if r["model"]), "") for x in rows]
        mcol = min(max(map(len, tags)), 20 if width >= 100 else 11) if width >= 70 else 0    # a column for the model, where there is room
        cols = max(4, width - names - words - 6 - (mcol + 2 if mcol else 0))
        gap = [(_clip(t, mcol).ljust(mcol) + "  ", "dim") for t in tags] if mcol else [("", "")] * len(rows)
        t0 = max(lo, min(r["t0"] for r, _ in order))
        span = max(now - t0, 1e-6)

        def col(ts: float) -> int:
            return min(cols - 1, max(0, int((ts - t0) / span * cols)))

        lanes: list[Line] = []
        for row, tag in zip(rows, gap):
            cells = [(" ", "")] * cols
            for r in row["runs"]:
                last = col(r["end"] or now)
                for i in range(col(r["t0"]), last + 1):
                    cells[i] = ("─", "dim")
                for ts, mark, tone in r["marks"]:        # the most serious thing in a slice of time wins it
                    if ts < t0:
                        continue
                    held = cells[col(ts)][1] if cells[col(ts)][1] in SERIOUS else ""
                    if not held or SERIOUS.index(tone) >= SERIOUS.index(held):
                        cells[col(ts)] = (mark, tone)
                if r["status"] == "running" and r["open"]:      # it has been waiting since it asked
                    for i in range(col(r["asked"]), last + 1):
                        cells[i] = ("‖", "wait")
            r = row["runs"][-1]                          # the lane speaks for its latest run
            mark, tone, text = self.state(r)
            lanes.append([("  ", ""), (_clip(row["label"], names).ljust(names), "bold" if r["status"] == "running" else ""),
                          ("  ", ""), tag, *cells, ("  ", ""), (_clip(mark + " " + text, words), tone)])
        # The clock under the lanes: a mark at each round step back from the right edge, with how long ago it was.
        end = " now" if fresh else " last event"
        axis = list("─" * max(cols - len(end), 0) + end)[-cols:]
        step = next((x for x in TICKS if span / x * 10 <= cols), TICKS[-1])
        free = cols - len(end)                          # nothing is written over the words at the right edge
        for k in range(1, cols):
            at, text = cols - round(k * step / span * cols), f" -{_ago(k * step)} "
            if k * step >= span or at - len(text) < 0:
                break
            if at < free:
                axis[at - len(text):at + 1] = text + "┬"
                free = at - len(text)
        lanes.append([("  " + " " * names + "  " + " " * (mcol + 2 if mcol else 0) + "".join(axis), "dim")])
        if lanes_in > len(rows) and len(head) + len(lanes) + len(about) + len(legend) < height:
            lanes.insert(-1, [(f"  +{lanes_in - len(rows)} more not shown: those at work come first. A taller window shows more.", "dim")])
        return self._emit([*head, *lanes, *about, *legend], width, height, color, utf8)

    @staticmethod
    def _emit(lines: list[Line], width: int, height: int, color: bool, utf8: bool) -> list[str]:
        out = []
        for line in lines[:height]:
            room, text = width, ""
            for piece, tone in line:
                if not utf8:                             # plain marks, and nothing a narrow encoding cannot write
                    piece = piece.translate(PLAIN).encode("ascii", "replace").decode("ascii")
                piece = _plain(piece)[:room]             # a name from a trace cannot move the cursor or break the line
                room -= len(piece)
                text += f"\x1b[{COLOR[tone]}m{piece}\x1b[0m" if color and tone in COLOR and piece else piece
            out.append(text)
        return out


def _clip(text: str, width: int) -> str:
    return text if len(text) <= width else text[:max(width - 1, 0)] + "…"


def _model(name: Any) -> str:
    """A model's name as short as it stays clear: no vendor path, no date, no build."""
    return re.sub(r"^(models/|[\w.]+\.)?(anthropic\.)?(claude-)?|(-\d{8})?(-v\d+(:\d+)?)?$", "", _plain(name))


def _plain(text: Any) -> str:
    """Text from a trace with nothing in it that moves the cursor or colours the terminal."""
    return re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]|[\x00-\x1f\x7f-\x9f]", " ", str(text or ""))


def _ago(seconds: float) -> str:
    return f"{seconds:.0f} s" if seconds < 90 else f"{seconds / 60:.3g} min" if seconds < 5400 else f"{seconds / 3600:.1f} h"


def _feed(board: Board, line: str) -> None:
    try:
        event = json.loads(line)
    except (TypeError, ValueError):
        return
    if isinstance(event, dict):
        board.add(event)


def watch_term(trace: str | None = None, once: bool = False, window: float = 60.0,
               out: TextIO | None = None, demo: str = "story", code: str | None = None) -> int:
    """The `safe-agent-harness watch --term` command.

    With a trace file, follow it; with none, play the built-in demo. When the output is not
    a terminal, or with `once`, print one frame of what is there and stop.
    """
    out = out or sys.stdout
    tty = out.isatty() and not once and os.environ.get("TERM") != "dumb"
    color = tty and "NO_COLOR" not in os.environ
    utf8 = "utf" in (getattr(out, "encoding", "") or "").lower()
    board = Board()
    source = f"following {os.path.basename(trace)}" if trace else "demo"
    if code and not trace:
        source = f"coding sessions in {os.path.basename(os.path.abspath(code))}"

    view = {"window": max(window, 0.0), "keys": False}

    def draw() -> list[str]:
        size = shutil.get_terminal_size((100, 30))      # before Python 3.11 a terminal that reports no size gives 0
        return board.frame(size.columns or 100, size.lines or 30, color=color, utf8=utf8, source=source,
                           window=view["window"], keys=bool(view["keys"]))

    if not tty:                              # one frame of everything there is, read here and now
        if trace:
            try:
                with open(trace, encoding="utf-8") as f:
                    for line in f:
                        _feed(board, line)
            except OSError as error:
                print(f"cannot read {trace}: {error.strerror or error}", file=sys.stderr)
                return 1
        elif code:
            from .sessions import Watcher
            Watcher(code, lambda line: _feed(board, line)).step()
        else:
            from ._demo import run_demo
            lock = threading.Lock()          # the demo's agents write from several threads

            def sink(line: str) -> None:
                with lock:
                    _feed(board, line)
            run_demo(sink, delay=0.05, parallel=True, demo=demo)
        print("\n".join(draw()), file=out)
        return 0

    lines: queue.SimpleQueue[str] = queue.SimpleQueue()   # every event, in order; nothing is dropped
    stop = threading.Event()

    def tail() -> None:
        offset, pending = 0, ""
        while not stop.is_set():
            try:
                with open(str(trace), encoding="utf-8") as f:
                    f.seek(offset)
                    chunk = f.read()
                    offset = f.tell()
            except OSError:
                chunk = ""
            if chunk:
                *whole, pending = (pending + chunk).split("\n")
                for line in whole:
                    lines.put(line)
            else:
                stop.wait(0.25)

    def play() -> None:
        from ._demo import run_demo
        while not stop.is_set():
            run_demo(lines.put, delay=0.8, parallel=True, demo=demo)
            stop.wait(6)

    def handle(line: str) -> None:
        if not line.startswith("\x00"):
            return _feed(board, line)
        key, now = line[1:], view["window"] or float("inf")     # a key: step the clock in or out, or leave
        if key in "qQ":
            raise KeyboardInterrupt
        if key in "+=":
            view["window"] = max((z for z in ZOOM if 0 < z < now), default=ZOOM[0])
        elif key in "-_":
            view["window"] = min((z for z in ZOOM if z > now), default=0.0)
        elif key == "0":
            view["window"] = 0.0

    def take(wait: float) -> bool:
        try:
            handle(lines.get(timeout=wait) if wait else lines.get_nowait())
        except queue.Empty:
            return False
        while True:
            try:
                handle(lines.get_nowait())
            except queue.Empty:
                return True

    restore = None                               # how the keyboard was, to give it back
    try:                                         # keys are read one at a time where the system allows it
        import select
        import termios
        import tty
        fd = sys.stdin.fileno()
        if os.isatty(fd):
            restore = (fd, termios.tcgetattr(fd))
            tty.setcbreak(fd)                    # Ctrl+C still works: it stays a signal
            view["keys"] = True

            def keys() -> None:
                while not stop.is_set():
                    if select.select([fd], [], [], 0.2)[0]:
                        lines.put("\x00" + os.read(fd, 1).decode("ascii", "replace"))
            threading.Thread(target=keys, daemon=True, name="term-keys").start()
    except (ImportError, OSError, ValueError):   # Windows, or no keyboard: it runs without keys
        pass

    def ended(*_: Any) -> None:
        raise KeyboardInterrupt

    try:
        signal.signal(signal.SIGTERM, ended)     # a kill gives the screen back too
    except ValueError:                           # not the main thread: Ctrl+C still works
        pass
    def sessions() -> None:
        from .sessions import Watcher
        watcher = Watcher(str(code), lines.put, wait=2)
        watcher.step()
        watcher.follow(stop)

    threading.Thread(target=tail if trace else sessions if code else play, daemon=True, name="term-feed").start()
    out.write("\x1b[?1049h\x1b[?25l")            # its own screen, no cursor; both are given back on the way out
    try:
        while True:
            changed = take(1.0)                  # sleeps here until something happens
            if changed:
                time.sleep(0.15)                 # let a burst of events land, then draw them together
                take(0)
            if changed or any(r["status"] == "running" for r in board.runs.values()):   # the clock moves the lanes
                out.write("\x1b[H" + "\x1b[K\n".join(draw()) + "\x1b[K\x1b[J")
                out.flush()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        if restore:
            import termios
            termios.tcsetattr(restore[0], termios.TCSADRAIN, restore[1])
        out.write("\x1b[?25h\x1b[?1049l")
        out.flush()
    return 0
