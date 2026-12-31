"""Coding agents at work in a folder, read from the session files their tool already writes.

    safe-agent-harness watch --code [folder]

This answers "where are my agents and what is each one doing" for a coding tool, with
nothing to set up: no hook, no wrapper, no key. Each prompt you typed is a run whose task
is that prompt. Each file read, edit, search and command is a step. A sub-agent is a run
of its own under the run that started it.

Only Claude Code is read here, because its session files are the only ones this was
checked against. The files stay where they are: nothing is copied, saved or sent. What is
shown is the prompt, and for each step the file, pattern, address or command it names, with
known shapes of secret masked and then trimmed. File contents, the model's thinking and
what a tool printed are never kept, not even for a step that failed. What a test command
printed is looked at once, for whether it says it passed. Masking is a guess from the shape
of the text: it lowers the chance a secret is drawn, it does not remove it.

A file changed by a shell command is not named in the session. Git is asked for the
names of the repository's files, and those written while the command ran are told as changed.

What the files do not say is not shown: a permission prompt that is open looks like a step
still running unless `safe-agent-harness alerts on` was run (see alerts.py), and money is not
known for a subscription, so it is shown as 0.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import stat
import subprocess
import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from .alerts import ASKS, asked
from .checks import REFUSED, _text, checks, doubtful, judged, last_words, outward, paths_removed, test_like, told
from .guards import redact
from .proof import CODE_FILE, LEFTOVERS, TEST_FILE, TEST_SETTINGS, TestsSoFar, test_changes

READS = {"Read", "Grep", "Glob", "WebFetch", "WebSearch", "ToolSearch", "TaskGet", "TaskList", "TaskOutput",
         "ListMcpResourcesTool", "ReadMcpResourceTool", "Skill", "Agent", "Task", "AskUserQuestion"}
KEPT = ("file_path", "path", "notebook_path", "pattern", "glob", "command", "description", "subagent_type", "url",
        "query", "skill")           # the arguments that say where an agent is; file contents are left out
GIT = r"\bgit(?:\s+(?:-[cC]|--git-dir|--work-tree|--namespace)\s+\S+|\s+--?[\w-]+(?:=\S+)?)*\s+"       # with the options that may stand before its command
# Git itself writes files for these: they are not the agent's changes.
MOVES = re.compile(GIT + r"(switch(?!\s+-[cC]\s+[^\s;&|]+(?:\s+(?:-q|--quiet|-t|--(?:no-)?track))*\s*(?:$|[;&|\n]|\d?>))|checkout(?!\s+-[bB]\s+[^\s;&|]+(?:\s+(?:-q|--quiet|-t|--(?:no-)?track))*\s*(?:$|[;&|\n]|\d?>))|pull|merge|rebase|stash|clone|worktree|reset|restore|cherry-pick)\b(?!-)")
UNDOES = re.compile(GIT + r"(?:stash(?!\s+(?:list|show|drop|clear|create|store|branch)\b)|restore\b(?!\s+--staged)|checkout\s+(?!-[bB]\b)(?:\S+\s+)?(?:--|\.|[\w./-]*\.[a-z]\w{0,5})|reset\s+--hard|pull|merge|rebase|cherry-pick|revert|am"
                    r"|apply(?!\s+--(?:check|stat)))(?=\s|$)|(?:^|[;&|\n])\s*patch\s+-p\d")
SWITCHES = re.compile(GIT + r"(?:switch\s+|checkout\s+(?!\.|[\w./-]*\.[a-z]\w{0,5}(?:\s|$)))(?!(?:[^\n;&|]{0,200}\s)?(?:-[bBcC]\b|--(?:force-)?create\b|--(?:\s|$)))")       # to a branch that was there
# What takes edits away and what brings them back.
STEPS = re.compile(GIT + r"(?:(?P<commit>commit\b)|(?P<pop>stash\s+(?:pop|apply)\b)|(?P<stash>stash(?!\s+(?:list|show|drop|clear|create|store|branch)\b))|(?P<merge>(?:merge|pull|rebase|cherry-pick|am)\b(?!-)))"
                   r"|(?P<switch>" + SWITCHES.pattern + ")")
# Where source stands, and a folder that is made again, not written: deleting that one changes nothing that was tested.
# Known by its name. Of any other folder, git is asked whether it ever kept it.
SOURCE = re.compile(r"(?:^|/)(?:src|lib|libs|apps?|packages|pkg|internal|cmd|crates|modules|components|pages|routes|api|server|client|backend|frontend|migrations|tests?|specs?|__tests__)(?:/|$)", re.IGNORECASE)
BUILT = re.compile(r"\$|(?:^|/)(?:\.(?!\.?(?:/|$))[^/]*|node_modules|dist|build|builds|out|output|target|bin|obj|coverage|htmlcov|reports?|test-results|playwright-report|storybook-static|__pycache__|cache|tmp|temp|logs?|venv|env|Pods|DerivedData|[^/]*\.egg-info)(?:/|$)", re.IGNORECASE)
QUIET = 30 * 60                     # a turn with no new line for this long is told as gone quiet
ENDS = ("end_turn", "stop_sequence", "refusal")     # a reply that stops for one of these, with words, ends its turn
# What a command line or a prompt may carry that `redact` does not know: a header, a named value, a password in an address.
SECRET = re.compile(r"\bauthorization\s*[:=]\s*(?:\w+\s+)?\S+"
                    r"|\b(?:bearer|basic)\s+[\w.~+/=-]{8,}"
                    r"|(?<![\w-])[\w-]*(?:token|secret|passw(?:or)?d|pwd|api[_-]?key|access[_-]?key|credential|_pass(?=[\"']?\s*[=:]))[\w-]*[\"']?\s*[=:]\s*(?:\"[^\"]*\"|'[^']*'|\S+)"
                    r"|(?:-u|--user)[ =](?:\"[^\":]+:[^\"]+\"|'[^':]+:[^']+'|(?!\d{1,5}:\d{1,5}(?:[\s;&|)`\"']|$))[^\s:\"']+:[^\s\"']+)"
                    r"|\bcookie\s*:\s*(?:(?:[^\"'\s=;]+;\s*)*[^\"'\s=;]+=(?:\"[^\"]*\"|[^\"'\s]*)\s*)+"
                    r"|\bpass(?:word|phrase|code)\s*(?:is|are|to|->|=>|:)\s+(?=\S*[\d!@#$%^&*])\S{6,}"
                    r"|(?<=[?&])(?:sig|signature|code|sas|key|auth)=[^\s&\"']+|\bhttps://(?:hooks\.slack\.com/services|discord(?:app)?\.com/api/webhooks)/[^\s\"']+"
                    r"|(?<![\w-])[\w-]*key[\w-]*=\S+"
                    r"|\b(?:mysql\w*|mariadb[\w-]*)\b[^|;&]{0,200}?\s(?-i:-p)(?!\d+:\d+(?:\s|$))[^\s-]\S*|\bdocker\s+login\b[^|;&]{0,200}?\s-p[ =]?\S+"
                    r"|\bredis-cli\b[^|;&]{0,200}?\s(?-i:-a)\s+(?:\"[^\"]*\"|'[^']*'|\\.|\S)(?:\"[^\";&|]*\"|'[^';&|]*'|\\.|\S)*|\bsshpass\s+-p\s*(?:\"[^\"]*\"|'[^']*'|\\.|\S)(?:\"[^\";&|]*\"|'[^';&|]*'|\\.|\S)*|\bbot\d{6,}:[\w-]{30,}"
                    r"|\baws\b[^|;&]{0,80}?\sconfigure\s+set\s+(?:--[^\s=]+(?:=\S+|\s+(?!-)\S+)?\s+){0,9}?(?!-)\S*(?:secret|token|key)\S*\s+\S+"
                    r"|--?(?:password|token|secret|key)\s+\S+"
                    r"|(?<=://)[^/\s:@]+:[^/\s@]+(?=@)", re.IGNORECASE)


def _git_did(command: str, said: str) -> str:
    """The command without what git said it had nothing to do for."""
    line = _plain(command)
    if "No local changes" in said:
        line = re.sub(GIT + r"stash\b(?!\s+(?:pop|apply))", "", line)
    # not "Your branch is up to date with", which a stash says too
    if len(re.findall(r"Already up.to.date|Current branch \S+ is up to date", said)) >= len(re.findall(GIT + r"(?:pull|merge|rebase)\b(?!-)", line)):
        line = re.sub(GIT + r"(?:pull|merge|rebase)\b(?!-)", "", line)
    return line


def _clean(text: Any, limit: int) -> str:
    """Masked first and cut after, so a secret that straddles the cut is not left half shown."""
    return redact(SECRET.sub("[REDACTED:secret]", " ".join(str(text).split())))[0][:limit]


def _when(stamp: Any, fallback: float) -> float:
    try:
        return datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return fallback or time.time()


def _plain(command: str) -> str:
    """A command line without what it only carries: the body of a here-document and anything in quotes."""
    lines, end = [], ""
    for line in command.split("\n"):
        if end:
            end = "" if line.strip() == end else end
            continue
        lines.append(line)
        here = re.search(r"<<-?\s*[\"']?(\w+)", line)
        end = here.group(1) if here else ""
    return re.sub(r"\"[^\"]*\"|'[^']*'", "''", "\n".join(lines))[:4000]


def _kept(path: str, wait: float) -> bool:
    """Whether git ever kept this folder, which is gone now: it was source then, not something that is made again. `rev-list` runs no program of the repository's."""
    there = os.path.dirname(path)
    while not os.path.isdir(there) and there != os.path.dirname(there):
        there = os.path.dirname(there)
    try:
        return bool(subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", there, "rev-list", "-1", "HEAD", "--", ":(literal)" + os.path.relpath(path, there)], capture_output=True, timeout=max(.01, wait),
                                   check=False, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1"}).stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def _written(folder: str, tops: dict[str, str], wait: float = 2.0) -> list[tuple[str, float]]:
    """The files of the repository a folder is in, with the time each was last written.

    Only the list of names is asked of git. `status` and `log` would run programs named in the repository's own settings."""
    def git(*args: str) -> str:
        return subprocess.run(["git", "-c", "core.fsmonitor=false", *args], capture_output=True, encoding="utf-8", errors="replace",
                              timeout=max(.01, until - time.monotonic()), check=False, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"}).stdout
    found, until = [], time.monotonic() + wait
    try:
        if folder not in tops:
            tops[folder] = git("-C", folder, "rev-parse", "--show-toplevel").strip()
        names = git("-C", tops[folder], "ls-files", "-z", "-co", "--exclude-standard").split("\0") if tops[folder] else []
        # shortcut: a repository of more than 50,000 files is not looked through. Ask the system for changes when one needs it.
        for name in names if len(names) <= 50_000 else ():
            try:
                about = os.stat(os.path.join(tops[folder], name))
                if not stat.S_ISDIR(about.st_mode):     # another repository inside this one is told as one name
                    found.append((os.path.join(tops[folder], name), about.st_mtime))
            except OSError:
                pass                # listed and deleted since
    except (OSError, ValueError, subprocess.SubprocessError):
        pass                        # no git, no folder, or too slow: the command is shown without its files
    return found


def _prompt(content: Any) -> str:
    """The words a person typed, from a message's content."""
    if isinstance(content, list):
        content = " ".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    text = str(content or "")
    command = re.search(r"<command-name>(.*?)</command-name>", text, re.DOTALL)
    if command:                     # a slash command: its name and what followed it
        args = re.search(r"<command-args>(.*?)</command-args>", text, re.DOTALL)
        text = command.group(1) + " " + (args.group(1) if args else "")
    return re.sub(r"</?pasted_content\b[^<>]*>", " ", text).strip()      # the tool's own mark around pasted words


class Session:
    """One session file, turned into the harness's events line by line."""

    def __init__(self, path: Path, owners: dict[str, str], agent: str = "", tool_use: str = "",
                 boss: Session | None = None) -> None:
        self.path, self.owners = path, owners       # owners: a tool call's id -> the run it was made in
        self.agent, self.tool_use = agent, tool_use  # set for a sub-agent: its name, and the call that started it
        self.boss = boss            # a sub-agent's session
        self.sub = boss is not None
        self.offset = 0             # how far the file is read
        self.fresh = True           # nothing of it is given yet: the past is cut to its latest turns
        self.run = ""               # the run that is open, if any
        self.runs = 0
        self.starts: list[tuple[float, str]] = []   # when each run began
        self._origins = False       # this file says who wrote each message
        self.cwd = ""
        self.last = 0.0             # the time of the newest line
        self.quiet = False
        self.finished = False       # a sub-agent's own file says when it is done
        self._names: dict[str, str] = {}
        self.calls: dict[str, tuple[str, float, dict]] = {}     # a call with no answer yet: its tool, when, what it names
        self._before = ""           # the run whose turn was over last
        self.asking = ""            # the tool it has asked permission for
        self.asked = 0.0            # and when
        self.refused = False        # its answer says that a person or a rule said no
        self.answered: dict[str, float] = {}        # when each tool last gave an answer
        self._shell: dict[str, tuple[str, str, str, float]] = {}    # an open command: its text, where it was given, where it ran, when it began
        self._edits: dict[str, dict] = {}       # an open edit of a test file: what it was asked to do
        self._seen: set[str] = set()
        self._t0 = self._steps = self._tokens = 0
        self._branch = self._said = self._task = self._model = ""

    def _event(self, kind: str, ts: float, **fields: Any) -> dict:
        return {"ts": ts, "trace_id": self.run, "event": kind, **fields}

    def _end(self, ts: float, status: str = "ok", stop: str = "completed") -> list[dict]:
        if not self.run:
            return []
        out = [] if self.quiet else [               # a run that went quiet is already told as ended
            self._event("run_end", ts, status=status, stop_reason=stop, steps=self._steps, tokens=self._tokens,
                        dollars=0.0, unresolved=[], fallbacks=[], answer=self._said if status == "ok" else "")]
        self._before = self.run
        self.run, self.quiet, self.asking, self.calls = "", False, "", {}
        return out

    def _wake(self, ts: float) -> list[dict]:
        """Work on a run that had gone quiet, or whose turn was over: it is at work again."""
        if not self.quiet and (self.run or not self._before):
            return []
        self.run, self.quiet = self.run or self._before, False
        return [self._event("run_resumed", ts, agent=self.agent, task=self._task, steps=self._steps)]

    def at(self, ts: float) -> str:
        """The run that was the latest to begin at that time."""
        return next((run for began, run in reversed(self.starts) if began <= ts), "")

    def permission(self, when: float, tool: str) -> list[dict]:
        """What it last asked permission for, told once, and told as over when that call has its answer. The files do
        not say when a prompt is answered: a call that was allowed and runs for long counts as open until it is done."""
        if not self.run:
            return []
        calls = [c for c in self.calls.values() if c[1] <= when + 2 and (c[0] == tool if tool else c[0] not in {*ASKS, "Agent", "Task"})]
        coming = bool(tool) and self.last <= when and when - self.answered.get(tool, 0.0) > 2    # the call is not in the file yet
        out: list[dict] = []
        if self.asking and (when != self.asked or not (calls or coming)):
            out = [self._event("approval_denied" if self.refused else "approval_granted", self.last, tool=self.asking, permission=True)]
            self.asking = ""
        if when != self.asked:
            self.asked, self.refused = when, False
            if calls or coming:
                self.asking = tool or calls[0][0]
                # Which one of several is not known, so none of them is named.
                out.append(self._event("approval_requested", when, tool=self.asking, args=calls[0][2] if len(calls) == 1 else {}, permission=True))
        return out

    def gone_quiet(self, now: float) -> list[dict]:
        """A turn left open with no new line for a long time: said so, not left as working."""
        if not self.run or self.quiet or now - self.last < (8 * 3600 if self.asking else QUIET):      # a prompt waits for as long as you are away
            return []
        self.quiet = True
        return [self._event("degraded", self.last, reason=f"no new line in the session for {QUIET // 60} minutes"),
                self._event("run_end", self.last, status="degraded", stop_reason="quiet", steps=self._steps,
                            tokens=self._tokens, dollars=0.0, unresolved=[], fallbacks=[], answer="")]

    def feed(self, line: str) -> list[dict]:
        if not any(mark in line for mark in ('"type":"user"', '"type":"assistant"', 'Name"', "aiTitle", "turn_duration")):
            return []               # most lines are the tool's own bookkeeping
        try:
            e = json.loads(line)
        except ValueError:
            return []
        if not isinstance(e, dict):
            return []
        kind = e.get("type")
        if kind in ("agent-name", "ai-title"):
            if not self.sub:                        # the session's own title is its agent's name
                self.agent = _clean(e.get("agentName") or e.get("aiTitle") or "", 40) or self.agent
            return []
        if kind == "system" and e.get("subtype") == "turn_duration":    # the tool's own mark that a turn is over
            return self._end(_when(e.get("timestamp"), self.last))
        message = e.get("message")
        if kind not in ("user", "assistant") or not isinstance(message, dict) or e.get("isCompactSummary"):
            return []
        ts = self.last = _when(e.get("timestamp"), self.last)
        self.cwd = self.cwd or str(e.get("cwd") or "")
        self._branch = _clean(e.get("gitBranch") or self._branch, 60)
        out: list[dict] = []
        content = message.get("content")
        if kind == "user":
            results = [b for b in content if isinstance(b, dict) and b.get("type") == "tool_result"] \
                if isinstance(content, list) else []
            for b in results:
                name = self._names.pop(str(b.get("tool_use_id")), "")
                self.calls.pop(str(b.get("tool_use_id")), None)
                self.answered[name] = ts
                if name == self.asking:
                    self.refused = bool(b.get("is_error")) and bool(REFUSED.match(_prompt(b.get("content"))))
                if name and self.run:               # that it failed is kept; what it printed is not
                    out += self._wake(ts)
                    done = self._event("tool_result", ts, tool=name, call_id=str(b.get("tool_use_id")), result="",
                                       status="failed" if b.get("is_error") else "ok")
                    command, given, where, began = self._shell.pop(str(b.get("tool_use_id")), ("", "", "", 0.0))
                    record = e.get("toolUseResult") if len(results) == 1 and isinstance(e.get("toolUseResult"), dict) else {}   # it is for the one call
                    found = checks(command, given)
                    if found:
                        rows = judged(found, b, bool(record.get("backgroundTaskId") or record.get("interrupted")))
                        done["check"], done["checks"] = told(rows), [{**c, "folder": _clean(c["folder"], 200), "only": _clean(c["only"], 120)} for c in rows]
                    elif command and doubtful(b, command):
                        done["doubt"] = True
                    elif command and not b.get("is_error") and test_like(command):
                        done["test_like"] = True
                    did = _git_did(command, _prompt(b.get("content")))
                    moves = bool(MOVES.search(did))
                    ran = not b.get("is_error") or not REFUSED.match(_prompt(b.get("content"))) and "No such file" not in _prompt(b.get("content"))
                    if b.get("is_error") or moves:              # what was edited is not known, or is git's doing; what was deleted is
                        done["tests"] = [{**c, "file": _clean(c["file"], 160), "gone": [_clean(n, 60) for n in c["gone"]]} for c in test_changes(None, "", None, command)] \
                            if ran else []
                    else:
                        done["tests"] = [{**c, "file": _clean(c["file"], 160), "gone": [_clean(n, 60) for n in c["gone"]], "new": [_clean(n, 60) for n in c["new"]]}
                                         for c in test_changes(record, name, self._edits.get(str(b.get("tool_use_id"))), command)]
                    self._edits.pop(str(b.get("tool_use_id")), None)
                    diff = record.get("bashEditDiff")
                    names = [n for k in ("changedFiles", "deletedFiles") for n in (diff.get(k) if isinstance(diff.get(k), list) else ())] if isinstance(diff, dict) else []
                    if names:       # the tool's own record of what the command changed
                        if moves:
                            done["moved"] = True                # git's doing: not the agent's work, but not what was checked either
                        else:
                            done["files"] = [_clean(os.path.join(where, str(n)), 160) for n in names[:200]
                                             if not os.path.isdir(os.path.join(where, str(n)))]      # a repository inside this one is told as one name
                    elif command and not isinstance(diff, dict) and not b.get("is_error") and UNDOES.search(did):
                        done["moved"] = True                    # no record, but this puts other files in place
                    elif command and not moves:
                        done["_wrote"] = (where, began)         # for the watcher, which may ask git
                        folders = re.search(r"\brm\s+(?:-\S+\s+)*-\w*[rR]", did)
                        away = [n for n in map(os.path.expanduser, paths_removed(command)) if (CODE_FILE.fullmatch(re.sub(r"[^\w./$`\\-]", "x", n))
                                     or folders and "." not in n.rstrip("/").rsplit("/", 1)[-1] and not BUILT.search(n.removeprefix(where + "/")))
                                and not (b.get("is_error") and (os.path.lexists(os.path.join(where, n)) or glob.glob(os.path.join(glob.escape(where), n))))]    # it failed before it came to that
                        gone = [_clean(os.path.normpath(os.path.join(where, n)), 160) for n in away if CODE_FILE.fullmatch(re.sub(r"[^\w./$`\\-]", "x", n)) or SOURCE.search(n.removeprefix(where + "/"))]
                        if len(gone) < len(away) and ran:
                            done["_gone"] = [os.path.normpath(os.path.join(where, n)) for n in away[:20]]
                        if not gone and re.search(GIT + r"rm(?=\s)(?![^;&|\n]*\s(?:-\w*n\w*|--dry-run|--cached)(?![\w-]))", did):      # it says what it deleted, from the top of the repository
                            gone = [_clean(os.path.join(where, n), 160) for n in re.findall(r"^rm '(.+)'$", _text(b), re.MULTILINE)]
                        if gone and ran:                        # git lists only what is still there
                            done["files"] = gone[:200]
                    if command and not isinstance(diff, dict) and not b.get("is_error"):
                        done["switched"] = len(SWITCHES.findall(_plain(command)))
                        done["git"] = [m.lastgroup for m in STEPS.finditer(did)][:50]
                        # shortcut: the folder it ran in stands for the repository, and is known by the first cd or -C. Edits outside it are not followed.
                        if done["git"]:
                            to = re.match(r"\s*cd\s+([^\s;&|]+)", command) or re.search(r"\bgit\s+-C\s+([^\s;&|]+)", command)
                            done["git_in"] = _clean(os.path.normpath(os.path.join(where, os.path.expanduser(to[1].strip("'\"")) if to else "")), 200)
                    if found and last_words(command):
                        done["early"] = True                    # what it changed, it changed before it checked
                    out.append(done)
            text = _prompt(content)
            # Who wrote it. A file that says so is believed. An older one does not, so the words decide: what
            # the tool itself writes there (a shell line and its output, a notice, a reminder) starts with a tag.
            origin = e.get("origin")
            self._origins = self._origins or isinstance(origin, dict)
            typed = origin.get("kind") == "human" if isinstance(origin, dict) else not self._origins and (
                text.startswith("<command-") or not text.startswith(("<", "Caveat:")))
            if results or e.get("isMeta") or not text:
                return out
            if text.startswith("[Request interrupted"):
                return out + self._end(ts, "degraded", "interrupted")
            if not (typed or (self.sub and not self.runs)):     # a sub-agent's first message is its task
                return out
            out += self._end(ts)                    # the turn before is over: a new one starts
            return out + self._start(ts, str(e.get("uuid") or ts), _clean(text, 200))
        if not isinstance(content, list):
            return out
        usage = message.get("usage") if isinstance(message.get("usage"), dict) else {}
        mid = str(message.get("id") or e.get("uuid"))
        if not self.run and mid in self._seen:      # the rest of a reply whose turn is already told as over
            return out
        # Work with no new prompt: a background task finished and the agent took it up again. It is the same task,
        # so what it changed before and what it checks now belong on one card.
        out += self._wake(ts)
        if not self.run:
            out += self._start(ts, mid, "Work continued with no new prompt")
        for b in content:
            if not isinstance(b, dict) or b.get("type") not in ("text", "tool_use"):
                continue            # thinking is not a step
            if mid not in self._seen:               # one reply is stored as several lines: it is one turn
                self._seen.add(mid)
                self._steps += 1
                self._tokens += sum(v for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens")
                                    if isinstance(v := usage.get(k), int))
                model = _clean(message.get("model") or "", 60)
                self._model = self._model if model.startswith("<") else model    # "<synthetic>": a notice the tool wrote itself
                out.append(self._event("model_step", ts, model=self._model, step=self._steps,
                                       tokens=self._tokens, dollars=0.0, seconds=round(ts - self._t0, 2),
                                       context=sum(v for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
                                                   if isinstance(v := usage.get(k), int)),      # how full its window is
                                       tool_calls=[_clean(b.get("name"), 60)] if b.get("type") == "tool_use" else []))
            if b.get("type") == "text":
                self._said = _clean(b.get("text"), 500)
                continue
            name, args = _clean(b.get("name") or "tool", 60), b.get("input") if isinstance(b.get("input"), dict) else {}
            self._names[str(b.get("id"))] = name
            self.owners[str(b.get("id"))] = self.run
            risk = "read" if name in READS else "irreversible" if outward(str(args.get("command") or "")) else "write"
            shown = {k: _clean(args[k], 160) for k in KEPT if args.get(k)}
            if "description" in shown:              # a command that says what it is for is told by that, not by its text
                shown.pop("command", None)
            self.calls[str(b.get("id"))] = (name, ts, shown)
            call = self._event("tool_call", ts, tool=name, call_id=str(b.get("id")), risk=risk, step=self._steps, args=shown, check=False)
            if name in ("Edit", "MultiEdit", "Write") and re.search(f"{TEST_FILE.pattern}|{TEST_SETTINGS.pattern}", str(args.get("file_path"))):
                self._edits[str(b.get("id"))] = args
            command = args.get("command")
            if name == "Bash" and isinstance(command, str):
                into = re.match(r"\s*cd\s+(\"[^\"]+\"|'[^']+'|[^\s;&|]+)", command)
                here = str(e.get("cwd") or self.cwd)
                call["check"] = bool(checks(command))
                self._shell[str(b.get("id"))] = (command, here, os.path.join(here, os.path.expanduser(into.group(1).strip("\"'"))) if into else here, ts)
            out.append(call)
        if e.get("isApiErrorMessage"):          # the coding tool's own notice, such as a usage limit: the turn died
            return out + self._end(ts, "degraded", "error")
        if message.get("stop_reason") in ENDS and any(isinstance(b, dict) and b.get("type") == "text" for b in content):
            out += self._end(ts)
        return out

    def _start(self, ts: float, key: str, task: str) -> list[dict]:
        self.runs += 1
        self.run = hashlib.sha1(f"{self.path}:{key}".encode()).hexdigest()[:12]
        self._t0, self._steps, self._tokens, self._said, self._task = ts, 0, 0, "", task
        self._seen.clear()
        self.starts.append((ts, self.run))
        where = _clean(Path(self.cwd).name, 40) if self.cwd else ""
        return [self._event("run_start", ts, agent=self.agent or ("Claude Code in " + where if where else "Claude Code"),
                            user="you", source="Claude Code", task=task, cwd=_clean(self.cwd, 200),
                            env=self._branch or (self.boss._branch if self.boss else "") or "local",   # a sub-agent works on its session's branch
                             parent=None, tools=[],  # the watcher
                            max_steps=None, max_tokens=None, max_seconds=None, max_dollars=None)]   # finds the parent


def home() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"


def find(folder: str | Path = ".", hours: float = 8.0, root: Path | None = None) -> list[Path]:
    """Session files of the folder, and of anything under it such as a worktree, used in the last `hours`."""
    slug = re.sub(r"[^A-Za-z0-9]", "-", str(Path(folder).resolve()))
    since = time.time() - hours * 3600
    try:
        dirs = [d for d in (root or home()).iterdir() if d.name == slug or d.name.startswith(slug + "-")]
        files = [f for d in dirs for f in d.glob("*.jsonl") if f.stat().st_mtime >= since]
    except OSError:
        return []
    return sorted(files, key=lambda f: f.stat().st_mtime)


class Watcher:
    """Follows the sessions of one folder and gives their events to `sink`, one JSON line each.

    Of a session met for the first time only the latest `keep` turns are given, with the
    sub-agents those turns started. After that, what is new. In each step git may take `wait` seconds in all to say
    which files a command changed: a view that must go on gives less.
    """

    def __init__(self, folder: str | Path, sink: Callable[[str], None], hours: float = 8.0, keep: int = 3,
                 root: Path | None = None, wait: float = 30.0) -> None:
        self.folder, self.sink, self.hours, self.keep, self.root, self.wait = Path(folder).resolve(), sink, hours, keep, root, wait
        self.owners: dict[str, str] = {}
        self.open: dict[Path, Session] = {}     # a session is always in here before its sub-agents
        self.skip: set[Path] = set()            # sessions of a folder whose name only looks alike
        self.told: set[str] = set()             # the runs the sink was given the start of
        self.tops: dict[str, str] = {}          # the repository each folder is in
        self.tests: dict[str, TestsSoFar] = {}  # what each task has done to the tests; its helpers share the lead's
        self.named: dict[str, Session] = {}     # two sessions never share a name: the views keep one agent for each name

    @staticmethod
    def _read(session: Session) -> list[dict]:
        events: list[dict] = []
        try:
            with open(session.path, "rb") as f:     # line by line: a session file can be hundreds of megabytes
                f.seek(session.offset)
                for raw in f:
                    if not raw.endswith(b"\n"):
                        break                       # a line still being written: read it next time
                    session.offset += len(raw)
                    try:
                        events += session.feed(raw.decode("utf-8", "replace"))
                    except Exception:               # noqa: BLE001, S112 - another tool's file: one odd record must not end the watch
                        continue
        except OSError:
            pass
        return events

    @staticmethod
    def _subagents(path: Path) -> list[tuple[Path, str, str, bool]]:
        found = []
        for meta in sorted((path.parent / path.stem / "subagents").rglob("*.meta.json")):   # workflows keep theirs deeper
            try:
                data = json.loads(meta.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(data, dict):
                continue
            name = _clean(data.get("description") or data.get("agentType") or "sub-agent", 40)
            target = meta.with_name(meta.name[:-len(".meta.json")] + ".jsonl")
            found.append((target, name, str(data.get("toolUseId") or ""), bool(data.get("finished"))))
        return found

    def step(self) -> int:
        """Read what is new and give it to the sink. Returns how many sessions the folder has."""
        files = find(self.folder, self.hours, self.root)
        for path in files:
            if path not in self.open and path not in self.skip:
                self.open[path] = Session(path, self.owners)
            boss = self.open.get(path)
            for target, name, tool_use, finished in self._subagents(path) if boss else ():
                if target not in self.open:
                    self.open[target] = Session(target, self.owners, name, tool_use, boss)
                self.open[target].finished = finished
        events: list[tuple[dict, Session]] = []
        prompts = asked()
        for path, session in list(self.open.items()):
            if path not in self.open:               # the sub-agent of a session that was just left out
                continue
            new = self._read(session)
            if not session.sub and session.cwd and self.folder not in [Path(session.cwd), *Path(session.cwd).parents]:
                self.skip.add(path)
                self.open = {p: s for p, s in self.open.items() if s is not session and s.boss is not session}
                continue
            if session.sub and session.finished:    # it handed its work back
                new += session._end(session.last)
            who = (str(session.boss.path), session.path.stem.removeprefix("agent-")) if session.boss else (str(path), "")
            if who in prompts:
                new += session.permission(*prompts[who])
            new += session.gone_quiet(time.time())
            if session.fresh and not session.sub:   # the past is long: keep the latest turns of each session
                starts = [e["trace_id"] for e in new if e["event"] == "run_start"][-self.keep:]
                new = [e for e in new if e["trace_id"] in starts]
                for e in new:                       # under the title the session has now
                    if e["event"] == "run_start" and session.agent:
                        e["agent"] = session.agent
            session.fresh = session.fresh and not session.offset
            events += [(e, session) for e in new]
        disk: dict[str, list[tuple[str, float]]] = {}       # git is asked once for each repository, not for each command
        until = time.monotonic() + self.wait                # and no longer than this: a view goes on without
        for event, session in sorted(events, key=lambda pair: pair[0]["ts"]):
            where, began = event.pop("_wrote", ("", 0.0))
            for name in event.pop("_gone", ()):
                if (left := until - time.monotonic()) > 0 and _clean(name, 160) not in event.get("files", ()) and _kept(name, left):
                    event["files"] = [*event.get("files", ()), _clean(name, 160)]
            if where and event["trace_id"] in self.told:
                top = self.tops.get(where, where)
                if top not in disk and (left := until - time.monotonic()) > 0:
                    listed = _written(where, self.tops, left)       # which also learns the repository
                    top = self.tops.get(where, where)
                    disk[top] = listed
                # shortcut: two commands at work at once in one folder both name its files. Tell them apart when who changed
                # a file is shown as a fact; the pictures show it for the file.
                wrote = [name for name, at in disk.get(top, ()) if began - 1 <= at <= event["ts"] + 1][:200]
                if wrote:
                    event["files"] = list(dict.fromkeys([*event.get("files", ()), *(_clean(name, 160) for name in wrote)]))
                    told = {c["file"] for c in event.get("tests", ())}
                    event["tests"] = [*event.get("tests", ()), *({"file": n, "gone": [], "new": [], "skips": 0, "asserts": 0, "settings": 0, "unseen": 1}
                                                                 for n in event["files"] if TEST_FILE.search(n) and not LEFTOVERS.search(n) and n not in told)]
            if event["event"] in ("run_start", "run_resumed") and event["agent"]:   # a session not yet named keeps the name it has
                name, n = event["agent"], 1
                while self.named.setdefault(event["agent"], session) is not session:
                    n += 1
                    event["agent"] = f"{name} {n}"
            if event["event"] == "run_start":
                if session.sub:     # under the run that called it, or the turn its session was in; without one, not shown
                    event["parent"] = self.owners.get(session.tool_use) or session.boss.at(event["ts"])
                    if event["parent"] not in self.told:
                        continue
                self.told.add(event["trace_id"])
                self.tests[event["trace_id"]] = self.tests.get(event["parent"]) or TestsSoFar()
            if event["trace_id"] in self.told:
                so_far = self.tests[event["trace_id"]]
                so_far.add(event)
                if event.get("check") == "passed" and any(c["tests"] for c in event["checks"]):     # a pass that says less than it seems
                    note = "only part of the tests ran" if all(c["part"] for c in event["checks"] if c["tests"]) else \
                        "the tests themselves were changed" if so_far.weaker() else ""
                    if note:
                        event["note"] = note
            if event["trace_id"] in self.told:      # a run whose start was left in the past stays there
                self.sink(json.dumps(event))
        return len(files)

    def follow(self, stop: threading.Event, every: float = 0.7) -> None:
        while not stop.is_set():
            self.step()
            stop.wait(every)
