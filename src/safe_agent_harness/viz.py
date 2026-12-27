"""P9: watch a run as it happens.

`LiveView` is a tracer sink with a small web server behind it. Point a harness at it and
open the page: it shows every agent around the harness, what each is about to do, where
the run is in the pipeline, each step in a plain sentence, how much of the budget is used,
and why the run stopped.

    from safe_agent_harness import Harness, LiveView, Tracer

    view = LiveView()
    print(view.serve())                              # http://127.0.0.1:8765/
    agent = Harness(models, tools, tracer=Tracer(view))

The server listens on this machine only. Trace events carry tool arguments and results, so
do not put it on a public address. Standard library only.
"""

from __future__ import annotations

import json
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

from ._live_page import PAGE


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

    def __init__(self, keep: int = 20_000):
        self.keep = keep
        self.url = ""
        self._events: list[dict] = []
        self._base = 0                      # id of the first event still held
        self._cond = threading.Condition()
        self._server: ThreadingHTTPServer | None = None
        self._closed = False

    # ---------- as a tracer sink
    def __call__(self, line: str) -> None:
        try:
            event = json.loads(line)
        except (TypeError, ValueError):
            return
        if not isinstance(event, dict):
            return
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

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:        # keep the terminal quiet
                pass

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
                if path == "/":
                    self._send(200, "text/html; charset=utf-8", PAGE.encode("utf-8"))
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
        if open_browser:
            webbrowser.open(self.url)
        return self.url

    def close(self) -> None:
        with self._cond:
            self._closed = True
            self._cond.notify_all()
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
