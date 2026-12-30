"""Coding sessions as runs: what Claude Code writes while it works, read as the harness's events."""
import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

from safe_agent_harness import sessions
from safe_agent_harness.cli import main
from safe_agent_harness.sessions import Watcher, find

START = time.time() - 100                # a session from a minute or two ago


def rec(kind, t, **fields):
    stamp = datetime.fromtimestamp(START + t, timezone.utc).isoformat().replace("+00:00", "Z")
    return json.dumps({"type": kind, "timestamp": stamp, "uuid": f"u{t}", **fields}, separators=(",", ":"))


def said(t, mid, *blocks, stop="tool_use", **fields):
    return rec("assistant", t, message={"id": mid, "model": "some-model", "role": "assistant", "content": list(blocks),
                                        "stop_reason": stop, "usage": {"input_tokens": 10, "output_tokens": 5,
                                                                       "cache_read_input_tokens": 900}}, **fields)


def use(tool_id, name, **args):
    return {"type": "tool_use", "id": tool_id, "name": name, "input": args}


def result(t, tool_id, error=False):
    return rec("user", t, message={"role": "user", "content": [{"type": "tool_result", "tool_use_id": tool_id,
                                                                "content": "boom" if error else "file text", "is_error": error}]})


def project(tmp_path):
    """A folder with one session that reads, pushes, starts a sub-agent, answers, and is woken once more."""
    folder = tmp_path / "shop"
    folder.mkdir()
    root = tmp_path / "claude" / "projects"
    home = root / re.sub(r"[^A-Za-z0-9]", "-", str(folder.resolve()))
    (home / "s1" / "subagents").mkdir(parents=True)
    typed = {"origin": {"kind": "human"}, "cwd": str(folder), "gitBranch": "fix/login"}
    lines = [
        json.dumps({"type": "agent-name", "agentName": "login fix", "sessionId": "s1"}, separators=(",", ":")),
        rec("user", 1, message={"role": "user", "content": "An older prompt"}, **typed),
        said(2, "m0", {"type": "text", "text": "Done."}, stop="end_turn"),
        rec("user", 10, message={"role": "user", "content": "Fix the login bug, mail jane@example.com when done"}, **typed),
        said(11, "m1", {"type": "thinking", "thinking": "private"}),
        said(11, "m1", use("t1", "Read", file_path="auth/login.py")),
        result(12, "t1"),
        said(13, "m2", use("t2", "Write", file_path="auth/login.py", content="SECRET FILE BODY")),
        result(14, "t2"),
        said(15, "m3", use("t3", "Bash", command="git push origin fix/login", description="Push the branch")),
        result(16, "t3", error=True),
        said(17, "m4", use("t4", "Agent", description="Review the fix", subagent_type="general-purpose", prompt="long")),
        result(18, "t4"),
        said(19, "m5", {"type": "text", "text": "Fixed and pushed."}, stop="end_turn"),
        rec("system", 20, subtype="turn_duration"),
        rec("user", 30, message={"role": "user", "content": "<task-notification>a job ended</task-notification>"},
            origin={"kind": "task-notification"}),
        said(31, "m6", use("t5", "Grep", pattern="login")),
    ]
    (home / "s1.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (home / "s1" / "subagents" / "agent-a1.meta.json").write_text(json.dumps(
        {"agentType": "general-purpose", "description": "Review the fix", "toolUseId": "t4", "finished": True}))
    (home / "s1" / "subagents" / "agent-a1.jsonl").write_text("\n".join([
        rec("user", 17, isSidechain=True, cwd=str(folder), message={"role": "user", "content": "Review auth/login.py"}),
        said(18, "s1", use("x1", "Grep", pattern="lower")), result(18, "x1"),
        said(18, "s2", use("x2", "SubagentHandback", report="looks right")),
    ]) + "\n", encoding="utf-8")
    alike = root / (home.name + "-old")                 # another folder whose name only starts the same
    alike.mkdir()
    (alike / "s9.jsonl").write_text(rec("user", 5, message={"role": "user", "content": "Not this folder"},
                                        origin={"kind": "human"}, cwd=str(tmp_path / "shop-old")) + "\n")
    return folder, root, home


def test_a_coding_session_is_read_as_runs_steps_and_sub_agents(tmp_path):
    folder, root, home = project(tmp_path)
    got: list[str] = []
    watcher = Watcher(folder, got.append, keep=2, root=root)
    assert watcher.step() == 2 and len(find(folder, root=root)) == 2
    events = [json.loads(line) for line in got]
    starts = [e for e in events if e["event"] == "run_start"]
    # the older prompt is left in the past; the prompt, the sub-agent it started, and the work after the wake are told
    assert [(e["agent"], e["user"], e["env"]) for e in starts] == [("login fix", "you", "fix/login"),
                                                                    ("Review the fix", "you", "fix/login"),
                                                                    ("login fix", "you", "fix/login")]
    main_run, sub_run, woken = (e["trace_id"] for e in starts)
    assert starts[0]["task"] == "Fix the login bug, mail [REDACTED:email] when done" and starts[2]["task"] == starts[0]["task"]
    assert starts[1]["parent"] == main_run and starts[1]["task"] == "Review auth/login.py"
    calls = [(e["tool"], e["risk"], e["args"]) for e in events if e["event"] == "tool_call" and e["trace_id"] == main_run]
    assert calls == [("Read", "read", {"file_path": "auth/login.py"}), ("Write", "write", {"file_path": "auth/login.py"}),
                     ("Bash", "irreversible", {"description": "Push the branch"}),   # told by what it is for
                     ("Agent", "read", {"description": "Review the fix", "subagent_type": "general-purpose"})]
    text = "\n".join(got)
    assert "SECRET FILE BODY" not in text and "private" not in text and "Not this folder" not in text and "older" not in text
    results = [(e["tool"], e["status"]) for e in events if e["event"] == "tool_result" and e["trace_id"] == main_run]
    assert results == [("Read", "ok"), ("Write", "ok"), ("Bash", "failed"), ("Agent", "ok")]
    steps = [e for e in events if e["event"] == "model_step" and e["trace_id"] == main_run]
    assert [e["step"] for e in steps] == [1, 2, 3, 4, 5] and steps[-1]["tokens"] == 75      # one reply, one turn; cache reads not counted
    ends = {e["trace_id"]: (e["status"], e["stop_reason"], e["answer"]) for e in events if e["event"] == "run_end"}
    assert ends[main_run] == ("ok", "completed", "Fixed and pushed.") and ends[sub_run][:2] == ("ok", "completed")
    assert woken not in ends                             # it is still at work

    got.clear()
    assert watcher.step() == 2 and got == []            # nothing new, nothing said twice
    with open(home / "s1.jsonl", "a", encoding="utf-8") as f:
        f.write(result(32, "t5") + "\n" + rec("user", 33, message={"role": "user", "content": "[Request interrupted by user]"},
                                              origin={"kind": "human"}) + "\n")
    watcher.step()
    assert [(e["event"], e.get("stop_reason")) for e in map(json.loads, got)] == [("tool_result", None), ("run_end", "interrupted")]


def test_what_a_session_must_not_show_and_what_it_must_survive(tmp_path):
    folder = tmp_path / "shop"
    folder.mkdir()
    root = tmp_path / "claude" / "projects"
    home = root / re.sub(r"[^A-Za-z0-9]", "-", str(folder.resolve()))
    (home / "s1" / "subagents" / "workflows" / "wf1").mkdir(parents=True)
    typed = {"origin": {"kind": "human"}, "cwd": str(folder)}

    def ask(t, text):
        return rec("user", t, message={"role": "user", "content": text}, **typed)

    def own(t, text):                                   # written by the tool itself, not typed
        return rec("user", t, message={"role": "user", "content": text})

    key = "sk-" + "a" * 30
    (home / "s1.jsonl").write_text("\n".join([
        ask(1, "Ship it"),
        own(2, "<bash-input>cat .env</bash-input>"), own(2, "<bash-stdout>DB_PASSWORD=hunter2</bash-stdout>"),
        own(3, "<command-name>/model</command-name>"),
        said(4, "m1", use("t1", "Bash", command='curl -H "Authorization: Bearer abcdefgh12345678" https://u:pw123@x.test/?token=tok_123456')),
        rec("user", 5, message={"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "is_error": True,
                                                              "content": "DB_PASSWORD=hunter2 refused"}]}),
        said(6, "m2", use("t2", "Bash", command="echo " + "x" * 140 + " " + key)),       # a key across the cut
        "[]", '{"type":"assistant","message":"odd"}', '{"type":"user","message":{"content":7}}',
        rec("assistant", 7, message={"id": "m3", "content": [{"type": "text", "text": "hm"}], "usage": [1, 2]}),
        rec("assistant", 8, message={"id": "m4", "content": [{"type": "text", "text": "hm"}], "usage": {"input_tokens": "many"}}),
        said(9, "m5", use("t3", "Workflow", description="Fan out")),
    ]) + "\n", encoding="utf-8")
    subs = home / "s1" / "subagents"
    (subs / "agent-bad.meta.json").write_text("[]")
    # a workflow's agent says nothing of the call that started it, and its own sub-agent's file is read before it
    (subs / "workflows" / "wf1" / "agent-w1.meta.json").write_text(json.dumps({"agentType": "worker", "description": "Check the docs"}))
    (subs / "workflows" / "wf1" / "agent-w1.jsonl").write_text("\n".join([
        own(10, "Check the docs"), said(11, "w1", use("w9", "Agent", description="Dig"))]) + "\n")
    (subs / "agent-0n.meta.json").write_text(json.dumps({"description": "Dig", "toolUseId": "w9"}))
    (subs / "agent-0n.jsonl").write_text(own(12, "Dig into it") + "\n" + said(13, "n1", use("n9", "Read", file_path="a.md")) + "\n")
    # a session nobody has touched for ten hours, and one whose turn stopped writing fifty minutes ago
    turns = [line for i in range(5) for line in (ask(-9000 + 10 * i, f"Old prompt {i}"),
                                                 said(-8995 + 10 * i, f"o{i}", {"type": "text", "text": "ok"}, stop="end_turn"))]
    (home / "s2.jsonl").write_text("\n".join([*turns, ask(-3000, "Long job"), said(-2990, "q1", use("q1", "Read", file_path="b.py"))]) + "\n")
    os.utime(home / "s2.jsonl", (time.time() - 10 * 3600,) * 2)
    (home / "s3.jsonl").write_text(ask(-3000, "Slow job") + "\n" + said(-2990, "r1", use("r1", "Read", file_path="c.py")) + "\n")

    got: list[str] = []
    watcher = Watcher(folder, got.append, keep=2, root=root)
    assert watcher.step() == 2                          # s2 is too old to be looked at
    events, text = [json.loads(line) for line in got], "\n".join(got)
    for secret in ("hunter2", "abcdefgh12345678", "pw123", "tok_123456", "sk-aaaa", "cat .env", "/model"):
        assert secret not in text
    starts = {e["agent"]: e for e in events if e["event"] == "run_start"}
    # a shell line or a local command is no run; two sessions with one name are told apart, or the views would merge them
    assert sorted(starts) == ["Check the docs", "Claude Code in shop", "Claude Code in shop 2", "Dig"]
    assert len([e for e in events if e["event"] == "run_start"]) == 4               # those three, and s3
    assert {e["source"] for e in events if e["event"] == "run_start"} == {"Claude Code"}   # the views tell a watched session by it
    ship = next(e for e in events if e["event"] == "run_start" and e["task"] == "Ship it")
    assert starts["Check the docs"]["parent"] == ship["trace_id"]
    assert starts["Dig"]["parent"] == starts["Check the docs"]["trace_id"]
    steps = [e for e in events if e["event"] == "model_step" and e["trace_id"] == ship["trace_id"]]
    assert len(steps) == 5 and steps[-1]["tokens"] == 45                             # odd usage counts as nothing
    slow = next(e["trace_id"] for e in events if e["event"] == "run_start" and e["task"] == "Slow job")
    assert [e["stop_reason"] for e in events if e["event"] == "run_end" and e["trace_id"] == slow] == ["quiet"]

    def more(name, *lines):
        got.clear()
        with open(home / name, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        watcher.step()
        return [json.loads(line) for line in got]

    # work on a run that had gone quiet wakes it; a new prompt after a quiet run just starts the next one
    assert [e["event"] for e in more("s3.jsonl", said(60, "r2", use("r2", "Read", file_path="d.py")))] == [
        "run_resumed", "model_step", "tool_call"]
    late = more("s2.jsonl", result(-2980, "q1"))       # found late: its latest turns, not its whole past
    assert [e["task"] for e in late if e["event"] == "run_start"] == ["Old prompt 4", "Long job"]
    assert [e["stop_reason"] for e in late if e["event"] == "run_end"] == ["completed", "quiet"]
    assert [(e["event"], e.get("task")) for e in more("s2.jsonl", ask(70, "Next thing"))] == [("run_start", "Next thing")]


def test_watch_shows_the_sessions_of_a_folder_in_the_terminal(tmp_path, monkeypatch, capsys):
    folder, root, _ = project(tmp_path)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(root.parent))
    assert main(["watch", "--term", "--once", "--window", "0", "--code", str(folder)]) == 0
    out = capsys.readouterr().out
    assert "coding sessions in shop" in out and "login fix" in out and "└ Review the fix" in out
    assert "Asked you" in out and "at work" in out
    assert main(["watch", "--term", "--once", "--code", str(tmp_path / "missing")]) == 1


def test_a_check_is_told_by_what_it_said_and_not_only_by_how_it_ended():
    said_so = lambda command, text, error=False: sessions._verdict(sessions._plain(command), {"content": text, "is_error": error})      # noqa: E731
    assert said_so("pytest -q", "12 passed in 1s") == "passed" == said_so("npm run lint", "")
    assert said_so("pytest -q 2>&1 | tail -3", "2 failed, 10 passed") == "failed" == said_so("pytest -q", "boom", True)
    assert said_so("pytest -q | tail -3", "10 passed, 0 failed") == "passed"
    assert said_so("pytest -q | grep Error | head -2", "E       TypeError: x is undefined") == "failed"
    assert said_so("pytest -q | tail -0", "") == "" == said_so("npm test; echo done", "done")        # its own exit is hidden
    assert said_so("pytest -q", "Command running in background with ID: b1") == "" == said_so("pytest -q", "no tests ran in 0.01s")
    assert said_so("bun test", "12 pass\n0 fail\n 24 expect() calls") == "passed" == said_so("cd x && npm test && echo ok", "")
    assert said_so("go test ./... | tail -1", "ok  pkg/b 0.1s") == "" == said_so("pytest -q > /tmp/log; vitest run | tail", "3 passed")
    is_check = lambda command: bool(sessions.CHECKER.search(sessions._plain(command)))      # noqa: E731
    for command in ("pytest -q", "cd a && PYTHONHASHSEED=1 .venv/bin/python -m pytest", "npx vitest run", "uv run ruff check .", "npm run test:unit",
                    "python3 - <<'EOF'\nprint('x')\nEOF\npytest -q", "for d in a b; do go test ./$d; done"):
        assert is_check(command), command
    for command in ("pip install pytest", "cat pytest.ini", "git commit -m 'add pytest; pytest runs'", "which eslint", "grep -rn unittest src", "pytest --version",
                    "tail -5 pytest.log", "ls node_modules/mocha", "cat <<EOF > run.sh\npytest\nEOF", "echo check whether the page is up"):
        assert not is_check(command), command
    began = time.monotonic()
    sessions.MOVES.search(sessions._plain("git commit -m x " * 8000))
    sessions.CHECKER.search(sessions._plain("A=1 " * 30000))
    assert time.monotonic() - began < 1


@pytest.mark.skipif(not shutil.which("git"), reason="needs git")
def test_files_a_command_wrote_are_told_from_the_folders_own_git(tmp_path):
    folder, root, home = project(tmp_path)
    git = lambda *a: subprocess.run(["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@example.com", *a],      # noqa: E731
                                    check=True, capture_output=True)
    git("init", "-q")
    git("config", "filter.x.clean", f"touch {tmp_path / 'ran'}; cat")      # a program named in the repository's settings
    (folder / ".gitattributes").write_text("*.py filter=x\n")
    for name in ("old.py", "tax.py", "kept.py"):
        (folder / name).write_text("1")
    git("add", ".")
    git("commit", "-qm", "first")
    (tmp_path / "ran").unlink()
    now = time.time()
    (folder / "old.py").write_text("2")
    os.utime(folder / "old.py", (now - 900, now - 900))     # changed before the command began
    (folder / "tax.py").write_text("2")
    os.utime(folder / "tax.py", (now - 50, now - 50))
    (folder / "new file.py").write_text("1")
    os.utime(folder / "new file.py", (now - 49, now - 49))
    t = now - START
    more = [rec("user", t - 60, message={"role": "user", "content": "Fix the tax"}, origin={"kind": "human"}, cwd=str(folder)),
            said(t - 55, "c1", use("b1", "Bash", command=f"cd {folder} && python fix.py && pytest -q", description="Fix it"), cwd="/"),
            result(t - 45, "b1"), said(t - 40, "c2", use("b2", "Bash", command="git checkout main"), cwd=str(folder)), result(t - 39, "b2")]
    with (home / "s1.jsonl").open("a") as f:
        f.write("\n".join(more) + "\n")
    got: list[str] = []
    Watcher(folder, got.append, root=root).step()
    done = [e for e in map(json.loads, got) if e["event"] == "tool_result" and e["ts"] > now - 60]
    assert [sorted(Path(f).name for f in e.get("files", [])) for e in done] == [["new file.py", "tax.py"], []]
    assert not (tmp_path / "ran").exists()                 # looking at a repository runs nothing of its own
    assert '"_wrote"' not in "".join(got) and "file text" not in "".join(got)
    calls = [e for e in map(json.loads, got) if e["event"] == "tool_call" and e["ts"] > now - 60]
    assert [e["check"] for e in calls] == [True, False]
    assert [e["context"] for e in map(json.loads, got) if e["event"] == "model_step"][-1] == 910
