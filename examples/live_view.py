"""P9: watch the support agent live in your browser.

    python examples/live_view.py            # scripted run, no API key
    python examples/live_view.py --live "Refund order A1, it arrived broken"

Opens http://127.0.0.1:8765/ and plays the run slowly enough to follow. To watch your own
agent, do the same three lines: make a LiveView, serve it, and pass it to the Tracer.
"""
import sys
import time

from support_agent import OFFLINE_SCRIPT, build

from safe_agent_harness import AnthropicClient, FakeModel, LiveView, Tracer

if __name__ == "__main__":
    view = LiveView()
    print("Live view:", view.serve(open_browser=True))

    def paced(line: str) -> None:       # slow the scripted run down so each step can be seen
        view(line)
        time.sleep(0.8)

    if "--live" in sys.argv:
        task = sys.argv[-1] if len(sys.argv) > 2 else "Order A1 arrived broken, please refund it."
        agent = build([AnthropicClient("claude-sonnet-5")])
        agent.tracer = Tracer(view)
    else:
        task = "Order A1 arrived broken, please refund it."
        agent = build([FakeModel(OFFLINE_SCRIPT)])
        agent.tracer = Tracer(paced)

    time.sleep(2)                       # give the browser tab a moment to connect
    print("\nANSWER:", agent.run(user_id="u1", session_id="s1", task=task))
    input("\nPress Enter to stop the live view.")
    view.close()
