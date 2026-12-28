"""0.3.0: the live view. A local page that shows a run as it happens."""

import json
import time
import urllib.request

import pytest
from pydantic import BaseModel

from safe_agent_harness import FakeModel, FileSink, Harness, LiveView, Tool, ToolRegistry, Tracer
from safe_agent_harness._demo import run_demo


class Order(BaseModel):
    order_id: str


def get(url):
    with urllib.request.urlopen(url, timeout=5) as r:
        return r.read().decode("utf-8")


@pytest.fixture
def view():
    v = LiveView()
    v.serve(port=0)             # port 0: the OS picks a free one
    yield v
    v.close()


def run_once(sink):
    tools = ToolRegistry([Tool("lookup", "look up", Order, lambda a: "shipped")])
    Harness([FakeModel([("lookup", {"order_id": "A1"}), "done"])], tools, tracer=Tracer(sink),
            retry_base=0).run("u", "s", "where is A1")


def test_the_view_is_a_tracer_sink_and_serves_a_page(view):
    run_once(view)
    page = get(view.url)
    assert "<title>" in page and "EventSource" in page
    kinds = [e["event"] for e in json.loads(get(view.url + "snapshot.json"))]
    assert kinds[0] == "run_start" and kinds[-1] == "run_end" and "tool_call" in kinds


def test_events_are_streamed_with_ids_so_a_browser_can_reconnect(view):
    run_once(view)
    stream = get(view.url + "events?once=1")
    assert stream.startswith("id: 0\ndata: {")
    total = stream.count("data: ")

    req = urllib.request.Request(view.url + "events?once=1", headers={"Last-Event-ID": "1"})
    with urllib.request.urlopen(req, timeout=5) as r:
        rest = r.read().decode("utf-8")
    assert rest.startswith("id: 2\n") and rest.count("data: ") == total - 2


def test_the_server_listens_on_this_machine_only(view):
    assert view.url.startswith("http://127.0.0.1:")


def test_unknown_paths_are_not_found(view):
    with pytest.raises(urllib.error.HTTPError) as e:
        get(view.url + "etc/passwd")
    assert e.value.code == 404


def test_the_view_can_pass_events_on_to_another_sink(view):
    seen = []
    run_once(view.tee(seen.append))
    assert len(seen) == len(view.events) and json.loads(seen[0])["event"] == "run_start"


def test_a_trace_file_written_by_another_process_can_be_followed(tmp_path, view):
    path = tmp_path / "trace.jsonl"
    run_once(FileSink(path))
    written = path.read_text(encoding="utf-8").splitlines()
    assert json.loads(written[0])["event"] == "run_start"

    view.follow(path, poll=0.02)
    deadline = time.time() + 5
    while len(view.events) < len(written) and time.time() < deadline:
        time.sleep(0.02)
    assert [e["event"] for e in view.events] == [json.loads(line)["event"] for line in written]


def test_a_line_that_is_not_json_is_ignored():
    v = LiveView()
    v("not json")
    v('{"event": "run_start", "trace_id": "t"}')
    assert [e["event"] for e in v.events] == ["run_start"]


def test_the_demo_shows_each_way_a_run_can_end():
    v = LiveView()
    results = run_demo(v, delay=0)
    assert [r.stop_reason for r in results] == ["completed", "completed", "stalled", "completed",
                                                "completed", "budget"]
    assert results[0].status == "ok" and "[REDACTED:email]" in results[0].answer
    assert results[1].unresolved == ["refund: approval denied"]
    assert any("outcome unknown" in item for item in results[3].unresolved)
    assert results[4].verified is True
    kinds = {e["event"] for e in v.events}
    assert {"tool_fallback", "injection_suspected", "approval_granted", "approval_denied",
            "stalled", "outcome_unknown", "verification_failed", "verification_passed"} <= kinds


def test_the_page_draws_the_agents_and_lists_what_each_is_about_to_do(view):
    page = get(view.url)
    assert "fleetView" in page and "is about to do" in page
    # the layer diagram: who asks, the harness, the agents, the loop, the tools
    for layer in ("1 Who asks", "2 Harness", "3 Agents", "4 Loop", "5 Tools"):
        assert layer in page
    assert "drawMap" in page
    scene = get(view.url + "scene.js")                   # the 3D scene is fetched when asked for
    assert '<canvas id="scene"' in scene
    assert "prefers-reduced-motion" in page              # nothing moves for those who ask


def test_the_demo_can_run_its_agents_side_by_side():
    v = LiveView()
    results = run_demo(v, delay=0, parallel=True)
    assert sorted(r.stop_reason for r in results) == ["budget", "completed", "completed",
                                                      "completed", "completed", "stalled"]
    starts = [e for e in v.events if e["event"] == "run_start"]
    assert {e["agent"] for e in starts} == {"support", "billing", "tracker", "payments", "fixer",
                                            "batch"}
    assert any(e.get("planned") for e in v.events if e["event"] == "model_step")
