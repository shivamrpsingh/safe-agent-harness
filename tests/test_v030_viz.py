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


def test_the_history_loads_in_one_compressed_download_and_the_stream_carries_on_from_it(view):
    import gzip as gz
    import urllib.request

    for n in range(40):
        view(json.dumps({"event": "run_start", "trace_id": f"t{n}", "task": "a task that repeats", "ts": 1.0}))
    ask = urllib.request.Request(view.url + "snapshot.json?ids=1", headers={"Accept-Encoding": "gzip"})
    with urllib.request.urlopen(ask) as res:
        packed = res.read()
        assert res.headers["Content-Encoding"] == "gzip"
    past = json.loads(gz.decompress(packed))
    assert past["base"] == 0 and len(past["events"]) == 40
    assert len(packed) < len(json.dumps(past)) / 4                   # far smaller on the wire
    with urllib.request.urlopen(view.url + "snapshot.json") as res:   # as before for other callers
        assert res.headers["Content-Encoding"] is None and len(json.loads(res.read())) == 40

    view(json.dumps({"event": "run_end", "trace_id": "t0", "status": "ok", "ts": 2.0}))
    with urllib.request.urlopen(view.url + "events?once=1&from=40") as res:
        sent = res.read().decode()
    assert sent.count("data: ") == 1 and "id: 40" in sent and "run_end" in sent
    with urllib.request.urlopen(view.url + "events?once=1") as res:   # no place given: everything
        assert res.read().decode().count("data: ") == 41


def test_the_page_plays_the_work_in_order_and_says_when_it_is_a_replay(view):
    import urllib.request

    with urllib.request.urlopen(view.url) as res:
        page = res.read().decode()
    for needed in ("function flowStep", "hopsOf(", "the last run of ", " so far", 'id="motionBtn"',
                   "loop:model>checks", 'snapshot.json" + query("ids=1")'):
        assert needed in page
    with urllib.request.urlopen(view.url + "scene.js") as res:
        assert "flow.hop" in res.read().decode()


def test_the_history_download_and_the_stream_agree_after_old_events_are_dropped():
    v = LiveView(keep=5)
    v.serve(port=0)
    try:
        for n in range(12):
            v(json.dumps({"event": "run_start", "trace_id": f"t{n}", "ts": 1.0}))
        past = json.loads(get(v.url + "snapshot.json?ids=1"))
        assert past["base"] == 7 and [e["trace_id"] for e in past["events"]] == [f"t{n}" for n in range(7, 12)]
        nxt = past["base"] + len(past["events"])
        v(json.dumps({"event": "run_end", "trace_id": "t11", "ts": 2.0}))
        assert get(v.url + f"events?once=1&from={nxt}").count("data: ") == 1      # only what is new
        assert get(v.url + "events?once=1&from=nonsense").count("data: ") == 5    # a bad place: everything held
        # a browser that reconnects says where it got to, and that wins over the address
        ask = urllib.request.Request(v.url + "events?once=1&from=0", headers={"Last-Event-ID": str(nxt - 1)})
        with urllib.request.urlopen(ask, timeout=5) as r:
            assert r.read().decode().count("data: ") == 1
    finally:
        v.close()


NODE = __import__("shutil").which("node")
STUBS = """
const REDUCED = false, detail = "standard", saved = () => "", source = (r) => r.source || "code";
const note = { textContent: "" }, document = { hidden: false, getElementById: () => note };
const runs = new Map(), played = [], map = { focus: null, d: { has: () => true } };
let queued = false; const drawSoon = () => {}, travel = (key, back, dur, replay) => played.push({ key, back, replay });
const setTimeout = () => 1, clearTimeout = () => {};
"""


def flow_js(script: str) -> dict:
    """Run the page's own sequencer in Node, with the browser stubbed out."""
    import subprocess

    from safe_agent_harness._live_page import PAGE
    code = PAGE[PAGE.index("const flow = {"):PAGE.index("function flowKick()")]
    out = subprocess.run([NODE, "-e", STUBS + code + script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.skipif(not NODE, reason="needs Node to run the page's script")
def test_the_flow_plays_only_what_happened():
    got = flow_js("""
      const r = { id: "a", agent: "refunds" }, keys = (events) => { const st = {}; return events.flatMap((e) => hopsOf(r, e, st, true).map((x) => x[0] + (x[1] ? "<" : ">"))); };
      console.log(JSON.stringify({
        done: keys([{ event: "run_start" }, { event: "model_step", tool_calls: ["lookup"] }, { event: "tool_call", tool: "lookup" },
                    { event: "tool_result", tool: "lookup" }, { event: "model_step" }, { event: "run_end", status: "ok" }]),
        denied: keys([{ event: "run_start" }, { event: "model_step", tool_calls: ["refund"] }, { event: "approval_denied", tool: "refund" },
                      { event: "model_step", tool_calls: ["refund"] }, { event: "run_end", status: "stopped" }]),
        resumed: keys([{ event: "run_resumed" }]),
        other: hopsOf(r, { event: "tool_call", tool: "refund" }, {}, false),
      }));""")
    assert got["done"] == ["s>h:code>", "h>a:refunds>", "a>loop>", "loop:model>gate>", "loop:gate>tool>", "loop>t:lookup>",
                           "loop>t:lookup<", "loop:tool>checks>", "loop:back>", "loop:model>checks>",
                           "loop:checks>answer>", "a>loop<", "h>a:refunds<", "s>h:code<"]
    # stopped at the gate: back from the gate, no tool, no trip round the loop, and no answer
    assert got["denied"] == ["s>h:code>", "h>a:refunds>", "a>loop>", "loop:model>gate>", "loop:model>gate<",
                             "a>loop<", "h>a:refunds<", "s>h:code<"]
    assert got["resumed"] == ["h>a:refunds>", "a>loop>"]            # nobody asked again
    assert got["other"] == []                                       # the loop drawn is another run's


@pytest.mark.skipif(not NODE, reason="needs Node to run the page's script")
def test_a_replay_stays_with_its_run_and_a_live_step_names_its_own_run():
    got = flow_js("""
      const ev = [{ event: "run_start" }, { event: "model_step", tool_calls: ["refund"] }, { event: "tool_call", tool: "refund" },
                  { event: "tool_result", tool: "refund" }, { event: "model_step" }, { event: "run_end", status: "ok" }];
      runs.set("a", { id: "a", agent: "alpha", status: "ok", events: ev });
      runs.set("b", { id: "b", agent: "beta", status: "ok", events: [{ event: "run_start" }, { event: "run_end", status: "stopped" }] });
      const out = {};
      map.focus = "a"; flowStep(); flowStep(); flowStep();          // the pause, then two hops of a's replay
      out.first = played.map((p) => p.key + ":" + p.replay); out.noteA = note.textContent;
      map.focus = "b"; played.length = 0; flowStep();               // the reader clicks another agent
      out.afterClick = played.length; out.left = flow.hops.length;
      flowStep(); flowStep(); flowStep();
      out.second = played.map((p) => p.key); out.noteB = note.textContent; out.runB = flow.hop.run;
      // something happens in run a while b is in focus: it is live, it is a's, and b's replay carries on after it
      flow.live = true; played.length = 0; mapEvent(runs.get("a"), { event: "model_step", ts: 0 }); flowStep();
      out.live = played.map((p) => p.key + ":" + p.replay); out.liveRun = flow.hop.run; out.noteLive = note.textContent;
      flowStep(); out.then = flow.hop.replay + ":" + flow.hop.run;
      flow.paused = true; flowStep(); out.paused = [flow.hops.length, flow.events.length, note.textContent];
      console.log(JSON.stringify(out));""")
    assert got["first"] == ["s>h:code:true", "h>a:alpha:true"] and got["noteA"] == "Replaying the last run of alpha"
    assert got["afterClick"] == 0 and got["left"] == 0              # none of a's steps on b's diagram
    assert got["second"] == ["s>h:code", "h>a:beta"] and got["runB"] == "b"
    assert got["noteB"] == "Replaying the last run of beta"
    assert got["live"] == ["h>a:alpha:false"] and got["liveRun"] == "a" and got["noteLive"] == "Live"
    assert got["then"] == "true:b"
    assert got["paused"] == [0, 0, "Motion is off"]
