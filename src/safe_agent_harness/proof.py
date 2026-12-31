"""The proof card of a task: what was asked, what changed, and which checks were seen to pass.

It is counted from the events of the task and its helpers, by rules and not by a model, so the same
events always give the same card. It says what was seen to run. It does not say that the code is right.
"""
from __future__ import annotations

import math
import re
import shlex
from collections import Counter
from collections.abc import Iterable
from typing import Any

from .checks import NEEDS, CHECK_TOOL, SCRIPTS, checks as in_command, edited, paths_removed, said

TEST_FILE = re.compile(r"(?:^|/)(?:tests?|__tests__|specs?)/|(?:^|/)test_[^/]*$|[._-](?:test|spec)s?\.\w+$|[a-z]Tests?\.(?:java|kt|cs|swift)$")
TEST_SETTINGS = re.compile(r"(?:^|/)(?:pyproject\.toml|pytest\.ini|setup\.cfg|tox\.ini|conftest\.py|package\.json|[Mm]akefile|[Jj]ustfile|noxfile\.py|(?:jest|vitest|playwright)\.config\.\w+)$")
NARROWS = re.compile(r"--ignore|--deselect|collect_ignore|testPathIgnore|testIgnore|\baddopts\b|norecursedirs|\btestpaths\b|collection_modifyitems")
# The line that starts the tests: a script in package.json, or a runner in a Makefile.
SCRIPT = re.compile(r"\s*\"(?:[\w-]+:)?test(?:[:-][\w:-]+)?\"\s*:\s*\"")
RUNNER = re.compile(r"\b(?:pytest|unittest|vitest|jest|mocha|rspec|phpunit|(?:go|cargo|npm|pnpm|yarn|bun|dotnet|mvn|gradlew?)\s+(?:run\s+)?test)\b")
LEFTOVERS = re.compile(r"(?:^|/)(?:__pycache__|\.pytest_cache|node_modules)(?:/|$)|\.pyc$|^/(?:private/)?(?:tmp|var/folders)/")
# The line a test begins with. Java, C# and Rust name it on the next line, so there only the mark is counted.
CASE = re.compile(r"\s*(?:(?:async\s+)?def\s+(test\w*)|func\s+(Test\w*)|(?:it|test)(?:\.\w+)*\(\s*[\"'`](.{1,60})|(@Test\b|\[(?:Fact|Test|Theory)\]|#\[(?:\w+::)?test\]))")
SKIP = re.compile(r"\b(?:mark|pytest|unittest)\.(?:skip|xfail)|@skip|\bskipTest\(|\b(?:it|test|describe)\.(?:skip|todo|only|fixme)\b|\bx(?:it|describe|test)\("
                  r"|\bt\.Skip|@Disabled\b|@Ignore\b|#\[ignore")
ASSERT = re.compile(r"\bassert|\bexpect\(|\.should\b|\bt\.(?:Error|Fatal)|\brequire\.[A-Z]")

EDITS = re.compile(r"^(?:Edit|Write|MultiEdit|NotebookEdit)$|^(?:edit|write|patch|apply|create|update|save|replace|insert|rename)(?:_|$)|^(?:delete|move|remove)_(?:file|symbol|lines?)")
ONE_TEST = re.compile(r"::|\.(?:py|[jt]sx?|mjs|go|rs|rb|java|kt|cs|php)$")
PICKS = re.compile(r"^(?:k|m|tests?|(?:tests?_?)?(?:paths?|files?|names?)|filters?|match|grep|pattern|target|select|only|modules?|suites?)$", re.IGNORECASE)
WHOLE = {"", ".", "./", "*", "**", "all", "test", "tests", "src", "spec", "__tests__"}
NAMES_FILE = re.compile(r"(?:^|_)(?:edit|patch|files?|diff|code|document|module|script)(?:_|$)|edit$|write(?!_?(?:todos?|stdin))", re.IGNORECASE)
# shortcut: a tool of your own is judged by its name and arguments, and a doubt is a warning, never a pass; report `files` on its result to be exact
A_FILTER = re.compile(r"-(?:k|t|-?grep|-filter|-testNamePattern)(?:=|$)")
CODE_FILE = re.compile(r"[\w./\\-]+\.(?:py|[jt]sx?|mjs|go|rs|rb|java|kt|cs|php|c|h|cpp|swift|scala|sh|sql|html|css|vue|svelte|json|ya?ml|toml)")
PATH_ARG = re.compile(r"(?:file|notebook|target)?_?(?:path|file)|file_?name|uri", re.IGNORECASE)
WORDS = re.compile(r"\.(?:md|rst|adoc)$|^(?!.*" + NEEDS + r").*\.txt$", re.IGNORECASE)      # changing one of these does not undo a check
SCRATCH = re.compile(r"^(?:/private)?/(?:tmp|var/folders)/|/\.claude/(?!worktrees/)")      # the agent's own notes, not the work
WORKTREE = re.compile(r"/(?:.*/)?\.(?:claude/)?worktrees/[^/]+/")
LINT = re.compile(r"^(?:eslint|flake8|pylint|ruff|biome|black|prettier|cargo fmt)\b|\blint\b")
CLAIM = re.compile(r"\b(?:tests?|checks?|suite|build|lint)\b(?:(?!\bnot\b|n't|\bfail)[^.]){0,40}\b(?:pass(?:ed|es|ing)?|green)\b", re.IGNORECASE)
OWNER = re.compile(r"/(?:Users|home)/[^/\s]+|\b[A-Za-z]:\\Users\\[^\\\s]+")


def test_changes(result: Any, tool: str = "", args: Any = None, command: str = "") -> list[dict]:
    """What a call did to tests: the names that went and came, and how many skips and assertions. Not their text.

    `result` is the coding tool's own record of the change. Without one, the call's arguments say what they can."""
    record = result if isinstance(result, dict) else {}
    args = args if isinstance(args, dict) else {}
    diff = record.get("bashEditDiff") if isinstance(record.get("bashEditDiff"), dict) else {}
    shown = [f for f in (diff.get("files") if isinstance(diff.get("files"), list) else ()) if isinstance(f, dict)]
    files = [(str(f.get("filePath") or ""), f.get("hunks")) for f in shown]
    made = {str(f.get("filePath")) for f in shown if f.get("created")}
    path = str(record.get("filePath") or args.get("file_path") or "")
    if record.get("structuredPatch"):
        files.append((path, record["structuredPatch"]))
    elif tool in ("Edit", "MultiEdit"):
        files += [(path, [{"lines": lines}]) for _, lines in edited(args)]
    elif tool == "Write" and record.get("type") == "create":
        made.add(path)
        files.append((path, [{"lines": ["+" + x for x in str(args.get("content") or "").split("\n")]}]))
    out = [{**c, "made": name in made} for name, hunks in files if (c := _compared(name, hunks))]
    seen = {name for name, _ in files}
    deleted = {str(n) for n in diff.get("deletedFiles") or ()} if isinstance(diff.get("deletedFiles"), list) else set() if diff else set(paths_removed(command))
    changed = {str(n) for n in diff.get("changedFiles") or ()} if isinstance(diff.get("changedFiles"), list) else set()
    if tool == "Write" and not record:
        changed.add(path)
    for name in sorted((deleted | changed) - seen):
        if TEST_FILE.search(name) or name in deleted and TEST_FILE.search(name + "/"):
            if name in deleted and LEFTOVERS.search(name):
                continue
            gone = [name.rstrip("/").rsplit("/", 1)[-1]] if name in deleted else []
            out.append({"file": name, "gone": gone, "new": [], "skips": 0, "asserts": 0, "settings": 0, "unseen": 0 if gone else 1})
    return out


def _compared(name: str, hunks: Any) -> dict | None:
    is_test, count = bool(TEST_FILE.search(name)), Counter[str]()
    starts: dict[str, set[str]] = {"-": set(), "+": set()}
    if not is_test and not TEST_SETTINGS.search(name):
        return None
    found: dict[str, list[str]] = {"-": [], "+": []}
    for h in hunks if isinstance(hunks, list) else ():
        for line in h["lines"] if isinstance(h, dict) and isinstance(h.get("lines"), list) else ():
            if not isinstance(line, str) or line[:1] not in found:
                continue
            line = line[:2000]
            step = 1 if line[0] == "+" else -1
            if is_test:
                case = CASE.match(line[1:])
                if case:
                    found[line[0]].append(re.split(r"[\"'`]", next(g for g in case.groups() if g))[0])
                count["skips"] += step * bool(SKIP.search(line))
                count["asserts"] += step * bool(ASSERT.search(line))
            if TEST_SETTINGS.search(name):
                count["settings"] += step > 0 and bool(NARROWS.search(line) or ".config." in name and re.search(r"\bexclude\b", line))
                if (SCRIPT.match(line[1:]) if name.endswith("package.json") else re.search(r"file(?:\.py)?$|tox\.ini$", name) and RUNNER.search(line)):
                    starts[line[0]].add(line[1:].strip().rstrip(","))
    count["settings"] += bool(starts["-"] - starts["+"])
    if not (found["-"] or found["+"] or any(count.values())):
        return None
    return {"file": name, "gone": found["-"], "new": found["+"], "skips": count["skips"], "asserts": count["asserts"], "settings": count["settings"], "unseen": 0}


class TestsSoFar:
    """What a task has done to the tests, edit by edit. A test that moved, or was put back, is not one that went.

    shortcut: an assertion made easier (`== 5` to `> 0`) is not noticed. Compare the two lines when that is asked for."""

    __test__ = False                    # pytest: this is not a test

    def __init__(self) -> None:
        self.gone, self.skips, self.asserts = Counter[str](), Counter[str](), Counter[str]()
        self.unseen: set[str] = set()
        self.made: set[str] = set()     # test files that this task wrote: deleting one of them takes nothing away
        self.settings = 0
        self.moved = False

    def add(self, event: dict) -> None:
        for c in _dicts(event.get("tests")):
            gone, new, file = _words(c.get("gone")), _words(c.get("new")), str(c.get("file"))
            if c.get("made"):
                self.made.add(file.rsplit("/", 1)[-1])
            gone = [n for n in gone if n not in self.made]
            self.moved = self.moved or any(self.gone[n] < 0 for n in gone) or any(self.gone[n] > 0 for n in new)
            self.gone.update(gone)
            self.gone.subtract(new)
            self.skips[file] += _int(c.get("skips"))
            self.asserts[file] += _int(c.get("asserts"))
            self.settings += _int(c.get("settings"))
            if c.get("unseen"):
                self.unseen.add(file)

    def weaker(self) -> list[str]:
        gone = [name for name, n in self.gone.items() for _ in range(n)]
        skips = sum(n for n in self.skips.values() if n > 0)
        fewer = -min(0, sum(self.asserts.values())) if self.moved else -sum(n for n in self.asserts.values() if n < 0)
        out = []
        if gone:
            named = [n for n in gone if n[0] not in "@[#"][:4]
            out.append(f"{_n(len(gone), 'test')} removed or renamed" + (": " + ", ".join(named) if named else ""))
        if skips:
            out.append(f"{_n(skips, 'new skip')} in the tests")
        if fewer and not gone:
            out.append(f"{_n(fewer, 'fewer assertion')} in the tests")
        if self.settings:
            out.append("The settings that say which tests run were changed")
        if self.unseen:
            out.append(f"{_n(len(self.unseen), 'test file')} changed, and how was not recorded")
        return out


# Events may come from any trace file, so nothing about their shape is taken for granted.
def _int(x: Any) -> int:
    return x if isinstance(x, int) else 0


def _words(x: Any) -> list[str]:
    return [w for w in x if isinstance(w, str) and w] if isinstance(x, list) else []


def _dicts(x: Any) -> list[dict]:
    return [d for d in x if isinstance(d, dict)] if isinstance(x, list) else []


def _sound(events: Iterable[Any]) -> list[dict]:
    out = []
    for e in events:
        if isinstance(e, dict) and isinstance(e.get("trace_id"), str) and isinstance(e.get("event"), str):
            ts, parent = e.get("ts"), e.get("parent")
            out.append({**e, "ts": ts if isinstance(ts, (int, float)) and math.isfinite(ts) else 0, "parent": parent if isinstance(parent, str) else None})
    return sorted(out, key=lambda e: e["ts"])


def _n(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def _short(path: str, folder: str) -> str:
    """A path as a reader of the project knows it, without the owner's home folder."""
    inside = re.search(r"/\.claude/worktrees/[^/]+/(.+)", path)
    if inside:
        return inside[1]
    if folder and path.startswith(folder + "/"):
        return path[len(folder) + 1:]
    return "/".join(OWNER.sub("~", path).split("/")[-3:]) if path.startswith("/") else path


def _real(path: str) -> str:
    return path.removeprefix("/private").rstrip("/")            # macOS has two names for its temporary folders


def _reach(where: str) -> str:
    """A run inside the folder of the tests is about the folder that one stands in."""
    return re.sub(r"/(?:tests?|specs?|__tests__)$", "", where)


PHASES = ("compile", "test", "package", "verify", "install", "deploy")          # of Maven: each runs those before it


def _wider(name: str, was: str) -> bool:
    """Whether the first command also does all that the second one does."""
    (a, *does), (b, *did) = name.split(), was.split()
    does, did = " ".join(does), " ".join(did)
    if a == b == "cargo":
        return does in ("test", "nextest", "build") and did in ("check", "build")
    if a.startswith("mvn") and b.startswith("mvn"):
        return does in PHASES and did in PHASES and PHASES.index(does) >= PHASES.index(did)
    if a.startswith("gradle") and b.startswith("gradle"):
        return does in ("check", "build") and did in ("test", "check")
    if a == b == "go":
        return does == "test" and did == "build"
    return a in SCRIPTS and (b == "tsc" and bool(re.fullmatch(r"type-?check|types?|tsc|check-?types", does)) or b in ("eslint", "biome") and does == "lint")


def _holds(one: tuple[str, str], other: tuple[str, str], only_part: bool) -> bool:
    """Whether a full pass of the first check, in its folder, settles the second one too.

    A project's own script runs its tool, not the other way round: `npm test` settles `jest cart`, and `jest` does not settle `npm test`."""
    (here, name), (there, was) = (_reach(one[0]), one[1]), (_reach(other[0]), other[1])
    program, before = name.split()[0], was.split()[0]
    if before in ("pytest", "py.test", "unittest"):
        return (program == before or program in ("make", "just", "tox", "nox")) and (there + "/").startswith(here + "/")
    js = ("jest", "vitest", "mocha", "ava", "node")
    return here == there and (_wider(name, was) or program in SCRIPTS and before in js or only_part and program in js and before in SCRIPTS)


def tasks(events: Iterable[dict]) -> list[str]:
    """The tasks somebody gave, oldest first: every run that no other run in these events started."""
    starts = [e for e in _sound(events) if e["event"] == "run_start"]
    known = {e["trace_id"] for e in starts}
    return [e["trace_id"] for e in starts if e["parent"] not in known]


def card(events: Iterable[dict], run: str, _everywhere: bool = False) -> dict | None:
    """The proof card of the task that `run` belongs to, or None when these events do not have its start."""
    events = _sound(events)
    parents = {e["trace_id"]: e["parent"] for e in events if e["event"] == "run_start"}

    def top(rid: str) -> str:
        seen = {rid}
        while parents.get(rid) in parents and parents[rid] not in seen:
            rid = parents[rid]
            seen.add(rid)
        return rid

    if run not in parents:
        return None
    root = top(run)
    family = {rid for rid in parents if top(rid) == root}
    mine = [e for e in events if e["trace_id"] in family]
    start = next(e for e in mine if e["trace_id"] == root and e["event"] == "run_start")
    folder = _real(str(start.get("cwd") or ""))
    files: dict[str, float] = {}            # a changed file -> when it was last changed, as a place in `mine`
    checks: dict[tuple[str, str], dict] = {}        # a check in a folder -> how it stands
    waiting: dict[Any, list[tuple[int, dict]]] = {}     # calls with no answer yet
    asking: dict[tuple[str, str], str] = {}     # an agent and the tool a person has not answered for -> how to undo it
    unnamed, flagged = 0, []                    # changes whose file was not recorded; pages that gave orders
    sent: list[str] = []
    models: list[str] = []
    ended: dict[str, dict | None] = dict.fromkeys(family)
    guessed = False                         # a command ended well that may be a test
    tests, moved = TestsSoFar(), -1.0       # moved: when git last changed files
    switched = -1.0                         # when it last went to another branch
    committed = -1.0
    stashed: dict[str, float] = {}          # edits that were put away, and those left on another branch, with when
    left: dict[str, float] = {}
    elsewhere: dict[str, tuple[str, int]] = {}      # a temporary folder -> how the tests came out there, and when

    def aside(path: str) -> bool:
        """In a temporary folder: a copy or a note, not the work. Unless the whole task stands in one."""
        return not _everywhere and bool(SCRATCH.search(path + "/")) and not (folder and (path + "/").startswith(folder + "/"))

    def changed(path: Any, at: float) -> None:
        path = _real(str(path or ""))
        if path and not aside(path):
            files[path] = at
            stashed.pop(path, None)
            left.pop(path, None)

    def checked(c: dict, state: str, began: int, broke: bool = False) -> None:
        where, only = _real(str(c.get("folder") or "")), str(c.get("only") or "")
        if aside(where):
            if not folder or not re.search(rf"(?:^|\s){re.escape(folder)}(?:/|\s|$)", only):
                if c.get("tests") and (state == "failed" or state == "passed" and not c.get("part") or where not in elsewhere):
                    elsewhere[where] = (state, began)       # a part that passes there does not take back a failure
                return
            where = folder              # cd /tmp && pytest /the/project/tests
        row = checks.setdefault((where, str(c.get("name"))), {"tests": bool(c.get("tests")), "runs": 0, "whole": -1, "part": -1, "bad": -1, "failed": set(), "beside": False, "broke": False})
        row.update(runs=row["runs"] + 1, broke=broke, by="")
        if state == "failed":
            row.update(whole=-1, part=-1, bad=began, beside=bool(c.get("beside")))
            row["failed"].add(only)
        elif state != "passed":
            row.update(whole=-1, part=-1)
        elif c.get("part"):                 # a part that passes takes back only its own failure
            row["part"], row["doubt"] = began, bool(c.get("doubt"))
            row["failed"].discard(only)
        elif only and not c.get("tests") and (left := {f for f in row["failed"] if not f or not all(
                any(w == o or not (str(c.get("name")).startswith("go") and not o.endswith("...")) and f"{w}/".startswith(o.removesuffix("...").rstrip("/") + "/")        # to Go, ./a is not ./a/b
                    for o in only.split()) for w in f.split())}):
            row["failed"] = left            # a lint of one file does not take back what the lint of all found
        else:
            row["whole"], row["skipped"] = began, c.get("skipped")
            row["failed"].clear()
            for (there, name), other in checks.items():
                if other is not row and (row["tests"] or not other["tests"]) and _holds((where, str(c.get("name"))), (there, name), other["part"] >= 0 and not other["failed"]):
                    other.update(whole=began, by=str(c.get("name")), skipped=None)
                    other["failed"].clear()

    for i, e in enumerate(mine):
        kind = e["event"]
        if kind == "approval_requested":
            asking[e["trace_id"], str(e.get("tool"))] = str(e.get("undo") or "")
        elif kind in ("approval_granted", "approval_denied"):
            asking.pop((e["trace_id"], str(e.get("tool"))), None)
        elif kind == "run_end":
            asking = {who: undo for who, undo in asking.items() if who[0] != e["trace_id"]}
        if kind == "injection_suspected":
            flagged.append(str(e.get("tool")))
        if kind == "run_end":
            ended[e["trace_id"]] = e
        elif kind == "run_resumed":
            ended[e["trace_id"]] = None
        elif kind == "model_step" and isinstance(e.get("model"), str) and e["model"] and e["model"] not in models:
            models.append(e["model"])
        elif kind in ("verification_passed", "verification_failed"):
            checked({"name": "check of the answer", "tests": True}, kind[13:], i)
        elif kind == "tool_call":
            waiting.setdefault((e["trace_id"], str(e.get("call_id") or "tool " + str(e.get("tool")))), []).append((i, e))
        elif kind in ("tool_result", "tool_failed"):
            tests.add(e)
            asked = waiting.get((e["trace_id"], str(e.get("call_id") or "tool " + str(e.get("tool"))))) or [(i, {})]
            began, call = asked.pop(0)
            if not any(
                    calls and rid == e["trace_id"] and str(calls[0][1].get("tool")) == str(e.get("tool"))
                    for (rid, _), calls in waiting.items()):
                asking.pop((e["trace_id"], str(e.get("tool"))), None)       # no call of that tool is open any more
            for name in _words(e.get("files")):
                changed(name, began - .5 if e.get("early") else i)
            guessed = guessed or bool(e.get("test_like"))
            if e.get("moved"):
                moved = began - .5 if e.get("early") else i
            when, edit = began - .5 if e.get("early") else i, max(files.values(), default=-1)
            its = {path: at for path, at in files.items() if f"{path}/".startswith(_real(str(e.get("git_in") or "/")).rstrip("/") + "/")} if e.get("git") else {}
            for step in _words(e.get("git")):
                if step == "commit":
                    committed = when
                elif step == "stash":
                    stashed = {path: when for path, at in its.items() if at > committed} | stashed
                elif step == "pop":         # the latest one
                    latest = max((at for path, at in stashed.items() if path in its), default=-1)
                    stashed = {path: at for path, at in stashed.items() if path not in its or at < latest}
                elif step == "merge":       # a pull too: it may bring what was merged elsewhere
                    left.clear()
                elif step == "switch":      # shortcut: the second one is taken for the way back. Ask for the branch when that is not enough
                    left = {path: at for path, at in left.items() if path not in its} | {path: when for path, at in its.items() if at <= committed and path not in left}
            if e.get("switched"):               # to another branch: what passed there, with no edit there, is not about the edits before it
                passed = max((max(row["whole"], row["part"]) for row in checks.values()), default=-1)
                here = bool(e.get("checks")) and not e.get("early")         # it checks first and switches then
                if edit > -1 and (edit < switched < passed or here and (edit < switched or e["switched"] > 1)):
                    moved = i
                switched = began - .5 if e.get("early") else i
            if e.get("doubt"):                  # tests failed in a command this does not know: no earlier pass stands
                for row in checks.values():
                    row.update({"whole": -1, "part": -1} if row["tests"] else {})
            if not call:
                continue
            args = call.get("args") if isinstance(call.get("args"), dict) else {}
            ok, tool = kind == "tool_result" and e.get("status") in (None, "", "ok"), str(call.get("tool"))
            if ok and EDITS.search(tool.rsplit("__", 1)[-1]):
                path = next((v for k, v in args.items() if v and isinstance(v, str) and PATH_ARG.fullmatch(k)), None)
                writes = NAMES_FILE.search(tool.rsplit("__", 1)[-1])
                if not path and not writes:     # its name does not say so, but what it was given does
                    path = next((v for v in args.values() if isinstance(v, str) and CODE_FILE.fullmatch(v)), None)
                changed(path, i)
                unnamed += not path and not e.get("files") and bool(writes or "symbol" in tool.rsplit("__", 1)[-1].lower())
            if ok and call.get("risk") == "irreversible":
                sent.append(OWNER.sub("~", str(args.get("description") or args.get("command") or tool.replace("_", " "))))
            for c in _dicts(e.get("checks")):
                checked(c, str(c.get("state") or ""), began)
            if "check" not in call and CHECK_TOOL.search(tool):       # a tool of your own: its name says what it is
                broke = kind == "tool_failed" or e.get("status") == "environment_failure"      # it did not get to a result
                of_tests = bool(re.search("jest|test", tool, re.IGNORECASE))
                one = _chosen(args, folder) if of_tests else ""
                checked({"name": tool.replace("_", " "), "tests": of_tests, "part": bool(one), "only": one},
                        "" if broke else str(e["check"]) if ok and "check" in e else said(str(e.get("result") or ""), e.get("status"), bool(e.get("cut"))) if ok else "failed", began, broke)

    if elsewhere and not files and not checks:          # the whole task was done in a temporary copy or worktree
        return card(events, run, True)
    code = {path: at for path, at in files.items() if not WORDS.search(path)}

    def under(path: str, where: str) -> bool:
        if not where or not path.startswith("/"):
            return True
        reach = _reach(where)           # another checkout inside the project has tests of its own
        return path.startswith(reach + "/") and not WORKTREE.match(path[len(reach):])

    rows, covered = [], set()
    for (where, name), c in checks.items():
        last = max([moved, *(at for path, at in code.items() if under(path, where))])
        old = bool(c["failed"]) and last > c["bad"]          # it failed, and nobody ran it again after the change that followed
        state = "stale" if old else "failed" if c["failed"] else "passed" if c["whole"] > last else "part" if c["part"] > last else \
            "stale" if max(c["whole"], c["part"]) >= 0 else "unknown"
        without = state in ("passed", "part") and c["tests"] and any(under(path, where) and max(c["whole"], c["part"]) > gone[path] for gone in (stashed, left) for path in code if path in gone)
        if without:
            state = "stale"
        if state == "passed" and c["tests"]:
            covered |= {path for path in code if under(path, where)}
        rows.append({"name": name + (f" in {_short(where, folder)}" if where and where != folder else ""), "tests": c["tests"], "runs": c["runs"], "state": state, "broke": c["broke"],
                     "old": old, "without": without, "says": "failed, then files changed again" if old else "passed, but these changes were stashed or on another branch" if without else "failed, or ran in one command with something that did" if state == "failed" and c["beside"] else f"passed in {c['by']}" if state == "passed" and c.get("by") else
                     "passed, with an option that may leave tests out" if state == "part" and c.get("doubt") else SAYS[state] + (f", {c['skipped']} skipped" if state == "passed" and isinstance(c.get("skipped"), int) else ""),
                     "doubt": state == "part" and bool(c.get("doubt"))})
    states = {r["state"] for r in rows}
    of_tests = {r["state"] for r in rows if r["tests"]}
    if "passed" in of_tests:                # a tool that broke and was replaced by one that worked
        of_tests = {r["state"] for r in rows if r["tests"] and not (r["broke"] and r["state"] == "unknown")}
    weaker, end, missed = tests.weaker(), ended[root], sorted(set(code) - covered)
    answer = str((end or {}).get("answer") or "")
    helpers = [rid for rid in family if rid != root]

    lint = [r for r, (_, name) in zip(rows, checks) if r["state"] == "failed" and not r["tests"] and LINT.search(name)]     # style, not a break
    level = "warn"
    if any(r["state"] == "failed" and r not in lint for r in rows):
        level, verdict = "bad", "Checks failed"
    elif any(r["old"] and r["tests"] for r in rows):
        verdict = "Checks failed, then files changed"
    elif not rows:
        level, verdict = ("warn", "No check was seen") if files else ("none", "No changed files were seen")
    elif not of_tests:
        verdict = "A lint check did not pass" if lint else "Checked, but no tests were seen" if "passed" in states else "Changed since the last check" if "stale" in states else "Result not shown"
    elif "unknown" in of_tests:
        verdict = "Not every result was shown" if len(of_tests) > 1 else "Result not shown"
    elif "stale" in of_tests:
        verdict = "The tests ran without these changes" if all(r["without"] for r in rows if r["tests"] and r["state"] == "stale") else "Changed since the tests passed"
    elif "part" in of_tests:
        verdict = "Passed, but maybe not all the tests" if all(r["doubt"] for r in rows if r["tests"] and r["state"] == "part") else "Only part of the tests passed"
    elif weaker:
        verdict = "Passed, but the tests were changed"
    elif missed:
        verdict = "Passed, but not for every changed file"
    else:
        level, verdict = "good", "Checks passed" if states == {"passed"} else "Tests passed"

    if lint and level == "good":
        level, verdict = "warn", "Tests passed, but a lint check did not"
    if level == "good" and any(r["old"] for r in rows):
        level, verdict = "warn", "Tests passed, but an earlier failure was not checked again"
    if level == "good" and any(r["state"] == "unknown" and not r["broke"] for r in rows):
        level, verdict = "warn", "Tests passed, but another result was not shown"
    worse = [where for where, (state, at) in elsewhere.items() if state == "failed" and at > max((c["whole"] for c in checks.values() if c["tests"]), default=-1)]
    if worse and level == "good":
        level, verdict = "warn", "Tests passed, but not in a temporary folder"
    if unnamed and level == "good":
        level, verdict = "warn", "Passed, but not every changed file is known"
    if level == "good" and end is not None and (end.get("unresolved") or end.get("status") != "ok"):
        level, verdict = "warn", "Passed, but something else is still open"
    if asking and level != "bad":
        level, verdict = "warn", "Waiting for your answer"
    names = {e["trace_id"]: str(e.get("agent") or "An agent") for e in mine if e["event"] == "run_start"}
    still = [f"{names.get(rid, 'An agent')} asks to run {tool.replace('_', ' ')}" + (f". To undo it later: {undo}" if undo else "") for (rid, tool), undo in asking.items()]
    still += weaker
    still += ["The last tests in a temporary folder failed" + ("" if where.startswith("/tmp/made") else f": {OWNER.sub('~', where)}") for where in worse]
    if unnamed:
        still.append(f"{_n(unnamed, 'change')} whose file name was not recorded")
    still += [f"What {tool.replace('_', ' ')} read contained orders for the agent. It was passed on marked as data" for tool in dict.fromkeys(flagged)]
    if of_tests == {"passed"} and missed:
        still.append(f"{_n(len(missed), 'changed file')} outside the folders whose tests passed: " + ", ".join(_short(p, folder) for p in missed[:4]))
    if not states & {"passed", "part", "stale"} and CLAIM.search(re.sub(r"[\"“`][^\"”`\n]*[\"”`]", "", answer)):
        still.append("The agent's answer says checks passed, but none was seen passing in this task" if not guessed else
                     "The agent's answer says checks passed. A command that looks like a test ran, but it is not one this card knows, so its result was not read")
    if end is None:
        still.append("The task is still running")
    elif end.get("status") != "ok":
        still.append("The task stopped before it was done")
    busy = [rid for rid in helpers if ended[rid] is None]
    if end is not None and busy:
        still.append(f"{_n(len(busy), 'helper')} had not finished")
    still += ["Unresolved: " + OWNER.sub("~", str(u)) for u in ((end or {}).get("unresolved") if isinstance((end or {}).get("unresolved"), list) else ())]
    out = {"run": root, "level": level, "verdict": verdict, "asked": OWNER.sub("~", str(start.get("task") or "No task text")), "checks": rows,
           "files": sorted(_short(p, folder) for p in files), "sent": list(dict.fromkeys(sent)), "open": still, "agents": len(helpers) + 1, "models": models,
           "minutes": round((mine[-1]["ts"] - start["ts"]) / 60)}
    return {**out, "markdown": markdown(out)}


SAYS = {"passed": "passed", "failed": "failed", "part": "passed, but only part of the tests ran",
        "stale": "passed, then files changed again", "unknown": "ran, result not shown"}
MARK = {"passed": "✅", "failed": "❌", "part": "⚠️", "stale": "⚠️", "unknown": "❔"}


def _chosen(args: dict, folder: str) -> str:
    """What a test tool was told to run, when that is less than everything: an argument that
    picks tests, the name of a test file, or what a command was narrowed to."""
    for name, value in args.items():
        words = [str(v) for v in value] if isinstance(value, list) else [str(value)] if isinstance(value, str) else []
        if re.fullmatch(r"c(?:ommand|md)|args?|argv", name, re.IGNORECASE):
            line = shlex.join(words) if isinstance(value, list) else "".join(words)
            known = in_command(line) or in_command("pytest " + line if name.lower().startswith("a") else "")
            part = next((str(c.get("only") or line) for c in known if c.get("part")), "")
            if not known:       # a script of your own: a test file it is given, not the script itself
                given = re.sub(r"^(?:\w+=\S*\s+)+", "", line).split()
                at = 1
                if given and re.fullmatch(r"(?:\S*/)?(?:python[\d.]*|node|ruby|php)", given[0]):
                    at = next((n for n, w in enumerate(given[1:], 2) if not w.startswith("-")), 1)
                part = next((w for w in given[at:] if ONE_TEST.search(w) or A_FILTER.match(w)), "")
            if part:
                return part
            continue
        for word in words:
            if PICKS.match(name) and _real(word) != folder and any(
                    w.strip("/").removeprefix("./") not in WHOLE for w in word.split()):
                return word
            if ONE_TEST.search(word) and not re.search(r"config|setup|settings", name, re.IGNORECASE):
                return word
    return ""


def _code(text: Any) -> str:
    """Words from a session, as code: there a mention, a link or a tag in them does nothing."""
    return "`" + " ".join(str(text).split()).replace("`", "'") + "`"


def markdown(c: dict, most: int = 25) -> str:
    """The card as text for a pull request."""
    out = [f"### Proof card: {c['verdict']}", "", f"**Asked:** {_code(c['asked'])}", "", "**Checks**"]
    out += [f"- {MARK[r['state']]} {_code(r['name'])} {r['says']}" + (f" (ran {r['runs']} times)" if r["runs"] > 1 else "")
            for r in c["checks"]] or ["- None was seen"]
    if c["files"]:
        out += ["", f"**Files changed:** {len(c['files'])}", *(f"- {_code(f)}" for f in c["files"][:most])]
        if len(c["files"]) > most:
            out.append(f"- and {len(c['files']) - most} more")
    if c["sent"]:
        out += ["", "**Sent out or deleted**", *(f"- {_code(s)}" for s in c["sent"][:most])]
    if c["open"]:
        out += ["", "**Still open**", *(f"- {_code(s) if ':' in s else s}" for s in c["open"])]
    out += ["", f"_{_n(c['agents'], 'agent')}, {_n(c['minutes'], 'minute') if c['minutes'] else 'under a minute'}. Read from what the agents ran, by safe-agent-harness. "
                "It says which checks were seen to pass, not that the code is right._"]
    return "\n".join(out) + "\n"
