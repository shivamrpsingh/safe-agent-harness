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

import hmac
import json
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

from ._live_page import PAGE
from .core import _scrub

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

    @property
    def events(self) -> list[dict]:
        with self._cond:
            return list(self._events)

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

        say("decision_requested", **_scrub(data))
        slot["done"].wait(self.decide_timeout)
        self._pending.pop(key, None)
        answer = slot["answer"]
        say("decision_made", ok=bool(answer and answer.get("ok") is True),
            by="page" if answer else "timeout")
        return answer

    def approver(self, tool: str, args: dict, request=None) -> bool:
        """An approver for `Harness(approver=...)`: a person decides on the page."""
        answer = self._decide("approval", getattr(request, "trace_id", ""), tool=tool, args=args,
                              undo=getattr(request, "undo", ""))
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
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:  # noqa: N802 - name set by the standard library
                path, _, query = self.path.partition("?")
                if not self._allowed(query):
                    return self._send(403, "text/plain; charset=utf-8", b"forbidden")
                if path == "/":
                    page = PAGE.replace("__TOKEN__", view.token).replace(
                        '"__AGENTS__"', json.dumps(sorted(view._agents)).replace("<", "\\u003c"))
                    self._send(200, "text/html; charset=utf-8", page.encode("utf-8"))
                elif path == "/pending.json":
                    if not self._token(""):
                        return self._send(403, "text/plain; charset=utf-8", b"forbidden")
                    body = json.dumps({k: s["show"] for k, s in list(view._pending.items())},
                                      default=str).encode("utf-8")
                    self._send(200, "application/json", body)
                elif path == "/snapshot.json":
                    body = json.dumps(view.events, default=str).encode("utf-8")
                    self._send(200, "application/json", body)
                elif path == "/events":
                    self._stream(once="once=1" in query)
                else:
                    self._send(404, "text/plain; charset=utf-8", b"not found")

            def _stream(self, once: bool) -> None:
                try:
                    cursor = int(self.headers.get("Last-Event-ID", "-1")) + 1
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

        self._server = ThreadingHTTPServer((host, port), Handler)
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


def watch(trace: str | None = None, port: int = 8765, open_browser: bool = True) -> int:
    """The `safe-agent-harness watch` command.

    With a trace file, follow it. With none, play the built-in demo on a loop.
    """
    view = LiveView()
    url = view.serve(port=port, open_browser=open_browser)
    print(f"Live view: {url}  (Ctrl+C to stop)")
    try:
        if trace:
            print(f"Following {trace}")
            view.follow(trace)
            while True:
                time.sleep(1)
        else:
            from ._demo import run_demo
            print("No trace file given: playing the demo.")
            while True:
                run_demo(view, delay=0.8, parallel=True)
                time.sleep(6)
    except KeyboardInterrupt:
        pass
    finally:
        view.close()
    return 0
