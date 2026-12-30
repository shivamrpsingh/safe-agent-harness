"""Serves the three figures on this machine, with the live view's events so they can show your own agents.

    safe-agent-harness watch --code . --port 8770 --no-browser      (in one terminal)
    python prototypes/figures/serve.py [port 8771] [live view 8770]  (in another)
"""
import http.server
import sys
import urllib.request
from pathlib import Path

PORT, LIVE = (int(x) for x in (sys.argv[1:] + ["8771", "8770"][len(sys.argv) - 1:]))


class Page(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a):
        super().__init__(*a, directory=str(Path(__file__).parent))

    def log_message(self, *a):
        pass

    def ours(self):          # another site that points its name at this machine is refused
        return self.headers.get("Host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

    def do_HEAD(self):
        if not self.ours():
            return self.send_error(403)
        if self.path != "/events":
            return super().do_HEAD()
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        if not self.ours():
            return self.send_error(403)
        if self.path != "/events":
            return super().do_GET()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{LIVE}/events") as r:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for line in r:
                    self.wfile.write(line)
                    self.wfile.flush()
        except OSError:      # the live view is not running, or the page was closed
            pass


if __name__ == "__main__":
    print(f"http://127.0.0.1:{PORT}/")
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Page).serve_forever()
