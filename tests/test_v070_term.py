"""The live view in a terminal: lanes on a shared clock, told honestly."""
import json
import re
from pathlib import Path

import pytest

import safe_agent_harness
from safe_agent_harness import term
from safe_agent_harness.cli import main


def board(*events):
    b = term.Board()
    for ts, run, kind, more in events:
        b.add({"ts": ts, "trace_id": run, "event": kind, **more})
    return b


START = {"agent": "support", "task": "Refund order A1", "user": "api", "parent": None}
TWO = [
    (100.0, "a", "run_start", START),
    (101.0, "a", "model_step", {"step": 1, "tokens": 150, "dollars": 0.02}),
    (102.0, "a", "tool_call", {"tool": "lookup", "risk": "read"}),
    (102.0, "b", "run_start", {"agent": "ledger", "task": "What was charged?", "parent": "a"}),
    (103.0, "b", "model_step", {"step": 1, "tokens": 90, "dollars": 0.01}),
    (104.0, "b", "run_end", {"status": "ok", "stop_reason": "completed", "steps": 1, "tokens": 90, "dollars": 0.01}),
    (105.0, "a", "tool_result", {"tool": "lookup"}),
    (106.0, "a", "model_step", {"step": 2, "tokens": 300, "dollars": 0.04}),
    (107.0, "a", "approval_requested", {"tool": "refund"}),
]


def lane(lines, name):
    return next(line for line in lines if line.strip().startswith(name))


def test_every_event_kind_has_a_mark_and_every_mark_a_plain_form():
    here = Path(safe_agent_harness.__file__).parent
    emitted = {kind for name in ("core.py", "viz.py")
               for kind in re.findall(r'(?:\.event\(\s*[\w.]+,|\bsay\()\s*"(\w+)"', (here / name).read_text(encoding="utf-8"))}
    assert len(emitted) > 30 and emitted - set(term.MARKS) == set()
    used = "".join(m for m, _ in term.MARKS.values()) + "".join(term.RISK.values()) + term.LEGEND + "↑↓?!└›“”…"
    assert {c for c in used if ord(c) > 127} - {chr(k) for k in term.PLAIN} == set()


def test_runs_at_the_same_time_share_one_clock_and_a_handed_over_run_sits_under_its_caller():
    lines = board(*TWO).frame(width=100, height=30, now=108.0)
    a, b = lane(lines, "support"), lane(lines, "└ ledger")
    assert lines.index(b) == lines.index(a) + 1
    assert a.index("▸") < b.index("▸") < b.index("●") < a.index("‖")     # ledger worked inside support's run
    assert "1 waiting for approval" in lines[0] and "0 at work" in lines[0] and "1 ended" in lines[0]


def test_a_run_that_waits_is_not_told_as_done_and_a_tool_asked_for_is_not_a_call():
    b = board(*TWO)
    flow = dict(b.flow(b.runs["a"]))
    assert flow == {"Asked": "api", "Model": "2 turns", "Gate": "waiting for approval", "Tools": "1 call (lookup 1)",
                    "Checks": "none run", "Outcome": "waiting"}          # refund was asked for, and has not run
    assert b.state(b.runs["a"]) == ("‖", "wait", "waiting for approval")
    assert dict(b.flow(b.runs["b"]))["Asked"] == "support"                 # who handed it over
    b.add({"ts": 108.0, "trace_id": "a", "event": "approval_denied", "tool": "refund"})
    b.add({"ts": 109.0, "trace_id": "a", "event": "run_end", "status": "stopped", "stop_reason": "budget", "steps": 2})
    flow = dict(b.flow(b.runs["a"]))
    assert (flow["Gate"], flow["Tools"], flow["Outcome"]) == ("1 refused", "1 call (lookup 1)", "stopped: a limit was reached")
    assert b.state(b.runs["a"])[1] == "bad"


def test_a_paused_tool_that_was_not_run_did_not_fail_and_an_unconfirmed_call_is_said():
    b = board((1.0, "a", "run_start", START), (2.0, "a", "tool_call", {"tool": "lookup", "risk": "read"}),
              (3.0, "a", "tool_result", {"tool": "lookup"}), (4.0, "a", "tool_skipped", {"tool": "lookup"}),
              (4.0, "a", "tool_failed", {"tool": "lookup"}), (5.0, "a", "tool_call", {"tool": "refund", "risk": "irreversible"}),
              (6.0, "a", "outcome_unknown", {"tool": "refund", "key": "k1"}),
              (7.0, "a", "outcome_unknown", {"tool": "refund", "key": "k1"}))     # the same call, asked about again
    assert dict(b.flow(b.runs["a"]))["Tools"] == "2 calls (lookup 1, refund 1), 1 skipped, 1 not confirmed"
    assert "✗" not in "".join(m for _, m, _ in b.runs["a"]["marks"])           # nothing is drawn as failed


def test_a_resumed_run_is_at_work_again_and_trouble_the_counts_miss_is_said_in_words():
    b = board((1.0, "a", "run_start", START), (2.0, "a", "run_end", {"status": "stopped", "stop_reason": "budget"}),
              (3.0, "a", "run_resumed", {"agent": "support"}), (4.0, "a", "env_blocked", {"tool": "refund"}),
              (5.0, "a", "verification_failed", {"retrying": True}), (6.0, "a", "verification_passed", {}),
              (7.0, "a", "output_redacted", {}))
    flow = dict(b.flow(b.runs["a"]))
    assert b.state(b.runs["a"])[2] == "at work" and flow["Outcome"] == "not yet"
    assert flow["Gate"] == "blocked in this environment" and flow["Checks"] == "verified after a retry, answer redacted"


def test_an_event_long_after_the_last_run_or_an_odd_window_does_not_break_the_frame():
    b = board((1.0, "a", "run_start", START), (2.0, "a", "run_end", {"status": "ok"}), (500.0, "a", "eval", {"passed": True}))
    assert any(line.strip().startswith("support") for line in b.frame(now=501.0))
    assert b.frame(now=501.0, window=-5) and any("last event" in line for line in b.frame(now=501.0))
    b.add({"ts": "soon", "trace_id": "a", "event": "eval", "passed": True})      # a time that is not a number
    b.add({"ts": 3.0, "trace_id": ["x"], "event": "run_start"})


def test_a_run_handed_over_twice_sits_under_its_own_caller():
    lines = board((1.0, "a", "run_start", {"agent": "alpha"}), (2.0, "b", "run_start", {"agent": "beta", "parent": "a"}),
                  (3.0, "c", "run_start", {"agent": "gamma", "parent": "b"}), (4.0, "d", "run_start", {"agent": "delta"})).frame(now=5.0)
    names = [line.split()[0:2] for line in lines[2:6]]
    assert [n[0] if n[0] != "└" else "└ " + n[1] for n in names] == ["alpha", "└ beta", "└ gamma", "delta"]
    assert lane(lines, "└ beta").index("└") < next(x for x in lines if "gamma" in x).index("└")


def test_the_clock_covers_a_window_and_a_stale_trace_is_read_at_its_own_last_moment():
    b = board((10.0, "old", "run_start", {"agent": "early"}), (11.0, "old", "run_end", {"status": "ok"}), *TWO)
    lines = b.frame(now=108.0, window=60)
    assert not any(line.strip().startswith("early") for line in lines) and "2 ended" in lines[0]
    assert any(line.strip().startswith("early") for line in b.frame(now=108.0, window=0))
    b.add({"ts": 109.0, "trace_id": "a", "event": "run_end", "status": "ok", "stop_reason": "completed"})
    axis = next(line for line in b.frame(now=99999.0) if "last event" in line)   # not stretched to today
    assert " -4 s ┬" in axis and " -2 s ┬" in axis                      # the clock is marked at round steps back
    assert "+ - zoom the clock" in "\n".join(b.frame(now=109.0, keys=True)) and "zoom" not in "\n".join(b.frame(now=109.0))


def test_without_utf8_or_color_the_frame_is_plain_text_and_fits_the_width():
    lines = board(*TWO).frame(width=72, now=108.0, utf8=False)
    assert all(ord(c) < 128 for line in lines for c in line) and all(len(line) <= 72 for line in lines)
    odd = board((1.0, "a", "run_start", {"agent": "a-very-long-agent-name-indeed", "task": "résumé prüfen ↑"}),
                (2.0, "a", "model_routed", {"direction": "up"}), (3.0, "a", "run_end", {"status": "stopped", "stop_reason": "preflight"}))
    for width, height in ((20, 4), (30, 8), (40, 30), (200, 50)):
        for utf8 in (True, False):
            out = odd.frame(width=width, height=height, now=4.0, utf8=utf8)
            assert all(len(line) <= width for line in out) and len(out) <= height
            assert utf8 or "\n".join(out).encode("ascii")                         # nothing a narrow encoding cannot write
    many = board(*((float(i), f"r{i}", "run_start", {"agent": f"agent{i}"}) for i in range(40)))
    small = many.frame(width=30, height=8, now=41.0)
    assert len(small) <= 8 and small[0].startswith("✦ Sarathi") and any("agent39" in line for line in small)
    assert "\x1b" not in "\n".join(board(*TWO).frame(now=108.0))
    assert "\x1b[1;33m" in "\n".join(board(*TWO).frame(now=108.0, color=True))   # waiting, when color is wanted
    assert board().frame()[-1].strip().startswith("No run yet")


def test_the_watch_command_prints_one_frame_of_a_trace_file(tmp_path, capsys):
    trace = tmp_path / "trace.jsonl"
    trace.write_text("".join(json.dumps({"ts": ts, "trace_id": run, "event": kind, **more}) + "\n"
                             for ts, run, kind, more in TWO), encoding="utf-8")
    assert main(["watch", "--term", "--once", "--window", "0", str(trace)]) == 0
    out = capsys.readouterr().out
    assert "following trace.jsonl" in out and "└ ledger" in out and "Gate waiting for approval" in out and "\x1b" not in out
    assert main(["watch", "--term", "--once", str(tmp_path / "missing.jsonl")]) == 1      # a file that is not there is said
    assert "cannot read" in capsys.readouterr().err


def test_in_a_real_terminal_the_demo_plays_a_key_zooms_and_q_gives_the_screen_back():
    pty = pytest.importorskip("pty")                    # not on Windows
    import os
    import select
    import subprocess
    import sys
    import time

    fd, slave = pty.openpty()                           # the command itself, in a pseudo-terminal
    proc = subprocess.Popen([sys.executable, "-m", "safe_agent_harness.cli", "watch", "--term", "--demo", "story"],
                            stdin=slave, stdout=slave, stderr=slave, env={**os.environ, "TERM": "xterm"})
    os.close(slave)
    seen, sent, start = "", [], time.time()
    while time.time() - start < 20:
        if select.select([fd], [], [], 0.1)[0]:
            try:
                data = os.read(fd, 65536)
            except OSError:                             # the child closed the terminal: it has left
                break
            if not data:
                break
            seen += data.decode("utf-8", "replace")
        if "planner" in seen and not sent:              # the demo's agents arrived: zoom in
            sent.append(os.write(fd, b"+"))
        elif "showing the last 15 s" in seen and len(sent) == 1:
            sent.append(os.write(fd, b"q"))
    code = proc.wait(timeout=10)
    os.close(fd)
    assert "planner" in seen and "showing the last 15 s" in seen
    assert code == 0 and seen.rstrip().endswith("\x1b[?25h\x1b[?1049l")     # cursor and screen are given back


def test_a_tool_whose_environment_failed_is_counted_and_marks_between_minutes_say_so():
    board = term.Board()
    for i, event in enumerate([{"event": "run_start", "agent": "a", "task": "t"}, {"event": "tool_call", "tool": "db"},
                               {"event": "tool_result", "tool": "db", "status": "environment_failure"}]):
        board.add({"ts": 1000.0 + i, "trace_id": "r1", **event})
    run = board.runs["r1"]
    assert run["tally"]["environment"] == 1 and run["tally"]["failed"] == 0 and run["doing"] == ""
    assert [term._ago(s) for s in (30, 240, 270, 285, 3600, 7200)] == ["30 s", "4 min", "4.5 min", "4.75 min", "60 min", "2.0 h"]


def test_a_lane_names_its_model_and_a_watched_session_is_not_told_gates_it_does_not_have():
    b = term.Board()
    for i, e in enumerate([
        {"trace_id": "m", "event": "run_start", "agent": "fix tax", "task": "t", "user": "you", "source": "Claude Code"},
        {"trace_id": "m", "event": "model_step", "step": 1, "model": "claude-fable-5-2"},
        {"trace_id": "m", "event": "tool_call", "tool": "Agent"},
        {"trace_id": "s", "event": "run_start", "agent": "map the code", "task": "t", "parent": "m", "source": "Claude Code"},
        {"trace_id": "s", "event": "model_step", "step": 1, "model": "claude-haiku-4-5-20251001"},
        {"trace_id": "s", "event": "tool_call", "tool": "Grep"}, {"trace_id": "s", "event": "tool_call", "tool": "Grep"},
    ]):
        b.add({"ts": 1000.0 + i, **e})
    lines = b.frame(110, 20, now=1010.0)
    assert lines[1].strip() == "models  fable-5-2 1 agent, 1 at work · haiku-4-5 1 agent, 1 at work"
    main, sub = (next(x for x in lines if x.strip().startswith(name)) for name in ("fix tax", "└ map the code"))
    assert "fable-5-2" in main and "haiku-4-5" in sub and main.index("fable-5-2") == sub.index("haiku-4-5")   # one column
    assert dict(b.flow(b.runs["s"])) == {"Asked": "fix tax", "Model": "1 turn", "Tools": "2 calls (Grep 2)", "Outcome": "not yet"}
    assert "models" not in "".join(b.frame(60, 8, now=1010.0))          # a small terminal keeps the lanes, not the extras


def test_what_a_trace_names_cannot_break_the_frame_and_hidden_lanes_are_counted():
    board = term.Board()
    board.add({"trace_id": "lead", "event": "run_start", "ts": 100.0, "agent": "lead", "task": "t", "source": "Claude Code"})
    for i in range(30):
        board.add({"trace_id": f"w{i}", "event": "run_start", "ts": 101.0 + i, "agent": f"worker {i}", "task": "t", "parent": "lead"})
        board.add({"trace_id": f"w{i}", "event": "model_step", "ts": 102.0 + i, "step": 1, "tokens": 1,
                    "model": "us.anthropic.claude-opus-4-5-20251101-v1:0" if i % 2 else "evil\x1b[31m\nname"})
    lines = board.frame(width=120, height=24, now=140.0, window=0)
    text = "\n".join(lines)
    assert len(lines) <= 24 and all(len(line) <= 120 for line in lines)
    assert "\x1b" not in text and "opus-4-5 15 agents" in text              # no escape code; no vendor path, date or build
    assert lines[3].startswith("  lead") and "\u2514 worker 29" in text       # the agent they work for stays in view
    assert "more not shown" in text


def test_a_short_terminal_keeps_each_lead_above_its_workers_and_says_what_it_left_out():
    board = term.Board()
    for lead in ("billing lead", "search lead"):
        board.add({"trace_id": lead, "event": "run_start", "ts": 100.0, "agent": lead, "task": "t", "source": "Claude Code"})
        for i in range(6):
            board.add({"trace_id": f"{lead}{i}", "event": "run_start", "ts": 101.0 + i, "agent": f"{lead[:-5]} worker {i}", "task": "t",
                       "parent": lead, "source": "Claude Code"})
    for height in (10, 12, 16):
        lines = board.frame(width=80, height=height, now=120.0, window=0)
        lanes = [line for line in lines if "lead" in line[:16] or "\u2514" in line[:6]]
        assert len(lines) <= height and "more not shown" in "\n".join(lines)
        assert all(line.startswith("  \u2514") or "lead" in line[:16] for line in lanes)       # no worker stands alone as if nobody started it
        for i, line in enumerate(lanes):
            if line.startswith("  \u2514"):                                                     # and each is under its own lead
                above = next(up for up in reversed(lanes[:i]) if not up.startswith("  \u2514"))
                assert line.split()[1] == above.split()[0]
