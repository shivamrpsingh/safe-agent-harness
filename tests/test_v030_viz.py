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
    results = run_demo(v, delay=0, demo="endings")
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
    assert "FIGURES" in get(view.url + "figures.js")      # and the figures after it
    assert '<canvas id="scene"' in scene
    assert "prefers-reduced-motion" in page              # nothing moves for those who ask


def test_the_demo_can_run_its_agents_side_by_side():
    v = LiveView()
    results = run_demo(v, delay=0, parallel=True, demo="endings")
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
const runs = new Map(), played = [], map = { focus: null, d: { has: () => true }, up: {}, alias: {} };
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


def test_the_3d_scene_has_a_drawing_for_every_event_kind(monkeypatch):
    from safe_agent_harness import _live_scene, selfeval

    assert selfeval.scene_gaps() == []
    monkeypatch.setattr(_live_scene, "SCENE", _live_scene.SCENE.replace('stalled: "stop",', ""))
    assert selfeval.scene_gaps() == ["stalled"]                  # a kind without a drawing is caught


@pytest.mark.skipif(not NODE, reason="needs Node to run the page's script")
def test_the_scene_loads_beside_the_page_and_names_only_drawings_it_has(tmp_path):
    import subprocess

    from safe_agent_harness._live_page import PAGE
    from safe_agent_harness._live_scene import SCENE
    # both scripts share one scope in the browser: a name declared twice would stop the scene loading
    both = tmp_path / "both.js"
    both.write_text(PAGE[PAGE.index("<script>") + 8:PAGE.index("</script>")] + SCENE.replace('"use strict";', ""))
    out = subprocess.run([NODE, "--check", str(both)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr

    table = SCENE[SCENE.index("const ICON = {"):SCENE.index("function svgIcon")]
    out = subprocess.run([NODE, "-e", table + """
      const r = { risks: { pay: "irreversible" }, events: [{}, { direction: "down" }] };
      const named = [...Object.values(KIND), ...Object.values(STAGE), ...LEGEND.map((x) => x[0])];
      console.log(JSON.stringify({
        missing: named.filter((name) => !ICON[name]),
        unexplained: [...new Set(Object.values(KIND))].filter((name) => !LEGEND.some((x) => x[0] === name)),
        tools: [iconOf({ ev: "tool_call", risk: "write" }, r), iconOf({ ev: "tool_call", tool: "pay" }, r), iconOf({ ev: "tool_call" }, r)],
        ends: [iconOf({ ev: "run_end", kind: "good" }, r), iconOf({ ev: "run_end", kind: "bad" }, r)],
        checks: [iconOf({ ev: "eval", kind: "good" }, r), iconOf({ ev: "eval", kind: "warn" }, r), iconOf({ ev: "tool_result", kind: "bad" }, r)],
        moved: iconOf({ ev: "model_routed", n: 2 }, r), unknown: iconOf({ ev: "something_new" }, r),
      }));"""], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["missing"] == [] and got["unexplained"] == []        # every icon exists, and the legend explains it
    assert got["tools"] == ["write", "bolt", "read"]               # a tool is drawn by what it can do
    assert got["ends"] == ["answer", "stop"] and got["checks"] == ["check", "flag", "no"]
    assert got["moved"] == "down" and got["unknown"] == "dot"


@pytest.mark.skipif(not NODE, reason="needs Node to run the page's script")
def test_a_step_remembers_the_event_that_made_it():
    got = flow_js("""
      const row = eval(PAGE_ROW);
      const r = { rows: [], events: [{}, {}, {}], turn: 2, t0: 10 };
      row(r, { event: "tool_call", tool: "refund", risk: "irreversible", ts: 12.5 }, "info", "Running refund");
      console.log(JSON.stringify(r.rows[0]));""".replace("PAGE_ROW", json.dumps("(" + _row_source() + ")")))
    assert (got["ev"], got["tool"], got["risk"], got["n"], got["turn"], got["t"]) == ("tool_call", "refund", "irreversible", 3, 2, 2.5)


def _row_source() -> str:
    from safe_agent_harness._live_page import PAGE
    return PAGE[PAGE.index("function row(r, e, kind"):PAGE.index("function at(r, stage")].strip()


@pytest.mark.skipif(not NODE, reason="needs Node to run the page's script")
def test_every_event_kind_belongs_to_one_stage_of_the_flow():
    import subprocess

    from safe_agent_harness._live_scene import SCENE
    table = SCENE[SCENE.index("const ICON = {"):SCENE.index("function tally")]
    out = subprocess.run([NODE, "-e", table + """
      console.log(JSON.stringify({
        unplaced: Object.keys(KIND).filter((k) => !FLOW.some((f) => f[3].includes(k))),
        twice: FLOW.flatMap((f) => f[3]).filter((k, i, all) => all.indexOf(k) !== i),
        icons: FLOW.map((f) => f[2]).filter((name) => !ICON[name]),
        answer: [stageOf("output_blocked"), stageOf("tool_skipped"), stageOf("something_new")] }));"""],
        capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["unplaced"] == [] and got["twice"] == [] and got["icons"] == []
    assert got["answer"] == ["checks", "tools", "model"]      # a check on the answer is a check; a tool not run is about tools


SCENE_RUN = """
const ev = (id, event, more) => onEvent({ trace_id: id, event, ts: nowS(), ...more });
sceneOn = true; detail = "full";
const tools = [{ name: "lookup", risk: "read" }, { name: "refund", risk: "irreversible" }], out = {};
const step = (id, n, calls) => ev(id, "model_step", { step: n, tokens: 10 * n, dollars: 0.01 * n, model: "m", tool_calls: calls || [] });
// a: lookup worked once, was asked for again while paused, and a paused model was passed over
ev("a", "run_start", { agent: "alpha", task: "look", tools, user: "live-view" });
step("a", 1, ["lookup"]); ev("a", "tool_call", { tool: "lookup", risk: "read" }); ev("a", "tool_result", { tool: "lookup", status: "ok" });
step("a", 2, ["lookup"]); ev("a", "tool_skipped", { tool: "lookup" }); ev("a", "tool_failed", { tool: "lookup", error: "paused" });
ev("a", "model_skipped", { model: "big" }); step("a", 3);
ev("a", "run_end", { status: "ok", stop_reason: "completed", steps: 3, tokens: 30, dollars: 0.03 });
// b: handed over by a, asked for a refund, and an approver that is not this page has not answered
ev("b", "run_start", { agent: "beta", task: "pay it back.", tools, user: "live-view", parent: "a" });
step("b", 1, ["refund"]); ev("b", "approval_requested", { tool: "refund" });
frames(120);                                   // the opening plays out
const told = (id) => ({ story: storyOf(runs.get(id)), flow: Object.fromEntries(flowOf(runs.get(id)).map((f) => [f.id, f.tone + ": " + f.text])) });
out.focus = map.focus; out.a = told("a"); out.b = told("b"); out.nan = bad.length;
out.state = document.getElementById("traceState").textContent;
out.lanes = document.getElementById("lanes").children.map((x) => x.children[0].textContent + "|" + x.children[0].className);
out.quiet = scene.hits.filter((s) => s.quiet).length;
out.beads = scene.hits.filter((s) => s.bead !== undefined && s.id !== map.focus).length;   // a closed ring has no step to hit
// point at the other run: it lifts, and no second dial opens beside the one on stage
const run = scene.hits.find((s) => s.id === "a" && !s.quiet && s.bead === undefined && !s.tool);
scene.px = run.x; scene.py = run.y; scene.inside = true; drawSoon();
let flips = 0, last = "";
for (let i = 0; i < 240; i++) { frame(); const cur = JSON.stringify(scene.hover && [scene.hover.id, scene.hover.bead]); if (i > 80 && cur !== last) flips++; last = cur; }
out.hover = { flips, open: scene.glow.get("alpha"), lift: scene.lift.get("alpha"), beads: scene.hits.filter((s) => s.bead !== undefined && s.id === "a").length };
scene.inside = false; scene.px = scene.py = -99; scene.hover = null; drawSoon(); frames(60);
// pause: nothing draws by itself, and a run that starts is drawn at its seat at once
flow.paused = true; drawSoon(); frames(30); out.pausedFrames = frames(200);
// a run held in focus is let go when the scene is hidden
flow.paused = false; scene.pick("a"); frames(3); out.held = map.run;
detail = "lite"; render(); frames(3); out.heldInLite = map.run;
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not NODE, reason="needs Node to run the page's script")
def test_the_scene_draws_real_events_and_says_only_what_they_support(tmp_path):
    import subprocess

    from safe_agent_harness._live_page import PAGE
    from safe_agent_harness._live_scene import SCENE
    (tmp_path / "page.js").write_text(PAGE[PAGE.index("<script>") + 8:PAGE.index("</script>")], encoding="utf-8")
    (tmp_path / "scene.js").write_text(SCENE, encoding="utf-8")
    (tmp_path / "run.js").write_text(SCENE_RUN, encoding="utf-8")
    harness = __import__("pathlib").Path(__file__).with_name("scene_harness.js")
    out = subprocess.run([NODE, str(harness), *(str(tmp_path / n) for n in ("page.js", "scene.js", "run.js"))],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout.strip().splitlines()[-1])
    assert got["nan"] == 0 and got["focus"] == "b"
    a, b = got["a"], got["b"]
    # the one call worked: the second was never run, and no backup answered
    assert a["flow"]["tools"] == "warn: 1 call, 1 skipped" and a["flow"]["model"].startswith("warn: 3 turns, Model big is paused")
    assert "A paused tool was not run." in a["story"] and "failed" not in a["story"] and "backup" not in a["story"]
    assert a["story"].endswith("Completed.") and a["flow"]["end"] == "good: Completed"
    # asked for is not ran, and a run that waits is not told as working or ended
    assert b["flow"]["tools"] == "info: none used" and b["flow"]["gate"] == "wait: waiting for an approval"
    assert b["flow"]["end"] == "info: waiting" and b["flow"]["ask"] == "info: alpha"
    assert b["story"] == "alpha handed this to beta: \u201cpay it back.\u201d In one turn it ran no tool. It is waiting for an approval now."
    assert got["state"].startswith("Waiting for an approval.")
    assert got["lanes"][:2] == ["alpha|lname", "beta|lname child"]        # the run handed over sits under its caller
    assert got["quiet"] >= 1 and got["beads"] == 0
    assert got["hover"]["flips"] == 0 and got["hover"]["lift"] > 0.9 and got["hover"]["open"] == 0 and got["hover"]["beads"] == 0
    assert got["pausedFrames"] == 0
    assert got["held"] == "a" and got["heldInLite"] == ""


MAP_RUN = """
const ev = (id, event, more) => onEvent({ trace_id: id, event, ts: nowS(), ...more });
const out = {}, cc = { user: "you", source: "Claude Code", tools: [] };
ev("s", "run_start", { agent: "fix tax rounding", task: "fix it", ...cc });
ev("s", "model_step", { step: 1, tokens: 10, model: "claude-fable-5-2", tool_calls: ["Agent"] });
ev("k1", "run_start", { agent: "Map the code", task: "map", parent: "s", ...cc });
ev("k1", "model_step", { step: 1, tokens: 5, model: "us.anthropic.claude-haiku-5-5-20260101-v1:0", tool_calls: ["Grep"] });
ev("k1", "tool_call", { tool: "Grep", risk: "read" });
ev("k2", "run_start", { agent: "Review the fix", task: "review", parent: "s", ...cc });
ev("k2", "model_step", { step: 1, tokens: 5, model: "claude-opus-5-6", tool_calls: [] });
ev("k2", "run_end", { status: "ok", stop_reason: "completed", steps: 1, tokens: 5, dollars: 0 });
frames(120);
const text = (k) => { const n = map.nodes.get(k); return n ? n.children.map((c) => c.textContent).join("|") : null; };
out.focus = runs.get(map.focus).agent;
out.nodes = [...map.nodes.keys()].sort();
out.links = [...map.links.keys()].sort();
out.hub = text("harness"); out.kid = text("a:Map the code"); out.done = text("a:Review the fix");
out.pill = text("m:us.anthropic.claude-haiku-5-5-20260101-v1:0");
out.up = map.up; out.loop = ["model", "gate", "tool", "checks", "answer"].filter((k) => map.nodes.has("loop:" + k));
out.tool = text("t:Grep"); out.band = document.getElementById("mapHubName").textContent;
map.model = "claude-opus-5-6"; render(); frames(4);
out.dim = out.nodes.filter((k) => k.startsWith("a:") && map.nodes.get(k).className.includes("off"));
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not NODE, reason="needs Node to run the page's script")
def test_a_coding_swarm_is_drawn_as_a_tree_with_its_models_and_no_guards_it_does_not_have(tmp_path):
    import subprocess

    from safe_agent_harness._live_page import PAGE
    from safe_agent_harness._live_scene import SCENE
    (tmp_path / "page.js").write_text(PAGE[PAGE.index("<script>") + 8:PAGE.index("</script>")], encoding="utf-8")
    (tmp_path / "scene.js").write_text(SCENE, encoding="utf-8")
    (tmp_path / "run.js").write_text(MAP_RUN, encoding="utf-8")
    harness = __import__("pathlib").Path(__file__).with_name("scene_harness.js")
    out = subprocess.run([NODE, str(harness), *(str(tmp_path / n) for n in ("page.js", "scene.js", "run.js"))],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout.strip().splitlines()[-1])
    # layer 2 is the coding tool and one node for each model, not the harness's guards
    assert got["band"] == "2 Tool" and got["hub"].startswith("Claude Code|")
    assert not [k for k in got["nodes"] if k.startswith("g:")]
    assert got["pill"] == "haiku-5-5|1 agent, 1 working|"                   # no vendor path, date or build in the name
    # each agent says what it is doing and which model it is on; one that is done says so
    assert got["kid"] == "Map the code|Grep|haiku-5-5" and got["done"] == "Review the fix|\u2713 done|opus-5-6"
    # sub-agents sit in one frame under the agent that started them, with one link into it; their events travel along it
    assert {"group:fix tax rounding", "kids:fix tax rounding", "h>a:fix tax rounding"} <= set(got["links"])
    assert not [k for k in got["links"] if k.startswith(("call:", "h>a:Map", "h>a:Review"))]
    assert got["up"]["Map the code"] == "kids:fix tax rounding"
    # a session file says nothing of a gate or of checks: the loop has neither, and a tool is only "used"
    assert got["loop"] == ["model", "tool", "answer"] and got["tool"] == "Grep|used 1\u00d7|"
    # picking a model dims the agents that are not on it
    assert got["dim"] == ["a:Map the code", "a:fix tax rounding"]


CAST_RUN = """
const ev = (id, event, more) => onEvent({ trace_id: id, event, ts: nowS(), ...more });
sceneOn = true;
const cc = { user: "you", source: "Claude Code", tools: [] }, out = {};
ev("lead", "run_start", { agent: "lead", task: "all of it", ...cc });
for (let i = 0; i < 9; i++) {
  ev("k" + i, "run_start", { agent: "worker " + i, task: "part " + i, parent: "lead", ...cc });
  if (i < 4) ev("k" + i, "run_end", { status: "ok", stop_reason: "completed", steps: 1, tokens: 1, dollars: 0 });
}
ev("k0b", "run_start", { agent: "worker 0", task: "again", parent: "lead", ...cc });    // the same agent, a second run
for (let i = 0; i < 20; i++) { ev("k8", "model_step", { step: i + 1, tokens: i, model: "m", tool_calls: ["Read"] });
  ev("k8", "tool_call", { tool: "Read", risk: "read" }); ev("k8", "tool_result", { tool: "Read", status: "ok" }); }
frames(200);
const spheres = () => scene.hits.filter((s) => s.id && !s.quiet && s.bead === undefined && !s.tool);
// the least room between two spheres, and between a sphere and the open dial's owner, at every turn of the wheel
const gap = () => { const s = spheres(); let least = 1e9; s.forEach((p, i) => s.slice(i + 1).forEach((q) => { least = Math.min(least, Math.hypot(p.x - q.x, p.y - q.y) - p.r - q.r); })); return least; };
out.agents = scene.cast.map((c) => c.r.agent); out.ids = scene.cast.map((c) => c.r.id); out.of = scene.agents;
out.beads = scene.hits.filter((s) => s.bead !== undefined).length;
scene.pick("lead"); frames(200);
ev("lead", "run_end", { status: "ok", stop_reason: "completed", steps: 1, tokens: 1, dollars: 0 });
out.held = map.focus; out.front = spheres().sort((p, q) => q.y - p.y)[0].id;
out.gaps = [];
scene.drag = { yaw: 0 };                       // the reader holds the wheel and turns it all the way round
for (let i = 0; i < 24; i++) { scene.yaw += Math.PI / 12; drawSoon(); frames(2); out.gaps.push(Math.round(gap())); }
scene.yaw += 0.5; scene.drag = null; scene.settle = true; drawSoon(); frames(300);
const near = spheres().sort((p, q) => q.y - p.y)[0];
out.settled = [near.id === map.focus, scene.glow.get(runs.get(map.focus).agent)];
// picking an agent that has no seat gives it one and brings that one forward; its next run stays there
const spare = [...runs.values()].find((r) => r.status === "ok" && r.agent !== "lead" && !scene.cast.some((c) => c.r.agent === r.agent));
scene.pick(spare.id); frames(250);
const front = () => spheres().sort((p, q) => q.y - p.y)[0];
out.spare = [front().id === spare.id, scene.glow.get(spare.agent) > 0.95];
ev("again", "run_start", { agent: spare.agent, task: "more", parent: "lead", ...cc }); map.run = "again"; render();
out.stays = [];
for (let i = 0; i < 120; i++) { frame(); out.stays.push(front().id === "again" && front().r > 30); }
out.stays = out.stays.every(Boolean);
// one that waits for an approver elsewhere, and one that has just failed, keep a seat while nine newer ones work
ev("w", "run_start", { agent: "waiter", task: "t", tools: [] }); ev("w", "approval_requested", { tool: "x" });
ev("f", "run_start", { agent: "failer", task: "t", tools: [] }); ev("f", "run_end", { status: "failed", stop_reason: "error", steps: 1, tokens: 1, dollars: 0 });
for (let i = 0; i < 9; i++) ev("n" + i, "run_start", { agent: "new " + i, task: "t", tools: [] });
frames(60); const sat = scene.cast.map((c) => c.r.agent);
out.lanes = document.getElementById("lanes").children.length;
out.need = [sat.includes("waiter"), sat.includes("failer"), scene.hits.find((x) => x.id === "w" && !x.quiet).title];
out.nan = bad.length;
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not NODE, reason="needs Node to run the page's script")
def test_the_scene_seats_agents_not_runs_and_keeps_them_apart_at_every_turn(tmp_path):
    import subprocess

    from safe_agent_harness._live_page import PAGE
    from safe_agent_harness._live_scene import SCENE
    (tmp_path / "page.js").write_text(PAGE[PAGE.index("<script>") + 8:PAGE.index("</script>")], encoding="utf-8")
    (tmp_path / "scene.js").write_text(SCENE, encoding="utf-8")
    (tmp_path / "run.js").write_text(CAST_RUN, encoding="utf-8")
    harness = __import__("pathlib").Path(__file__).with_name("scene_harness.js")
    out = subprocess.run([NODE, str(harness), *(str(tmp_path / n) for n in ("page.js", "scene.js", "run.js"))],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout.strip().splitlines()[-1])
    # ten agents, eleven runs: eight seats, no agent twice, everyone at work seated, and the newest run of an agent
    assert len(got["agents"]) == 8 == len(set(got["agents"])) and got["of"] == 10
    assert {"lead", *(f"worker {i}" for i in (0, 4, 5, 6, 7, 8))} <= set(got["agents"]) and "k0b" in got["ids"] and "k0" not in got["ids"]
    assert 0 < got["beads"] <= 13                       # twenty turns, and only the latest steps are on the dial
    assert got["held"] == "lead" == got["front"]        # the oldest run can be chosen, stays chosen and comes to the front
    assert min(got["gaps"]) > 0                         # no sphere touches another, however the wheel is turned
    assert got["settled"][0] and got["settled"][1] > 0.95 and got["nan"] == 0      # let go, the nearest agent takes the stage
    assert got["spare"] == [True, True]                 # an agent that had no seat can be chosen, and it is the one that comes forward
    assert got["stays"]                                 # its next run is there at once, at full size, and does not leave the front
    assert got["lanes"] >= 8                            # and everyone on the wheel has a lane in the timeline
    assert got["need"] == [True, True, "waiter: Waiting for an approval"]          # who needs a person is never crowded out


FIGURE_RUN = r"""
{
const F = FIGURES, w = F.newWorld();
const ev = (id, event, more) => F.fold(w, { trace_id: id, event, ...more }, 0), file = (n) => [...w.files.values()].find((f) => f.name === n);
ev("a", "run_start", { agent: "lead", task: "Fix the tax" });
ev("a", "tool_call", { tool: "Bash", check: true, args: { description: "Run the tests" } });
ev("a", "tool_call", { tool: "Bash", args: { description: "two" } });
ev("a", "tool_call", { tool: "Edit", args: { file_path: "x/y.py" } });
ev("a", "tool_result", { tool: "Edit", status: "failed" });
const unchanged = file("y.py").changed;                       // an edit that failed changed nothing
ev("a", "tool_result", { tool: "Bash", status: "ok", check: "failed" });      // "pytest | tail" ends well and still failed
ev("a", "tool_result", { tool: "Bash", status: "ok", files: ["/p/x/tax.py"] });
const states = w.runs.map((r) => r.state), byShell = file("tax.py").changed, early = file("tax.py").checked;
ev("a", "tool_call", { tool: "Bash", check: true, args: { description: "again" } }); ev("a", "tool_result", { tool: "Bash", status: "ok", check: "" });
const unsure = file("tax.py").checked; states.push(w.runs[2].state);                       // nobody said it passed
ev("a", "tool_call", { tool: "Bash", check: true, args: { description: "again" } }); ev("a", "tool_result", { tool: "Bash", status: "ok", check: "passed" });
const proven = file("tax.py").checked;
const c = (id, event, more) => ev("a", event, { tool: "Bash", call_id: id, ...more }), ticks = [];
c("1", "tool_call", { check: true, args: { description: "tests" } }); c("2", "tool_call", { args: { description: "list" } });
c("2", "tool_result", { status: "ok" }); ticks.push(w.runs.slice(-2).map((r) => r.state).join());                  // the later call is answered first
ev("a", "tool_call", { tool: "Edit", args: { file_path: "x/late.py" } }); ev("a", "tool_result", { tool: "Edit", status: "ok" });
c("1", "tool_result", { status: "ok", check: "passed" }); ticks.push(file("late.py").checked);                       // changed after the check began
c("3", "tool_call", { check: true, args: {} }); c("3", "tool_result", { status: "ok", check: "failed" }); ticks.push(file("tax.py").checked);
ev("a", "tool_call", { tool: "TaskCreate", args: { description: "Write tests" } }); ev("a", "tool_result", { tool: "TaskCreate", status: "ok" }); ticks.push(file("tax.py").checked);
ev("a", "tool_call", { tool: "run_tests", args: {} }); ev("a", "tool_result", { tool: "run_tests", status: "environment_failure" }); ticks.push(w.runs.at(-1).state, file("tax.py").checked);
ev("b", "run_start", { agent: "helper", task: "Look", parent: "a" }); ev("a", "run_end", { status: "ok", answer: "Fixed" });
const waiting = [w.over, w.agents.get("a").doing]; ev("b", "tool_call", { tool: "AskUserQuestion", args: {} }); const wants = w.wants;
ev("b", "tool_result", { tool: "AskUserQuestion", status: "ok" }); ev("b", "run_end", { status: "ok" });
const over = [w.over, w.wants, w.answer];

// the page's own runs: every figure draws them, an open question is told at once, and a replay ends where the task is
const send = (id, event, more) => onEvent({ trace_id: id, ts: nowS(), event, ...more });
showScene(true); document.getElementById("fig").clientWidth = 900;
send("m", "run_start", { agent: "main", task: "Do it <b>now</b>", source: "code", env: "dev" });
send("n", "run_start", { agent: "second", task: "Part", parent: "m" }); send("m", "model_step", { model: "some-model", step: 1, tokens: 10, context: 52000 });
send("m", "tool_call", { tool: "Edit", risk: "write", step: 1, args: { file_path: "src/a.py" } }); send("m", "tool_result", { tool: "Edit", status: "ok" });
send("n", "tool_call", { tool: "WebFetch", risk: "read", step: 1, args: { url: "https://docs.example.com/x" } });
send("n", "tool_call", { tool: "npm_test", risk: "write", step: 1, args: {} }); send("n", "tool_failed", { tool: "npm_test" });
const drew = {}; for (const f of ["base"]) { F.show(f); const was = calls.fill || 0; frames(30, 40); drew[f] = (calls.fill || 0) - was > 20 && F.world.agents.size === 2; }
document.hidden = true; T.advance(1000); send("n", "tool_call", { tool: "ExitPlanMode", risk: "read", step: 2, args: {} });
const title = document.title, banner = document.getElementById("figWants").textContent; document.hidden = false;
frames(4, 40); const parts = document.getElementById("figParts").textContent, task = document.getElementById("figTask").textContent;
const asked = () => document.title.startsWith("(1)"); T.advance(1000); send("n", "tool_failed", { tool: "ExitPlanMode" }); const freed = !asked();
for (let i = 0; i < 45; i++) { send("h" + i, "run_start", { agent: "h" + i, task: "x", parent: "m" }); send("h" + i, "run_end", { status: "ok" }); }
T.advance(1000); send("m", "tool_call", { tool: "AskUserQuestion", args: {} }); const old = asked(); send("m", "tool_result", { tool: "AskUserQuestion", status: "ok" });
T.advance(1000); send("m", "approval_requested", { tool: "Bash", args: { command: "rm -rf build" }, permission: true }); const prompt = [asked(), document.getElementById("figWants").textContent]; T.advance(1000); 
{ const v = F.newWorld(), at = (event, more) => F.fold(v, { trace_id: "p", ts: 1, event, ...more }), now = () => v.wants; at("run_start", { agent: "p", task: "t" }); at("approval_requested", { tool: "Bash", args: {}, permission: true });
  at("tool_call", { tool: "Bash", call_id: "1", args: {} }); at("tool_call", { tool: "Bash", call_id: "2", args: {} }); at("tool_result", { tool: "Bash", call_id: "2", status: "ok" }); prompt.push(now()); at("approval_granted", { tool: "Bash", permission: true }); prompt.push(now()); }
send("m", "approval_granted", { tool: "Bash", permission: true }); prompt.push(asked());
F.play(); const during = [!!F.playing, F.world.agents.size]; frames(20, 60); document.getElementById("figPick").value = ""; document.getElementById("figPick").fire("change"); F.play(); frames(400, 60); const after = [F.playing, F.world.agents.size, [...F.world.files.values()].filter((f) => f.changed).length];
flow.paused = true; render(); const still2 = document.body.className.includes("still"); flow.paused = false; render();
F.show("wheel"); const wheel = [scene.figure, document.getElementById("sceneCard").classList.contains("figs")];
console.log(JSON.stringify({ bad, unchanged, states, byShell, early, unsure, proven, waiting, wants, over, drew, title, banner, parts, task, during, after, wheel, ticks, freed, old, still2, prompt }));
}
"""


BASE_RUN = r"""
{
const F = FIGURES, seen = {}, send = (id, event, more) => onEvent({ trace_id: id, ts: nowS(), event, ...more });
let level = "bad", asks = 0; globalThis.fetch = async () => (asks++, { ok: true, json: async () => ({ level }) });
const settle = async () => { for (let k = 0; k < 3; k++) { frames(80, 40); for (let i = 0; i < 9; i++) await null; } frames(4, 40); };       // the clock here is not a real one
const edit = (id, name) => { send(id, "tool_call", { tool: "Edit", args: { file_path: "src/" + name } }); send(id, "tool_result", { tool: "Edit", status: "ok" }); };
const test = (tool, how, more) => { send("m", "tool_call", { tool, args: {} }); send("m", how, { tool, ...more }); };
const where = (name) => { const x = [...F.world.files.values()].find((f) => f.name === name).at.x, r = F.rooms; return x < r.change.x + r.change.w ? "bench" : x < r.run.x + 1 ? "scanner" : "shelf"; };
showScene(true); document.getElementById("fig").clientWidth = 900; F.show("base");
(async () => {
  send("m", "run_start", { agent: "main", task: "Do it" }); await settle(); seen.nothing = F.lampNow();
  edit("m", "a.py"); await settle(); seen.changed = [F.lampNow(), where("a.py")];
  send("m", "tool_call", { tool: "run_tests", args: {} }); await settle(); seen.running = [F.lampNow(), where("a.py")];
  send("m", "tool_result", { tool: "run_tests", status: "failed" }); await settle(); seen.failed = [F.lampNow(), where("a.py"), asks];
  level = "warn"; test("run_tests", "tool_result", { status: "ok" }); await settle(); seen.doubted = [F.lampNow(), where("a.py"), asks];      // the page counts a pass, the card does not
  level = "good"; edit("m", "a.py"); await settle(); seen.again = [F.lampNow(), where("a.py")];
  test("run_tests", "tool_result", { status: "ok" }); await settle(); seen.passed = [F.lampNow(), where("a.py")];
  send("m", "tool_call", { tool: "Bash", call_id: "rm", args: { command: "cd /p && rm tests/test_x.py" } }); await settle(); const open = F.lampNow(); level = "warn"; send("m", "tool_result", { tool: "Bash", call_id: "rm", status: "ok" }); await settle();
  seen.deleted = [open, F.lampNow(), document.getElementById("figProof").textContent, F.world.runs.at(-1).what]; level = "good";      // the card is asked again when the command has ended
  const n = asks; for (let i = 0; i < 40; i++) { test("Bash", "tool_result", { status: "ok" }); frames(2, 40); for (let k = 0; k < 9; k++) await null; } seen.asks = asks - n; await settle();
  test("run_tests_fast", "tool_failed"); await settle(); seen.broke = F.lampNow();      // it broke, and another one worked
  const alone = F.newWorld(); for (const e of [["run_start", { agent: "x", task: "t" }], ["tool_call", { tool: "run_tests", args: {} }], ["tool_failed", { tool: "run_tests" }]]) F.fold(alone, { trace_id: "x", event: e[0], ...e[1] }, 0); seen.alone = F.lampOf(alone);
  const small = F.rooms.change.w; for (const n of "bcde") { send(n, "run_start", { agent: "h" + n, task: "part", parent: "m" }); send(n, "tool_call", { tool: "Edit", args: { file_path: "src/" + n + ".py" } }); } await settle();
  const r = F.rooms; seen.grew = r.change.w > small * 1.2 && r.look.x > r.desk.x + r.desk.w && r.run.x > r.change.x + r.change.w && Math.abs(r.web.x + r.web.w - 10.3) < 1e-6;
  for (let i = 0; i < 12; i++) { send("k" + i, "run_start", { agent: "k" + i, task: "part", parent: "m" }); send("k" + i, "tool_call", { tool: "Edit", args: { file_path: "src/k.py" } }); frames(2, 40); }
  for (let i = 0; i < 5; i++) { send("k" + i, "tool_call", { tool: "WebFetch", args: { url: "https://a.example/x" } }); send("k" + i, "run_end", { status: "ok" }); frames(2, 40); } await settle();      // ended with a call open
  const shown = [...F.world.agents.values()].filter((a) => a.pos); seen.places = [shown.length, new Set(shown.map((a) => a.pos.x + "," + a.pos.y)).size, shown.some((a) => a.pos.path)];
  seen.lines = [F.lines("changing one", 168), F.lines("reading SignInFormWithRememberMeAndMore.tsx now and then some", 168)];
  seen.fx = F.world.fx.filter((e) => e.kind === "give").length; for (let i = 0; i < 90; i++) edit("m", "z.py"), send("m", "tool_call", { tool: "Read", args: { file_path: "src/a.py" } }); seen.kept = F.world.fx.length;
  console.log(JSON.stringify({ bad, ...seen }));
})();
}
"""


def run_figures(tmp_path, script):
    import subprocess

    from safe_agent_harness._live_figures import FIGURES
    from safe_agent_harness._live_page import PAGE
    from safe_agent_harness._live_scene import SCENE
    # the harness has no layout: the markup the figures add is reached by the ids they are given
    ids = 'const made = h; h = (tag, attrs, ...kids) => { const e = made(tag, attrs, ...kids); if (attrs && attrs.id) { e.id = attrs.id; els.set(attrs.id, e); } return e; };'
    (tmp_path / "page.js").write_text(PAGE[PAGE.index("<script>") + 8:PAGE.index("</script>")], encoding="utf-8")
    (tmp_path / "scene.js").write_text(SCENE, encoding="utf-8")
    (tmp_path / "run.js").write_text(ids + FIGURES.replace('"use strict";', "") + script, encoding="utf-8")
    harness = __import__("pathlib").Path(__file__).with_name("scene_harness.js")
    out = subprocess.run([NODE, str(harness), *(str(tmp_path / n) for n in ("page.js", "scene.js", "run.js"))],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout.strip().splitlines()[-1])


@pytest.mark.skipif(not NODE, reason="needs Node to run the page's script")
def test_a_changed_file_reaches_the_shelf_only_through_a_passed_check(tmp_path):
    got = run_figures(tmp_path, BASE_RUN)
    assert got["bad"] == [] and got["nothing"] == "off" and got["changed"] == ["off", "bench"]
    assert got["running"] == ["run", "scanner"] and got["failed"] == ["bad", "bench", 1]
    assert got["doubted"] == ["part", "shelf", 2]       # the lamp asks the proof card, and is never greener than it
    assert got["again"] == ["off", "bench"] and got["passed"] == ["ok", "shelf"]
    assert got["deleted"] == ["ok", "part", "Proof card: look closer", "rm tests/test_x.py"] and got["asks"] <= 3
    assert got["places"] == [9, 9, False]
    assert got["broke"] == "ok" and got["alone"] == "left" and got["grew"]
    assert got["lines"][0] == ["changing one"] and len(got["lines"][1]) == 2 and got["lines"][1][1].endswith("\u2026")
    assert got["fx"] == 16 and got["kept"] <= 40


@pytest.mark.skipif(not NODE, reason="needs Node to run the page's script")
def test_the_figures_show_what_was_done_whether_it_passed_and_who_waits(tmp_path):
    got = run_figures(tmp_path, FIGURE_RUN)
    assert got["bad"] == [] and got["unchanged"] == 0 and got["states"] == ["bad", "ok", "left"]
    assert got["byShell"] == 1 and [got["early"], got["unsure"], got["proven"]] == [False, False, True]
    assert got["waiting"] == [False, "waiting for 1 helper"] and got["wants"] == 1 and got["over"] == [True, 0, "Fixed"]
    assert got["drew"] == {"base": True}
    assert got["title"].startswith("(1) Needs you") and got["banner"] == "second is waiting for your answer. Answer where it runs."
    assert got["prompt"] == [True, "main asked for your permission: rm -rf build. Answer where it runs.", 1, 0, False]
    assert got["ticks"] == ["run,ok", False, False, False, "left", False] and got["freed"] and got["old"] and got["still2"]
    assert "52k in context" in got["parts"] and got["task"] == "Do it <b>now</b>"
    assert got["during"] == [True, 0] and got["after"] == [None, 47, 1] and got["wheel"] == [None, False]


def test_a_port_that_is_taken_does_not_stop_the_page():
    first, second = LiveView(), LiveView()
    try:
        port = int(first.serve(port=0).rsplit(":", 1)[1].strip("/"))
        url = second.serve(port=port)
        assert url != first.url and urllib.request.urlopen(url, timeout=5).status == 200
    finally:
        first.close()
        second.close()
