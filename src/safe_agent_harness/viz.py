"""P9: watch a run as it happens.

`LiveView` is a tracer sink with a small web server behind it. Point a harness at it and
open the page: it shows every agent around the harness, what each is about to do, where
the run is in the pipeline, each step in a plain sentence, how much of the budget is used,
and why the run stopped.

    from safe_agent_harness import Harness, LiveView, Tracer

    view = LiveView()
    print(view.serve())                              # http://127.0.0.1:8765/
    agent = Harness(models, tools, tracer=Tracer(view))

The page can also answer the harness. `view.approver` holds an irreversible action until
someone presses Approve or Deny, and `view.reviewer` does the same for a correction a
monitor suggests. No answer within `decide_timeout` seconds is a no.

    agent = Harness(models, tools, tracer=Tracer(view), approver=view.approver,
                    monitor=check, reviewer=view.reviewer)

`LiveView(store="runs.jsonl")` keeps every event in a file and loads it again on start.
`view.attach(agent)` puts a task box on the page, so a run can be started from it.

The server listens on this machine only. It refuses requests whose Host header is not this
machine, and a decision needs the token the page was served with. On any other address
every request needs that token (`view.url` carries it), and the traffic is not encrypted:
put it behind your own TLS and sign-in. Standard library only.
"""

from __future__ import annotations

import errno
import gzip
import hmac
import json
import os
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

from ._live_page import PAGE
from .core import Verdict
from .guards import redact_values

LOCAL = ("127.0.0.1", "localhost", "::1")


class FileSink:
    """A tracer sink that appends each event to a JSONL file, for `LiveView.follow`."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def __call__(self, line: str) -> None:
        with self._lock, open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


class LiveView:
    """Collects trace events and streams them to a browser."""

    def __init__(self, keep: int = 20_000, store: str | Path | None = None,
                 decide_timeout: float = 300.0):
        self.keep = keep
        self.url = ""
        self.token = secrets.token_urlsafe(24)
        self.decide_timeout = decide_timeout
        self._events: list[dict] = []
        self._base = 0                      # id of the first event still held
        self._cond = threading.Condition()
        self._server: ThreadingHTTPServer | None = None
        self._closed = False
        self._pending: dict[str, dict] = {}     # decisions the page has been asked for
        self._agents: dict[str, tuple] = {}     # agents the page may start runs on
        self._active = 0
        self.review_after = False           # add a free check of each run when it ends
        self.checks: tuple[str, ...] = CHECKS
        self.detail = "standard"            # how much the page shows at first: see settings()
        self._store: FileSink | None = None
        if store is not None:
            path = Path(store)
            if path.is_file():              # earlier runs, so a restart loses nothing
                for line in path.read_text(encoding="utf-8").splitlines()[-keep:]:
                    self(line)
            self._store = FileSink(path)

    # ---------- as a tracer sink
    def __call__(self, line: str) -> None:
        try:
            event = json.loads(line)
        except (TypeError, ValueError):
            return
        if not isinstance(event, dict):
            return
        if self._store is not None:
            self._store(line)
        with self._cond:
            self._events.append(event)
            if len(self._events) > self.keep:
                drop = len(self._events) - self.keep
                del self._events[:drop]
                self._base += drop
            self._cond.notify_all()
            mine = ([e for e in self._events if e.get("trace_id") == event.get("trace_id")]
                    if self.review_after and event.get("event") == "run_end" else None)
        if mine:
            from .evals import run_findings
            found = run_findings(mine)
            stage = next((e.get("env") for e in mine if e.get("env")), "")
            for about in self.checks:       # one check for each thing a project asks about
                items = [f for f in found if f["about"] == about]
                bad = [f for f in items if f["level"] == "problem"]
                self(json.dumps({
                    "ts": round(time.time(), 3), "trace_id": event.get("trace_id"),
                    "event": "eval", "where": "after", "about": about, "stage": stage,
                    "passed": not bad, "score": None,
                    "step": min((f["step"] for f in bad), default=None),
                    "reasons": [f["text"] for f in (*bad, *(f for f in items if f not in bad))]
                    or ["nothing to flag"]}))

    @property
    def events(self) -> list[dict]:
        with self._cond:
            return list(self._events)

    def _backlog(self) -> tuple[int, list[dict]]:
        """The id of the first event still held, and every event from it on."""
        with self._cond:
            return self._base, list(self._events)

    def tee(self, other: Callable[[str], None]) -> Callable[[str], None]:
        """A sink that feeds this view and `other`, for when you already have a trace backend."""
        def both(line: str) -> None:
            self(line)
            other(line)
        return both

    def _since(self, cursor: int, timeout: float) -> list[tuple[int, dict]]:
        with self._cond:
            cursor = max(cursor, self._base)
            if self._base + len(self._events) <= cursor and not self._closed:
                self._cond.wait(timeout)
            start = cursor - self._base
            return list(enumerate(self._events[start:], cursor))

    # ---------- decisions made on the page
    def _decide(self, kind: str, trace_id: str, **data) -> dict | None:
        """Put a question on the page and wait. Returns the answer, or None on no answer."""
        # The stored event is redacted like any other. The exact values go only to a caller
        # that holds the token (GET /pending.json), because a person cannot approve a
        # payment or a message without seeing who it goes to.
        slot = {"done": threading.Event(), "answer": None, "show": data}
        key = secrets.token_hex(6)
        self._pending[key] = slot

        def say(event: str, **more) -> None:
            self(json.dumps({"ts": round(time.time(), 3), "trace_id": trace_id, "event": event,
                             "id": key, "kind": kind, **more}, default=str))

        say("decision_requested", **redact_values(data))
        slot["done"].wait(self.decide_timeout)
        self._pending.pop(key, None)
        answer = slot["answer"]
        say("decision_made", ok=bool(answer and answer.get("ok") is True),
            by="page" if answer else "timeout")
        return answer

    def approver(self, tool: str, args: dict, request=None) -> bool:
        """An approver for `Harness(approver=...)`: a person decides on the page."""
        answer = self._decide("approval", getattr(request, "trace_id", ""), tool=tool, args=args,
                              undo=getattr(request, "undo", ""), untrusted=getattr(request, "untrusted", False))
        return bool(answer and answer.get("ok") is True)

    def reviewer(self, correction) -> bool | str:
        """A reviewer for `Harness(reviewer=...)`: a person approves, edits, or rejects."""
        answer = self._decide("correction", correction.trace_id, text=correction.text,
                              reasons=correction.reasons)
        if not (answer and answer.get("ok") is True):
            return False
        edited = answer.get("text")
        return edited.strip()[:500] if isinstance(edited, str) and edited.strip() else True

    # ---------- runs started from the page
    def attach(self, agent, user_id: str = "live-view", max_active: int = 4) -> None:
        """Let the page start runs on this agent: a task box appears at the top.

        The agent's own approver, budget, and rate limit apply to those runs as to any other.
        """
        self._agents[agent.name] = (agent, user_id, max_active)

    def _start(self, body: dict) -> tuple[int, bytes]:
        task = body.get("task")
        entry = self._agents.get(str(body.get("agent") or next(iter(self._agents), "")))
        if entry is None:
            return 404, b"no such agent"
        if not isinstance(task, str) or not task.strip() or len(task) > 4000:
            return 400, b"give a task of 1 to 4000 characters"
        agent, user_id, max_active = entry
        with self._cond:
            if self._active >= max_active:
                return 429, b"too many runs are going; wait for one to finish"
            self._active += 1

        def work() -> None:
            try:
                agent.run(user_id, f"live-{secrets.token_hex(4)}", task.strip())
            finally:
                with self._cond:
                    self._active -= 1

        threading.Thread(target=work, daemon=True, name="liveview-run").start()
        return 200, b"started"

    def _answer(self, body: dict) -> bool:
        slot = self._pending.get(str(body.get("id")))
        if slot is None or slot["done"].is_set():
            return False
        slot["answer"] = body
        slot["done"].set()
        return True

    # ---------- following a file
    def follow(self, path: str | Path, poll: float = 0.25) -> threading.Thread:
        """Read a JSONL trace file as another process writes it."""
        path = Path(path)

        def tail() -> None:
            offset, pending = 0, ""
            while not self._closed:
                try:
                    with open(path, encoding="utf-8") as f:
                        f.seek(offset)
                        chunk = f.read()
                        offset = f.tell()
                except OSError:
                    chunk = ""
                if chunk:
                    *lines, pending = (pending + chunk).split("\n")
                    for line in lines:
                        if line.strip():
                            self(line)
                else:
                    time.sleep(poll)

        thread = threading.Thread(target=tail, daemon=True, name="liveview-follow")
        thread.start()
        return thread

    # ---------- the server
    def serve(self, host: str = "127.0.0.1", port: int = 8765,
              open_browser: bool = False) -> str:
        """Start the page in a background thread and return its address."""
        view = self
        remote = host not in LOCAL

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:        # keep the terminal quiet
                pass

            def _token(self, query: str) -> bool:
                sent = self.headers.get("X-Sarathi-Token", "")
                for part in query.split("&"):
                    if part.startswith("token="):
                        sent = sent or part[6:]
                return hmac.compare_digest(sent.encode(), view.token.encode())

            def _allowed(self, query: str) -> bool:
                """O3. Local: the Host header must be this machine, which stops another site
                reaching the page through a DNS name it controls. Remote: token on everything."""
                if remote:
                    return self._token(query)
                name = self.headers.get("Host", "").strip().lower()
                name = name[1:].split("]")[0] if name.startswith("[") else name.split(":")[0]
                return name in LOCAL

            def do_POST(self) -> None:  # noqa: N802 - name set by the standard library
                path, _, query = self.path.partition("?")
                # The token travels in a header a page on another site cannot set.
                if (path not in ("/decide", "/run") or not self._allowed(query)
                        or not self._token("")):
                    return self._send(403, "text/plain; charset=utf-8", b"forbidden")
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                    body = json.loads(self.rfile.read(size)) if 0 < size <= 65536 else None
                except ValueError:
                    body = None
                if not isinstance(body, dict):
                    return self._send(400, "text/plain; charset=utf-8", b"bad request")
                if path == "/run":
                    status, text = view._start(body)
                    return self._send(status, "text/plain; charset=utf-8", text)
                found = view._answer(body)
                self._send(200 if found else 404, "text/plain; charset=utf-8",
                           b"ok" if found else b"no such decision, or already answered")

            def _send(self, status: int, content_type: str, body: bytes) -> None:
                # A long history is mostly repeated field names: it shrinks about twenty
                # times, and costs less to send than it did as one message for each event.
                packed = len(body) > 1024 and "gzip" in self.headers.get("Accept-Encoding", "")
                if packed:
                    body = gzip.compress(body, 3)
                self.send_response(status)
                if packed:
                    self.send_header("Content-Encoding", "gzip")
                    self.send_header("Vary", "Accept-Encoding")
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                # No website may show this page inside its own and have you press Approve unseen. VS Code may: it shows
                # a page in frames of its own, whose addresses no website can have.
                self.send_header("Content-Security-Policy", "frame-ancestors 'self' vscode-webview: vscode-file:")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:  # noqa: N802 - name set by the standard library
                path, _, query = self.path.partition("?")
                if not self._allowed(query):
                    return self._send(403, "text/plain; charset=utf-8", b"forbidden")
                if path == "/":
                    page = PAGE.replace("__TOKEN__", view.token).replace(
                        '"__AGENTS__"', json.dumps(sorted(view._agents)).replace("<", "\\u003c")
                    ).replace('"__DETAIL__"',
                              json.dumps(view.detail if view.detail in LEVELS else "standard"))
                    self._send(200, "text/html; charset=utf-8", page.encode("utf-8"))
                elif path == "/scene.js":       # the optional 3D scene, fetched when asked for
                    from ._live_scene import SCENE
                    self._send(200, "text/javascript; charset=utf-8", SCENE.encode("utf-8"))
                elif path == "/figures.js":     # the other pictures of the same work
                    from ._live_figures import FIGURES
                    self._send(200, "text/javascript; charset=utf-8", FIGURES.encode("utf-8"))
                elif path == "/pending.json":
                    if not self._token(""):
                        return self._send(403, "text/plain; charset=utf-8", b"forbidden")
                    body = json.dumps({k: s["show"] for k, s in list(view._pending.items())},
                                      default=str).encode("utf-8")
                    self._send(200, "application/json", body)
                elif path == "/snapshot.json":
                    base, events = view._backlog()
                    # ids=1: the page's first load, with the id to carry on from on /events
                    whole = {"base": base, "events": events} if "ids=1" in query.split("&") else events
                    self._send(200, "application/json", json.dumps(whole, default=str).encode("utf-8"))
                elif path == "/proof.json":     # the proof card of the task a run belongs to
                    from .proof import card
                    run = next((p[4:] for p in query.split("&") if p.startswith("run=")), "")
                    found = card(view.events, run)
                    self._send(200 if found else 404, "application/json", json.dumps(found, default=str).encode("utf-8"))
                elif path == "/events":
                    self._stream(query, once="once=1" in query)
                else:
                    self._send(404, "text/plain; charset=utf-8", b"not found")

            def _stream(self, query: str, once: bool) -> None:
                start = [p[5:] for p in query.split("&") if p.startswith("from=")]
                try:        # a browser that reconnects says where it got to; a first call may too
                    cursor = int(self.headers["Last-Event-ID"]) + 1 \
                        if "Last-Event-ID" in self.headers else int(start[0]) if start else 0
                except ValueError:
                    cursor = 0
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                try:
                    while not view._closed:
                        batch = view._since(cursor, timeout=0 if once else 10)
                        for event_id, event in batch:
                            data = json.dumps(event, default=str)
                            self.wfile.write(f"id: {event_id}\ndata: {data}\n\n".encode("utf-8"))
                            cursor = event_id + 1
                        if not batch:
                            self.wfile.write(b": waiting\n\n")
                        self.wfile.flush()
                        if once:
                            break
                except OSError:                         # the browser tab went away
                    pass

        try:
            self._server = ThreadingHTTPServer((host, port), Handler)
        except OSError as e:                # another page, or another program, is there: take any free port, `url` says which
            if e.errno != errno.EADDRINUSE or remote:       # others were given that address
                raise
            self._server = ThreadingHTTPServer((host, 0), Handler)
        self._server.daemon_threads = True
        threading.Thread(target=self._server.serve_forever, daemon=True,
                         name="liveview-server").start()
        self.url = f"http://{host}:{self._server.server_address[1]}/"
        if remote:
            self.url += f"?token={self.token}"
        if open_browser:
            webbrowser.open(self.url)
        return self.url

    def close(self) -> None:
        with self._cond:
            self._closed = True
            self._cond.notify_all()
        for slot in list(self._pending.values()):      # anyone still waiting gets a no
            slot["done"].set()
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None


SWITCH_ENV = "SARATHI_LIVE"


LEVELS = ("lite", "standard", "full")
CHECKS = ("task", "model", "system")        # what the free checks can be about


def settings(root: str | Path = ".") -> dict:
    """The project's live-view settings, read from `.sarathi`. Every one has a default.

        live on                    # the switch; off unless this line says on
        detail standard            # lite, standard, or full: sets watch, trace, and eval
        watch lite                 # or set one of them on its own line, after `detail`
        checks task system         # which checks run: task, model, system

    `SARATHI_LIVE=on|off` and `SARATHI_DETAIL=lite|standard|full` win over the file.
    """
    out = {"live": False, "watch": "standard", "trace": "standard", "eval": "standard",
           "checks": list(CHECKS)}
    try:
        lines = (Path(root) / ".sarathi").read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    for words in (line.lower().split("#")[0].replace(",", " ").split() for line in lines):
        key, rest = (words[0], words[1:]) if words else ("", [])
        if key == "live":
            out["live"] = rest == ["on"]
        elif key == "detail" and rest[:1] and rest[0] in LEVELS:
            out["watch"] = out["trace"] = out["eval"] = rest[0]
        elif key in ("watch", "trace", "eval") and rest[:1] and rest[0] in LEVELS:
            out[key] = rest[0]
        elif key == "checks":
            out["checks"] = [w for w in rest if w in CHECKS] or list(CHECKS)
    env = os.getenv(SWITCH_ENV, "").strip().lower()
    if env:
        out["live"] = env in ("on", "1", "true", "yes")
    env = os.getenv("SARATHI_DETAIL", "").strip().lower()
    if env in LEVELS:
        out["watch"] = out["trace"] = out["eval"] = env
    return out


def save_settings(root: str | Path = ".", **lines: str | None) -> Path:
    """Write settings lines to `.sarathi`, keeping the level and every other line.

    `save_settings(live="on", detail="lite", checks="task system")`. A `detail` line resets
    watch, trace, and eval, so their own lines are removed with it.
    """
    given = {k: str(v).strip().lower() for k, v in lines.items() if v is not None}
    allowed = {"live": ("on", "off"), **dict.fromkeys(("detail", "watch", "trace", "eval"), LEVELS)}
    for k, v in given.items():              # a wrong word here would silently switch things off
        words = v.split()
        if not (words and all(w in CHECKS for w in words) if k == "checks"
                else v in allowed.get(k, ())):
            raise ValueError(f"cannot save {k} {v!r} to .sarathi")
    drop = set(given) | ({"watch", "trace", "eval"} if "detail" in given else set())
    path = Path(root) / ".sarathi"
    try:
        kept = [x for x in path.read_text(encoding="utf-8").splitlines()
                if x.strip() and x.lower().split()[0] not in drop]
    except OSError:
        kept = []
    order = ("live", "detail", "watch", "trace", "eval", "checks")
    new = [f"{k} {given[k]}" for k in order if k in given]
    path.write_text("\n".join([*(kept or ["guard"]), *new]) + "\n", encoding="utf-8")
    return path


def live_switch(root: str | Path = ".") -> bool:
    """Is the live working view switched on for this project? Off unless someone said so."""
    return settings(root)["live"]


def set_live(on: bool, root: str | Path = ".") -> Path:
    """Write the switch to `.sarathi`, keeping the level on its first line."""
    return save_settings(root, live="on" if on else "off")


def step_check(view: dict) -> Verdict:
    """A free check after each tool step: is the agent failing in a row or going in circles?

    It calls no model. For a judgement of the work itself, pass a `Judge` as `monitor=`.
    """
    done = [str(d) for d in view.get("done") or []]
    name, _, last = (done[-1] if done else "").partition(" -> ")

    def flag(reason: str, suggestion: str, about: str, score: float = 0.2) -> Verdict:
        return Verdict(passed=False, score=score, reasons=[reason], suggestion=suggestion,
                       about=about)

    def both(*starts: str) -> bool:         # the last two results both start like this
        return len(done) >= 2 and all(d.partition(" -> ")[2].startswith(starts) for d in done[-2:])

    if last.startswith("DENIED"):
        return flag(f"{name} was denied and did not happen",
                    f"The {name} action was not approved, so it did not happen. Do not say it "
                    "was done. Tell the user it needs approval.", "task")
    if last.startswith("ERROR: unknown tool"):
        return flag(f"the model called an unknown tool: {name}",
                    f"There is no tool called {name}. Use only the tools you were given.",
                    "model")
    if "idempotency" in last[:60] and last.startswith("ERROR"):
        return flag(f"{name} was refused for its idempotency key",
                    "An irreversible action needs its own new idempotency_key, and the same "
                    "action must not be sent twice. Check whether it already happened.",
                    "model")
    if last.startswith("ERROR") and "is not available in the" in last:
        return flag(f"{name} is not available in this environment",
                    f"The {name} tool cannot be used here. Say so; do not work around it.",
                    "system")
    if both("ERROR: invalid arguments"):
        return flag("the model sent invalid arguments twice in a row",
                    "Your last two calls had invalid arguments. Read the tool's schema and "
                    "send values that fit it.", "model")
    if both("ERROR: tool '", '{"status":"failed"', '{"status":"environment_failure"'):
        return flag("two tool calls in a row failed",
                    "Two tool calls in a row failed. Do not repeat the same call. Try another "
                    "way, or stop and say what is blocking you.", "system")
    for size, times in ((1, 3), (2, 2), (3, 2)):    # the same block of calls, back to back
        block = done[-size:]
        if len(done) >= size * times and done[-size * times:] == block * times \
                and (size == 1 or len(set(block)) > 1):
            return flag("the same call gave the same result three times" if size == 1 else
                        f"the agent is going in a circle of {size} calls with the same results",
                        "You are repeating calls and getting the same results. Use what you "
                        "have, or stop and say what is missing.", "model", 0.3)
    if last.startswith("ERROR"):            # once is not flagged: the next call may work
        return Verdict(passed=True, score=0.7,
                       reasons=[f"{name} did not work this time; flagged if it happens again"])
    return Verdict(passed=True, score=1.0,       # the result itself is not repeated here
                   reasons=[f"step {view.get('steps', len(done))}: {name} gave nothing to flag"
                            if done else "nothing to check yet"])


def wire(agent, view: LiveView, eval: str = "standard", trace: str = "standard",  # noqa: A002
         checks: list[str] | tuple[str, ...] = CHECKS) -> LiveView:
    """Send the agent's trace to `view` and add the checks. No page is served.

    `eval`: "lite" checks each run once, when it ends. "standard" also checks after each
    tool step. "full" also asks a model to judge each step, which costs tokens: the last in
    the agent's list, because a model tends to favour its own work. `trace`: "lite" keeps arguments, results, and answers out of the events;
    "full" keeps more of each tool result. `checks` names what the free checks may flag.
    A monitor or reviewer the agent already has is kept. `checks` belongs to the view, so the
    last agent wired to a view sets it for all of them.
    """
    checks = (checks,) if isinstance(checks, str) else tuple(checks)
    if eval not in LEVELS or trace not in LEVELS or not set(checks) <= set(CHECKS):
        raise ValueError(f"eval and trace are one of {LEVELS}; checks come from {CHECKS}")
    view.review_after, view.checks = True, checks
    agent.tracer.sink = view.tee(agent.tracer.sink)
    agent.tracer.detail = trace
    if eval != "lite" and agent.monitor is None:
        judge = None
        if eval == "full" and agent.models:
            from .evals import Judge
            judge = Judge(agent.models[-1], level="process")

        def monitor(run_view: dict):
            verdict = step_check(run_view)
            if not verdict.passed and verdict.about not in view.checks:
                return True                 # this project does not ask for that check
            return judge(run_view) if judge and verdict.passed else verdict

        monitor.model = judge and judge.model   # so the audit can see who judges
        agent.monitor = monitor
    agent.reviewer = agent.reviewer or view.reviewer
    return view


def live(agent, store: str | Path | None = "runs.jsonl", port: int = 8765,
         open_browser: bool = False, root: str | Path = ".") -> LiveView | None:
    """Put `agent` on the live working view, if the project's switch is on.

    Off (the default): returns None and changes nothing, so the call can stay in the code.
    On: the trace goes to the page and to `store`, each tool step and each finished run gets
    a check, corrections wait on the page for a person, and the page can start runs. How
    much is watched, traced, and checked comes from `settings(root)`. A
    monitor or reviewer the agent already has is kept. The approver is never changed: pass
    `approver=view.approver` yourself to approve irreversible actions on the page.
    """
    cfg = settings(root)
    if not cfg["live"]:
        return None
    view = wire(agent, LiveView(store=store), cfg["eval"], cfg["trace"], cfg["checks"])
    view.detail = cfg["watch"]
    agent.tracer.default_sink = agent.tracer.default_sink and store is None
    view.attach(agent)
    view.serve(port=port, open_browser=open_browser)
    return view


def watch(trace: str | None = None, port: int = 8765, open_browser: bool = True,
          demo: str = "story", code: str | None = None) -> int:
    """The `safe-agent-harness watch` command.

    With a trace file, follow it. With none, play the built-in demo on a loop.
    """
    view = LiveView()
    url = view.serve(port=port, open_browser=open_browser)
    print(f"Live view: {url}  (Ctrl+C to stop)" + ("" if f":{port}/" in url or not port else f"  Port {port} is in use, so this is another one."))
    try:
        if trace:
            print(f"Following {trace}")
            view.follow(trace)
            while True:
                time.sleep(1)
        elif code:
            from .sessions import Watcher
            watcher = Watcher(code, view, wait=2)
            print(f"Watching {watcher.step()} coding session(s) in {watcher.folder}. "
                  "Nothing is saved and nothing leaves this machine.")
            watcher.follow(threading.Event())
        else:
            from ._demo import run_demo
            print("No trace file given: playing the demo.")
            while True:
                run_demo(view, delay=0.8, parallel=True, demo=demo)
                time.sleep(6)
    except KeyboardInterrupt:
        pass
    finally:
        view.close()
    return 0
