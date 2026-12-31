"""The optional 3D scene of the live view, served as `/scene.js` when someone asks for it.

It runs in the page's own scope: it reads the runs the page already holds and replaces the
page's `drawSoon`. The markup below is fixed text; event text never becomes HTML.
"""

SCENE = r"""
"use strict";
document.head.append(h("style", {}, `#sceneCard { padding-bottom: 12px; }
.scenehead { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.scenehead h2 { margin: 0; }
.scenehead .hint { color: var(--ink-2); font-size: 12px; }
.scenetools { margin-left: auto; display: flex; gap: 6px; }
.scenetools .btn, .tracehead .btn { padding: 2px 10px; font-size: 12.5px; min-width: 30px; }
#scene { display: block; width: 100%; height: 520px; margin-top: 6px; cursor: grab;
  touch-action: pan-y; border-radius: 8px; }   /* a finger still scrolls the page; across, it turns the picture */
#scene.over { cursor: pointer; }
#scene:active { cursor: grabbing; }
#scene:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
#timeline { border-top: 1px solid var(--hairline); margin-top: 10px; padding-top: 10px; font-size: 12.5px; }
.tlhead { display: flex; align-items: center; gap: 6px 10px; flex-wrap: wrap; margin-bottom: 8px; }
.tlhead h3 { margin: 0 4px 0 0; font-size: 13px; font-weight: 600; }
.tlhead .btn { padding: 2px 9px; font-size: 12px; min-width: 28px; }
.tlhead .btn[aria-pressed="true"] { background: var(--accent-wash); border-color: var(--accent); color: var(--ink); }
.tlhead .btn[aria-disabled="true"] { opacity: 0.4; cursor: default; }
.tlgroup { display: inline-flex; gap: 4px; }
#tlLive::before { content: ""; display: inline-block; width: 7px; height: 7px; border-radius: 50%; margin-right: 6px;
  background: var(--ink-2); vertical-align: 1px; }
#tlLive.live::before { background: var(--good); }
#tlSpan { color: var(--ink-2); font-variant-numeric: tabular-nums; }
.tlkey { margin-left: auto; display: flex; flex-wrap: wrap; gap: 4px 12px; color: var(--ink-2); font-size: 11.5px; }
.tlkey span { display: inline-flex; align-items: center; gap: 5px; }
.tlkey .lmark, .tlkey .lbar { position: static; margin: 0; flex: none; }
.tlkey .lbar { width: 16px; }
#lanes { display: grid; gap: 1px; }
.lane { display: grid; grid-template-columns: minmax(90px, 150px) 74px 1fr minmax(120px, 230px); align-items: center; gap: 12px;
  border-radius: 6px; }
.lane.on { background: var(--accent-wash); }
.lname { font: inherit; text-align: left; background: none; border: 0; padding: 3px 6px; border-radius: 6px; color: var(--ink);
  cursor: pointer; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.lname.child::before { content: "└ "; color: var(--ink-2); }
.lane.on .lname { font-weight: 600; }
.lname:hover, .lname:focus-visible { outline: 2px solid var(--accent); outline-offset: -2px; }
/* a line at every tick of the clock, counted back from the right edge */
.ltrack { position: relative; height: 22px; cursor: pointer;
  background: repeating-linear-gradient(to left, var(--grid) 0 1px, transparent 1px var(--tick, 100%)); }
.lbar { position: absolute; top: 10px; height: 2px; min-width: 2px; background: var(--axis); border-radius: 1px; }
.lbar.on { background: var(--accent); height: 3px; }
.lbar.held, .lbar.held.on { top: 9px; height: 4px; background: repeating-linear-gradient(90deg, var(--serious) 0 4px, transparent 4px 7px); }
.tlkey .lbar, .tlkey .lbar.held { top: auto; }
.lmark { position: absolute; top: 7px; width: 8px; height: 8px; margin-left: -4px; box-sizing: border-box; border-radius: 50%;
  border: 1.5px solid var(--accent); background: var(--surface); }
.lmark.good { background: var(--good); border-color: var(--good); }
.lmark.warn { background: var(--warning); border-color: var(--warning); border-radius: 1px; transform: rotate(45deg); }
.lmark.wait { background: var(--serious); border-color: var(--serious); border-radius: 1px; width: 4px; margin-left: -2px; height: 12px; top: 5px; }
.tlkey .lmark.wait { margin: 0; }
.lmark.bad { background: var(--critical); border-color: var(--critical); border-radius: 1px; }
.lsays, .laxis, .lmodel { color: var(--ink-2); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.lmodel { font-size: 11px; }
.laxis .ltrack { background: none; cursor: default; height: 18px; border-top: 1px solid var(--axis); font-size: 11px;
  font-variant-numeric: tabular-nums; }
.laxis .ltrack span { position: absolute; top: 3px; transform: translateX(50%); white-space: nowrap; }
.laxis .ltrack span::before { content: ""; position: absolute; left: 50%; top: -4px; height: 4px; border-left: 1px solid var(--axis); }
.laxis .ltrack span.end { transform: none; font-weight: 600; color: var(--ink); }
.laxis .ltrack span.end::before { left: auto; right: 0; }
@media (max-width: 900px) { .lane { grid-template-columns: 90px 1fr; } .lsays, .lmodel { display: none; } .tlkey { margin-left: 0; } }
/* wide: the picture with the run it tells beside it, and the timeline across the full width under both */
.scenesplit { display: grid; grid-template-columns: minmax(0, 1fr); }
@media (min-width: 1180px) {
  .scenesplit { grid-template-columns: minmax(0, 7fr) minmax(300px, 3fr); gap: 0 18px; align-items: start; }
  .scenesplit:has(#trace[hidden]) { grid-template-columns: minmax(0, 1fr); }
  .scenesplit #trace { border-top: 0; border-left: 1px solid var(--hairline); margin-top: 6px; padding: 4px 0 0 18px; }
  .scenesplit #traceFlow { flex-direction: column; gap: 6px; }
  .scenesplit #traceFlow li + li::before { content: none; }
  .scenesplit .fstage { width: 100%; }
  .scenesplit .tracewho { order: -1; flex-basis: 100%; }
}
#trace { border-top: 1px solid var(--hairline); margin-top: 8px; padding-top: 10px; }
#trace[hidden], #traceRow[hidden] { display: none; }
#traceRow { border-top: 1px solid var(--hairline); margin-top: 8px; padding-top: 4px; }
.tracehead { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.tracewho { flex: 1 1 260px; min-width: 0; }
.tracewho b { font-weight: 600; }
.tracewho span, #traceDetail { color: var(--ink-2); }
#traceState { font-size: 12.5px; }
#traceStory { margin: 8px 0 0; max-width: 78ch; line-height: 1.5; }
#traceFlow { list-style: none; display: flex; flex-wrap: wrap; gap: 6px 0; margin: 10px 0 0; padding: 0; }
#traceFlow li { display: flex; align-items: center; }
#traceFlow li + li::before { content: "›"; color: var(--ink-2); padding: 0 8px; }
.fstage { font: inherit; font-size: 12.5px; display: inline-flex; align-items: center; gap: 6px; cursor: pointer;
  background: var(--surface); color: var(--ink); border: 1px solid var(--hairline); border-radius: 8px;
  padding: 4px 10px; text-align: left; }
.fstage[hidden] { display: none; }
.fstage b { font-weight: 600; }
.fstage span { color: var(--ink-2); }
.fstage svg { flex: none; color: var(--accent); }
.fstage.good svg { color: var(--good); }
.fstage.warn svg { color: var(--warning); }
.fstage.wait svg { color: var(--serious); }
.fstage.bad svg { color: var(--critical); }
.fstage.bad { border-color: var(--critical); }
.fstage.wait { border-color: var(--serious); }
.fstage:hover, .fstage:focus-visible, .fstage[aria-pressed="true"] { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); outline: none; }
.tstep.off { opacity: 0.35; }
#traceSteps { list-style: none; position: relative; display: flex; gap: 6px; margin: 10px 0 4px;
  padding: 3px 3px 8px; overflow-x: auto; }
#traceSteps li { flex: none; display: flex; align-items: center; gap: 6px; }
#traceSteps li.turn::before { content: attr(data-turn); color: var(--ink-2); font-size: 11.5px;
  padding-left: 8px; border-left: 1px solid var(--hairline); margin-left: 2px; }
#traceSteps li.turn:first-child::before { border-left: 0; padding-left: 0; margin-left: 0; }
.tstep { font: inherit; font-size: 12.5px; display: inline-flex; align-items: center; gap: 6px;
  cursor: pointer; background: var(--surface); color: var(--ink); border: 1px solid var(--hairline);
  border-radius: 14px; padding: 3px 10px 3px 7px; white-space: nowrap; }
.tstep svg { flex: none; color: var(--accent); }
.tstep.good svg { color: var(--good); }
.tstep.warn svg { color: var(--warning); }
.tstep.wait svg { color: var(--serious); }
.tstep.bad svg { color: var(--critical); }
.tstep.bad { border-color: var(--critical); }
.tstep.wait { border-color: var(--serious); }
.tstep:hover, .tstep:focus-visible, .tstep.hot { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); outline: none; }
.tstep.now { border-color: var(--accent); box-shadow: 0 0 0 2px var(--accent); }
.tstep.later { opacity: 0.55; }
#traceDetail { margin: 0; min-height: 1.5em; font-size: 12.5px; }
svg.ic16 path { fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linecap: round; stroke-linejoin: round; }
.legendbox summary { cursor: pointer; color: var(--ink-2); font-size: 12.5px; margin-top: 8px; }
.legend { display: flex; gap: 6px 16px; flex-wrap: wrap; color: var(--ink-2); font-size: 12px; margin-top: 8px; }
.legend span { display: inline-flex; align-items: center; gap: 6px; }
.legend svg { flex: none; color: var(--ink); }
.legend p { flex-basis: 100%; margin: 4px 0 0; }
#tip { position: fixed; pointer-events: none; background: var(--surface); color: var(--ink);
  border: 1px solid var(--hairline); border-radius: 6px; padding: 6px 9px; font-size: 12.5px;
  max-width: 320px; box-shadow: 0 4px 14px rgba(0,0,0,0.18); z-index: 5; }
#tip[hidden] { display: none; }
#tip b { display: block; font-weight: 600; }
#tip span { color: var(--ink-2); }
#tip i { display: block; font-style: normal; color: var(--ink-2); margin-top: 3px; }

@media (max-width: 900px) { #scene { height: 360px; } .scenetools { margin-left: 0; } }
`));
document.getElementById("sceneSlot").innerHTML = `<div class="card" id="sceneCard">
  <div class="scenehead"><h2>Agents at work</h2>
    <span class="hint">Click an agent to bring it to the front, and again to open it. Drag to turn.</span>
    <span class="scenetools">
      <button class="btn" id="zoomOut" type="button" aria-label="Zoom out">&minus;</button>
      <button class="btn" id="zoomIn" type="button" aria-label="Zoom in">+</button>
      <button class="btn" id="viewReset" type="button">Reset view</button></span></div>
  <div class="scenesplit">
  <canvas id="scene" tabindex="0" role="img" aria-label="The agents on a wheel around what runs them, up to eight, those at work first. The one at the front shows its latest steps and its tools, and all its steps are listed under the picture. Left and right arrows bring the next agent to the front, up and down tilt, plus and minus zoom, Enter opens the run at the front."></canvas>
  <div id="trace" hidden>
    <div class="tracehead">
      <button class="btn" id="tracePrev" type="button" aria-label="Trace the run before this one">&lsaquo;</button>
      <button class="btn" id="traceNext" type="button" aria-label="Trace the run after this one">&rsaquo;</button>
      <div class="tracewho"><b id="traceName"></b> <span id="traceState"></span></div>
      <button class="btn" id="traceFollow" type="button" hidden>Follow the latest work</button>
      <button class="btn" id="traceOpen" type="button">Open this run</button>
    </div>
    <p id="traceStory"></p>
    <ol id="traceFlow" aria-label="The flow of the run in focus, stage by stage. Choose a stage to pick out its steps."></ol>
  </div>
  </div>
  <div id="traceRow" hidden>
    <ol id="traceSteps" aria-label="Steps of the run in focus, in order"></ol>
    <p id="traceDetail" aria-live="polite"></p>
  </div>
  <div id="timeline">
    <div class="tlhead">
      <h3 id="tlTitle">Timeline</h3>
      <span class="tlgroup" id="tlRange" role="group" aria-label="How much time the timeline covers"></span>
      <span class="tlgroup">
        <button class="btn" id="tlEarlier" type="button" aria-label="Earlier">&lsaquo;</button>
        <button class="btn" id="tlLater" type="button" aria-label="Later">&rsaquo;</button>
        <button class="btn live" id="tlLive" type="button" aria-pressed="true">Live</button></span>
      <span id="tlSpan"></span>
      <span class="tlkey" aria-hidden="true"><span><i class="lmark"></i>step</span><span><i class="lmark good"></i>went well</span>
        <span><i class="lmark warn"></i>needs a look</span><span><i class="lmark bad"></i>failed or refused</span>
        <span><i class="lmark wait"></i>asked a person</span><span><i class="lbar held"></i>waiting</span><span><i class="lbar"></i>at work</span></span>
    </div>
    <div id="lanes" role="group" aria-labelledby="tlTitle" aria-label="The runs shown, each on the same clock, oldest at the top. A run handed over by another sits under it."></div>
  </div>
  <details class="legendbox"><summary>What the shapes and icons mean</summary>
    <div class="legend" id="sceneLegend"></div></details>
</div>`;

// ---------------------------------------------------------------- icons
// One drawing for each kind of step, in a 16 by 16 box. The scene, the step list under it
// and the legend all draw from this table, so they cannot drift apart.
const ICON = {
  start: "M5 3.5v9l7-4.5z",
  model: "M8 2.2l1.7 4.1 4.1 1.7-4.1 1.7L8 13.8 6.3 9.7 2.2 8l4.1-1.7z",
  read: "M7 2.8a4.2 4.2 0 1 1 0 8.4 4.2 4.2 0 0 1 0-8.4zM10.1 10.1l3.3 3.3",
  write: "M3 13l.7-2.9L10.9 2.9l2.2 2.2-7.2 7.2zM9.5 4.3l2.2 2.2",
  bolt: "M9.2 1.8L3.8 9h4l-1 5.2L12.2 7h-4z",
  gate: "M8 1.8l5 2v4.1c0 3-2.1 5.1-5 6.3-2.9-1.2-5-3.3-5-6.3V3.8z",
  wait: "M5.6 3.5v9M10.4 3.5v9",
  ok: "M3.2 8.6l3.1 3.1 6.5-7.4",
  no: "M4 4l8 8M12 4l-8 8",
  check: "M8 1.8l5 2v4.1c0 3-2.1 5.1-5 6.3-2.9-1.2-5-3.3-5-6.3V3.8zM5.6 8l1.8 1.8 3.1-3.5",
  flag: "M4 14V2.5M4 3h7.6L9.8 5.8l1.8 2.8H4",
  fix: "M12.6 8a4.6 4.6 0 1 1-1.5-3.4M12.8 2.4v2.9H9.9",
  up: "M8 13V3.2M4 7.2l4-4 4 4",
  down: "M8 3v9.8M4 8.8l4 4 4-4",
  swap: "M3 5.5h9.5L10 3M13 10.5H3.5L6 13",
  stop: "M5.5 2h5L14 5.5v5L10.5 14h-5L2 10.5v-5zM5.5 8h5",
  answer: "M2.5 3.5h11v7H8l-3 2.5v-2.5H2.5z",
  alert: "M8 2.3l6 10.9H2zM8 6.4v3.2M8 11.4v.2",
  dot: "M8 5.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5z",
};
// Which drawing each event of the harness gets. The self-check fails when a kind is missing.
const KIND = {
  run_start: "start", run_resumed: "start", model_step: "model", model_failed: "alert", model_fallback: "swap",
  model_routed: "up", route_error: "alert", model_skipped: "swap", tool_skipped: "stop", tool_retry: "alert", model_retry: "alert", env_blocked: "stop", tool_blocked: "gate", after_tool_error: "alert",
  preflight_failed: "stop", run_error: "alert", monitor_error: "alert", eval: "check", correction_suggested: "fix",
  correction_applied: "fix", correction_rejected: "fix", decision_requested: "wait", decision_made: "gate",
  args_rejected: "gate", idempotency_rejected: "gate", approval_requested: "wait", approval_granted: "gate",
  approval_denied: "gate", approver_error: "alert", tool_submitted: "read", tool_call: "read", tool_result: "ok",
  tool_failed: "no", unknown_tool: "gate", output_redacted: "flag", output_blocked: "stop", tool_fallback: "swap",
  injection_suspected: "alert", reconciled: "ok", reconcile_error: "alert", outcome_unknown: "alert", stalled: "stop",
  verification_failed: "flag", verification_passed: "check", degraded: "swap", run_end: "answer",
};
const LEGEND = [["start", "a run starts"], ["model", "the model takes a step"], ["read", "a tool that only reads"],
  ["write", "a tool that writes"], ["bolt", "a tool whose action cannot be undone"], ["gate", "the gate decides"],
  ["wait", "waiting for a person"], ["ok", "a tool finished"], ["no", "failed or refused"], ["check", "a check passed"],
  ["flag", "a check flagged it"], ["fix", "a correction"], ["up", "moved to a larger model"],
  ["down", "moved to a smaller model"], ["swap", "a backup was used"], ["stop", "stopped early"],
  ["answer", "the answer"], ["alert", "something went wrong"]];
const STAGE = { task: "start", model: "model", gate: "gate", tool: "read", checks: "check", answer: "answer" };
// The flow of one run, as a developer reads it: asked, model, gate, tools, checks, outcome.
// Each stage names the events that belong to it; these are the stages of the loop in the
// layer diagram, with who asked in front.
const FLOW = [
  ["ask", "Asked", "start", ["run_start", "run_resumed"]],
  ["model", "Model", "model", ["model_step", "model_failed", "model_fallback", "model_routed", "route_error", "model_skipped", "model_retry", "degraded"]],
  ["gate", "Gate", "gate", ["approval_requested", "approval_granted", "approval_denied", "approver_error", "args_rejected",
                            "idempotency_rejected", "unknown_tool", "decision_requested", "decision_made", "env_blocked", "tool_blocked",
                            "preflight_failed"]],
  ["tools", "Tools", "read", ["tool_submitted", "tool_call", "tool_skipped", "tool_retry", "tool_result", "tool_failed", "tool_fallback", "reconciled",
                              "reconcile_error", "outcome_unknown", "injection_suspected", "after_tool_error"]],
  ["checks", "Checks", "check", ["eval", "verification_failed", "verification_passed", "monitor_error", "stalled",
                                 "output_redacted", "output_blocked",
                                 "correction_suggested", "correction_applied", "correction_rejected"]],
  ["end", "Outcome", "answer", ["run_end", "run_error"]],
];
const stageOf = (ev) => (FLOW.find((f) => f[3].includes(ev)) || FLOW[1])[0];
// The events the counts below already speak for. Trouble of any other kind is told in its own words.
const COUNTED = new Set(["tool_failed", "tool_result", "tool_skipped", "outcome_unknown", "approval_requested", "approval_denied",
                         "args_rejected", "idempotency_rejected", "unknown_tool", "tool_blocked", "eval", "model_fallback", "model_routed",
                         "decision_requested", "correction_suggested", "correction_applied", "correction_rejected"]);
function tally(r) {                        // what happened in a run, counted from its own recorded events
  const ev = (...names) => r.events.filter((e) => names.includes(e.event)).length;
  const passed = r.evals.filter((v) => v.passed).length, running = r.status === "running";
  const asks = r.asks.filter((x) => x.open), skipped = ev("tool_skipped");
  // An approver that is not this page leaves only a request with no answer yet.
  const pending = ev("approval_requested") > ev("approval_granted", "approval_denied");   // an approver error is followed by its refusal
  return { held: running && (asks.length > 0 || pending), mine: running && asks.length > 0,
           heldAt: asks.length && asks.every((x) => x.kind === "correction") ? "checks" : "gate",   // a correction waits at the checks
           calls: Object.values(r.used).reduce((n, x) => n + x, 0), skipped,
           // a paused tool is recorded as skipped and as failed: it did not run, so it did not fail
           failed: Math.max(0, ev("tool_failed") - skipped) + r.events.filter((e) => e.event === "tool_result" && e.status === "failed").length,
           // one call can be reported as unconfirmed more than once: it is still one call
           environment: r.events.filter((e) => e.event === "tool_result" && e.status === "environment_failure").length,
           blocked: ev("env_blocked"), verified: ev("verification_passed") > 0,
           retried: r.events.some((e) => e.event === "verification_failed" && e.retrying),
           unknown: new Set(r.events.filter((e) => e.event === "outcome_unknown").map((e) => e.key || e.tool)).size,
           approved: ev("approval_granted"),
           refused: ev("approval_denied", "args_rejected", "idempotency_rejected", "unknown_tool", "tool_blocked"),
           passed, flagged: r.evals.length - passed, fixed: ev("correction_applied"),
           backup: ev("model_fallback"),      // only this means a backup answered; a model passed over answered nothing
           moved: r.events.filter((e) => e.event === "model_routed" && e.direction === "up").length };
}
function flowOf(r) {                       // one line and one tone for each stage
  const t = tally(r), list = (...parts) => parts.filter(Boolean).join(", "), n = (k, one, many) => k + " " + (k === 1 ? one : many);
  const giver = runs.get(r.parent), running = r.status === "running";
  const text = {
    ask: giver ? giver.agent : r.parent ? "another run" : SOURCES[source(r)],
    model: list(n(r.steps, "turn", "turns"), t.backup && "backup used", t.moved && "scaled up"),
    gate: t.held && t.heldAt === "gate" ? (t.mine ? "waiting for you" : "waiting for an approval")
      : list(t.approved && t.approved + " approved", t.refused && t.refused + " refused"),
    tools: list(t.calls && n(t.calls, "call", "calls"), t.failed && t.failed + " failed", t.skipped && t.skipped + " skipped",
                t.environment && n(t.environment, "environment problem", "environment problems"),
                t.unknown && t.unknown + " not confirmed"),
    checks: list(t.held && t.heldAt === "checks" && "a correction waits for you", t.passed && t.passed + " passed",
                 t.flagged && t.flagged + " flagged", t.fixed && t.fixed + " corrected",
                 t.verified && (t.retried ? "verified after a retry" : "verified")),
    end: running ? (t.held ? "waiting" : "not yet") : verdict(r).text,
  };
  const quiet = { gate: "nothing held", tools: "none used", checks: "none run" };
  return FLOW.map(([id]) => {
    // A coding tool's session file records no gate and no checks: for a watched run those stages are left out.
    if (r.via && (id === "gate" || id === "checks")) return { id, tone: "info", text: "", hide: true };
    // A wait is told from what is open now. A paused tool is recorded as skipped and then as
    // failed, and it did not fail; an answer sent back and then verified is not left as a problem.
    const here = r.rows.filter((q, i) => stageOf(q.ev) === id && q.kind !== "wait"
      && !(q.ev === "tool_failed" && i && r.rows[i - 1].ev === "tool_skipped" && r.rows[i - 1].tool === q.tool)
      && !(q.ev === "verification_failed" && q.kind === "warn" && t.verified));
    const worst = ["bad", "warn", "good"].map((k) => here.filter((q) => q.kind === k).pop()).find(Boolean);
    const tone = id === "end" ? (running ? "info" : verdict(r).kind) : t.held && t.heldAt === id ? "wait" : worst ? worst.kind : "info";
    // A stage never shows a color its words do not explain.
    const more = id !== "end" && worst && worst.kind !== "good" && !COUNTED.has(worst.ev) && short(worst.text, 44);
    return { id, tone, text: list(text[id], more) || quiet[id] };
  });
}
function storyOf(r) {                      // the run in a few plain sentences
  const t = tally(r), giver = runs.get(r.parent), running = r.status === "running";
  const some = (n, one, many) => n === 1 ? one : n + " " + many;
  const tools = Object.keys(r.used).map((name) => name + (r.used[name] > 1 ? " (" + r.used[name] + " times)" : ""));
  const notes = [t.flagged && some(t.flagged, "a check flagged it", "checks flagged it"),
                 t.fixed && some(t.fixed, "a correction was applied", "corrections were applied"),
                 t.refused && some(t.refused, "the gate refused a call", "calls were refused at the gate"),
                 t.failed && some(t.failed, "a tool call failed", "tool calls failed"),
                 t.skipped && some(t.skipped, "a paused tool was not run", "calls to a paused tool were not run"),
                 t.blocked && some(t.blocked, "a call was blocked in this environment", "calls were blocked in this environment"),
                 t.environment && some(t.environment, "a tool hit an environment problem", "tool calls hit environment problems"),
                 t.unknown && some(t.unknown, "the harness could not confirm that a call went through",
                                   "calls could not be confirmed"),
                 t.backup && "a backup model answered", t.moved && "it was moved to a larger model"].filter(Boolean).join(", ");
  return [(giver ? giver.agent + " handed this to " + r.agent : r.parent ? "Another run handed this to " + r.agent
                 : SOURCES[source(r)] + " asked " + r.agent)
            + (r.env ? " in " + r.env : "") + ": \u201c" + short(r.task || r.id, 120) + "\u201d" + (/[.!?\u2026]$/.test(r.task || "") ? "" : "."),
          !r.steps ? (running ? "The model has not answered yet." : "No model turn ran.")
            : "In " + some(r.steps, "one turn", "turns") + " it " + (tools.length ? "ran " + tools.join(", ") : "ran no tool") + ".",
          notes && notes[0].toUpperCase() + notes.slice(1) + ".",
          t.held ? (t.mine ? "It is waiting for you now." : "It is waiting for an approval now.")
            : running ? "It is still working." : verdict(r).text + "."]
    .filter(Boolean).join(" ");
}
const riskIcon = (risk) => risk === "irreversible" ? "bolt" : risk === "write" ? "write" : "read";
function iconOf(q, r) {                    // the drawing for one step of a run
  if (q.ev === "tool_call" || q.ev === "tool_submitted") return riskIcon(q.risk || r.risks[q.tool]);
  if (q.ev === "run_end") return q.kind === "good" ? "answer" : "stop";
  if (q.ev === "eval") return q.kind === "good" ? "check" : "flag";
  if (q.ev === "tool_result") return q.kind === "good" ? "ok" : q.kind === "bad" ? "no" : "alert";
  if (q.ev === "model_routed") { const d = (r.events[q.n - 1] || {}).direction; return d === "up" || d === "down" ? d : "model"; }
  return KIND[q.ev] || "dot";
}
function svgIcon(name) {
  const NS = "http://www.w3.org/2000/svg", s = document.createElementNS(NS, "svg"), p = document.createElementNS(NS, "path");
  for (const [k, v] of [["viewBox", "0 0 16 16"], ["width", "14"], ["height", "14"], ["class", "ic16"], ["aria-hidden", "true"]]) s.setAttribute(k, v);
  p.setAttribute("d", ICON[name] || ICON.dot); s.append(p);
  return s;
}
const iconPaths = {};
const iconPath = (name) => iconPaths[name] || (iconPaths[name] = new Path2D(ICON[name] || ICON.dot));

// ---------------------------------------------------------------- scene
// A small hand-drawn 3D view, with no library. In the middle: what runs the agents, as the hub of a
// wheel, with who asked above it. On the rim: one sphere for each agent. One of them is on stage, at
// the front: it is large, its latest steps ride a dial around it and its tools stand beside it. The
// others stay small and quiet, so there is one thing to look at and room around it.
const CAST = 8, RIM = 2.7, DISC = 3.35, TRAIL = 12;       // agents shown at most; the wheel; its floor; steps on the dial
const VIEW = { yaw: 0.55, pitch: 0.72, zoom: 1 }, TILT = [0.5, 1.25];   // flatter than this and the back row hides behind the front
const scene = { ...VIEW, vel: 0, to: null, drag: null, hover: null, inside: false, mark: null, hits: [],
                raf: 0, wait: 0, css: {}, glow: new Map(), chips: [], stages: [], stage: "", traceId: "", key: "", shownAs: "", px: 0, py: 0, sway: 0, swayAt: 0, faced: undefined, facedAt: -1e9,
                rowIn: false, rowAt: -1e9, rowPut: 0, cast: [], seats: new Map(), lift: new Map(), roll: new Map(), lines: new Map() };
const FLOOR = -0.55, ASKS = 1.05;
const HUES = ["#7c5cd6", "#0f8c96", "#c2478f", "#9a6b2f", "#64748b"];   // the page's .m0 to .m4: one for each model
const ease = (p) => { p = Math.max(0, Math.min(1, p)); return 1 - Math.pow(1 - p, 3); };
const mix = (a, b, p) => [a[0] + (b[0] - a[0]) * p, a[1] + (b[1] - a[1]) * p, a[2] + (b[2] - a[2]) * p];
const between = (a, b, p) => ({ x: a.x + (b.x - a.x) * p, y: a.y + (b.y - a.y) * p });
const turnBy = (from, to) => Math.atan2(Math.sin(to - from), Math.cos(to - from));      // the short way round
const pend = new WeakMap();
function waits(r) {                         // it waits for a person: this page, or an approver elsewhere that has not answered
  if (r.status !== "running") return false;
  if (r.asks.some((x) => x.open)) return true;
  const n = r.events.length, had = pend.get(r);
  if (had && had.n === n) return had.open;
  let open = 0;
  for (const e of r.events) open += e.event === "approval_requested" ? 1 : e.event === "approval_granted" || e.event === "approval_denied" ? -1 : 0;
  pend.set(r, { n, open: open > 0 });
  return open > 0;
}
// One seat for each agent, not for each run: an agent's next run takes the seat it has. The one in focus, one that
// waits for a person, the one that started the one in focus and one that failed in the last ten minutes are always seated;
// then those at work, then the newest.
function castNow() {
  const by = new Map(), at = new Map(order.map((id, i) => [id, i])), came = new Map();      // the place of an agent's first run
  for (const id of order) {
    const r = runs.get(id), had = by.get(r.agent) || [];
    if (!came.has(r.agent)) came.set(r.agent, at.get(id));
    by.set(r.agent, [...had.filter((x) => x.status === "running"), r]);
  }
  const f = runs.get(map.focus);
  if (f && !by.get(f.agent).includes(f)) by.set(f.agent, [...by.get(f.agent).filter((x) => x.status === "running"), f]);
  const all = [...by.values()].flat(), late = sceneNow() - 600;
  const rank = (r) => r === f ? 5 : waits(r) ? 4 : f && r.id === f.parent ? 3
    : r.status === "running" ? 1 : (r.tEnd || 0) > late && verdict(r).kind === "bad" ? 2 : 0;
  scene.agents = by.size;
  const cast = all.sort((p, q) => rank(q) - rank(p) || at.get(q.id) - at.get(p.id)).slice(0, CAST);
  cast.sort((p, q) => came.get(p.agent) - came.get(q.agent) || at.get(p.id) - at.get(q.id));
  const names = new Set();
  scene.cast = cast.map((r) => { const key = names.has(r.agent) ? r.id : r.agent; names.add(r.agent); return { r, key }; });
  // Seats are spread evenly; when an agent comes or goes the others close up around the one on stage, which stays put.
  const n = Math.max(cast.length, 3), step = Math.PI * 2 / n, faced = runs.get(scene.faced);
  let keep = scene.cast.findIndex((c) => c.r.id === scene.faced);
  if (keep < 0 && faced) keep = scene.cast.findIndex((c) => c.key === faced.agent);      // it is on its next run by now
  const held = keep >= 0 && scene.seats.get(scene.cast[keep].key), off = held ? held.to - keep * step : -Math.PI / 2;
  const next = new Map();
  scene.cast.forEach(({ key }, i) => { const to = off + i * step, had = scene.seats.get(key); next.set(key, { to, at: had ? had.at : to, born: had ? had.born : cast[i].t0 }); });
  scene.seats = next;
  scene.shown = names.size;
  return cast;
}
const seatOf = (id) => { const c = scene.cast.find((x) => x.r.id === id); return c ? scene.seats.get(c.key).to : -Math.PI / 2; };
// The wheel opens at the front: whoever is there has room for its dial, and the others move along
// the rim to make it, however the wheel is turned.
const spread = (a) => { const f = turnBy(0, a + scene.yaw + Math.PI / 2); return f + 0.5 * Math.sin(f) + 0.12 * Math.sin(2 * f) - Math.PI / 2 - scene.yaw; };
function wrapName(ctx, text, max) {         // a long name on two lines, broken where it has a joint
  const key = text + "|" + max;
  if (scene.lines.has(key)) return scene.lines.get(key);
  if (scene.lines.size > 300) scene.lines.clear();
  const fits = (t) => ctx.measureText(t).width <= max;
  const clip = (t) => { if (fits(t)) return t; while (t.length > 1 && !fits(t + "\u2026")) t = t.slice(0, -1); return t + "\u2026"; };
  let out = [text];
  if (!fits(text)) {
    const parts = text.match(/[^\s+:_/-]+[\s+:_/-]*|[\s+:_/-]+/g) || [text];
    let one = "";
    while (parts.length > 1 && fits((one + parts[0]).trim())) one += parts.shift();
    out = one ? [one.trim(), clip(parts.join("").trim())] : [clip(text)];
  }
  scene.lines.set(key, out);
  return out;
}
const hopAt = (hop, r) => hop.n === undefined ? (hop.n = r.events.indexOf(hop.e) + 1) : hop.n;   // how far into the run a hop is

function sceneNow() {
  if (window.SARATHI_FREEZE) return lastTs + 0.35;
  return Date.now() / 1000 - (isFinite(clockSkew) ? clockSkew : 0);
}
function palette() {
  const c = getComputedStyle(document.documentElement), get = (n) => c.getPropertyValue(n).trim();
  scene.css = { ink: get("--ink"), ink2: get("--ink-2"), grid: get("--grid"), axis: get("--axis"),
                accent: get("--accent"), hi: get("--accent-hi"), surface: get("--surface"),
                good: get("--good"), warning: get("--warning"), serious: get("--serious"),
                critical: get("--critical") };
}
drawSoon = () => { if (!scene.raf) scene.raf = requestAnimationFrame(drawScene); };

function drawScene() {
  scene.raf = 0;
  const canvas = document.getElementById("scene");
  if (!canvas || !order.length) return;
  const shown = castNow(), lanes = (now, calm) => {       // everyone on the wheel has a lane
    const latest = new Set([...order.slice(-8), ...shown.map((r) => r.id)]);
    lanesSync(order.filter((id) => latest.has(id)).map((id) => runs.get(id)), now, calm);
    traceSync();
  };
  if (scene.figure) {                            // another picture stands where the wheel would: the rest of the card is the same
    scene.figure(); lanes(sceneNow(), REDUCED || flow.paused); return;
  }
  if (!canvas.clientWidth) return;
  const dpr = window.devicePixelRatio || 1, w = canvas.clientWidth, hgt = canvas.clientHeight;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(hgt * dpr)) {
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(hgt * dpr);
  }
  const ctx = canvas.getContext("2d"), C = scene.css, now = sceneNow(), clock = performance.now();
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, hgt);
  ctx.lineJoin = "round"; ctx.lineCap = "round";
  let busy = false;                              // something of the scene's own is still easing
  const calm = REDUCED || flow.paused || window.SARATHI_FREEZE;   // motion is off: everything is drawn where it ends up
  // The opening, once: the hub bursts, and each run flies out to its seat in the order it
  // started. It lasts under a second, holds nothing up, and any press or key ends it.
  if (scene.opened === undefined) scene.opened = calm ? -1e9 : clock;
  const since = (clock - scene.opened) / 1000, opening = !calm && since < 1.1;
  if (opening) busy = true;

  // The camera turns to the run in focus: at once on the first drawing, and after that no
  // more than once every four seconds, ten while the reader points at something, and never while they hold it.
  // Another run of the agent on stage takes its place at once: it has the same seat.
  const seatKey = (id) => (scene.cast.find((c) => c.r.id === id) || {}).key, onStage = runs.get(scene.faced);
  if (scene.faced !== map.focus && seatKey(map.focus)) {
    const same = onStage && onStage.agent === runs.get(map.focus).agent && seatKey(map.focus) === onStage.agent;
    if (same) scene.faced = map.focus;
    else if (scene.faced === undefined || calm || (!scene.drag && clock - scene.facedAt > (scene.inside && scene.hover && !scene.hover.quiet ? 10000 : 4000))) {
      scene.to = -Math.PI / 2 - seatOf(map.focus);
      if (scene.faced === undefined || calm) { scene.yaw = scene.to; scene.to = null; scene.sway = 0; scene.swayAt = clock; }
      scene.faced = map.focus; scene.facedAt = clock;
    }
  }
  const star = seatKey(scene.faced) ? scene.faced : map.focus;           // the one agent drawn in full
  for (const p of scene.seats.values()) {
    const d = turnBy(p.at, p.to);
    if (calm || Math.abs(d) < 0.003) p.at = p.to; else { p.at += d * 0.12; busy = true; }
  }
  // it turns to the run the reader chose, or coasts to a stop after a drag
  if (scene.to !== null) {
    const d = Math.atan2(Math.sin(scene.to - scene.yaw), Math.cos(scene.to - scene.yaw));
    if (calm || Math.abs(d) < 0.004) { scene.yaw += d; scene.to = null; scene.sway = 0; scene.swayAt = clock; }   // the sway starts again about this run
    else { scene.yaw += d * 0.09; busy = true; }
  } else if (!scene.drag && Math.abs(scene.vel) > 0.0015) { scene.yaw += scene.vel; scene.vel *= 0.92; busy = true; }
  else if (!scene.drag && scene.settle) {        // the reader turned the wheel: the agent nearest the front takes the stage
    const stay = scene.settle === "stay";       // a press that did not turn it only lets it finish its move
    scene.settle = ""; scene.vel = 0;
    const near = stay ? star : scene.cast.map((c) => c.r.id).sort((p, q) => Math.abs(turnBy(-Math.PI / 2 - seatOf(p), scene.yaw)) - Math.abs(turnBy(-Math.PI / 2 - seatOf(q), scene.yaw)))[0];
    if (near !== star && (nav.level === "fleet" || (nav.level === "agent" && nav.agent === runs.get(near).agent))) { setTimeout(() => scene.pick(near), 0); }
    else scene.to = -Math.PI / 2 - seatOf(star);
    busy = true;
  }

  const cy = Math.cos(scene.yaw), sy = Math.sin(scene.yaw), cp = Math.cos(scene.pitch), sp = Math.sin(scene.pitch);
  const base = Math.min(w / 7, hgt / 6.2), unit = base * scene.zoom;
  const wide = Math.max(0.55, Math.min(2.2, (w / 2 - 95) / (RIM * base)));     // the wheel is as wide as the card
  const P = (p) => {
    const x = p[0] * cy - p[2] * sy, z = p[0] * sy + p[2] * cy;
    // seen from above: what is farther is higher on the screen, and smaller
    const y = p[1] * cp + z * sp, depth = z * cp - p[1] * sp, k = 12 / (12 + depth);
    return { x: w / 2 + x * k * unit * wide, y: hgt * 0.35 - y * k * unit, k: k * unit, z: depth };
  };
  const arc3 = (radius, y, cx, cz, from, to, n) => {          // part of a flat circle, seen from the camera
    ctx.beginPath();
    for (let i = 0; i <= n; i++) {
      const a = from + (to - from) * (i / n), q = P([cx + Math.cos(a) * radius, y, cz + Math.sin(a) * radius]);
      if (i) ctx.lineTo(q.x, q.y); else ctx.moveTo(q.x, q.y);
    }
  };
  const ring = (radius, y) => arc3(radius, y, 0, 0, 0, Math.PI * 2, 48);
  const fog = (z) => Math.max(0.45, Math.min(1, 1 - (z + 1.5) * 0.075));   // what is farther is fainter
  const toneOf = (k) => k === "good" ? C.good : k === "bad" ? C.critical : k === "warn" ? C.warning : k === "wait" ? C.serious : C.accent;
  const glyph = (name, x, y, size, color, thick) => {
    ctx.save(); ctx.translate(x - size / 2, y - size / 2); ctx.scale(size / 16, size / 16);
    ctx.lineWidth = thick || 1.7; ctx.strokeStyle = color; ctx.stroke(iconPath(name)); ctx.restore();
  };
  const recent = (r) => now - ((r.events[r.events.length - 1] || {}).ts || 0) < 30;   // it said something lately
  const labels = [], taken = [];
  const label = (text, x, y, color, bold, alpha, rank, dot, top) => labels.push([[].concat(text), x, y, color, bold, alpha === undefined ? 1 : alpha, rank || 0, dot, top]);
  const write = (text, x, y, color, bold, alpha) => {
    ctx.font = (bold ? "600 " : "") + "12px system-ui, -apple-system, 'Segoe UI', sans-serif";
    ctx.textAlign = "center"; ctx.textBaseline = "top"; ctx.globalAlpha = alpha === undefined ? 1 : alpha;
    ctx.lineWidth = 3; ctx.strokeStyle = C.surface; ctx.strokeText(text, x, y);
    ctx.fillStyle = color; ctx.fillText(text, x, y); ctx.globalAlpha = 1;
  };
  const shape = (risk, x, y, r) => {             // the tool's risk is its shape, not only its color
    ctx.beginPath();
    if (risk === "write") { ctx.moveTo(x, y - r); ctx.lineTo(x + r, y); ctx.lineTo(x, y + r); ctx.lineTo(x - r, y); ctx.closePath(); }
    else if (risk === "irreversible") {
      for (let i = 0; i < 6; i++) { const a = Math.PI / 2 + i * Math.PI / 3; ctx[i ? "lineTo" : "moveTo"](x + Math.cos(a) * r, y - Math.sin(a) * r); }
      ctx.closePath();
    } else ctx.arc(x, y, r * 0.9, 0, Math.PI * 2);
  };

  const draws = [];
  scene.hits = [];
  const CORE = [0, 0, 0], core = P(CORE), hoverRun = scene.hover && scene.hover.id;

  // the floor the shadows fall on, and the rim of the wheel the runs sit on
  draws.push({ z: 100, f: () => {
    ctx.fillStyle = C.accent; ctx.globalAlpha = 0.04; ring(DISC, FLOOR); ctx.fill();
    ctx.globalAlpha = 1; ctx.lineWidth = 1; ctx.strokeStyle = C.grid; ring(DISC, FLOOR); ctx.stroke();
    ring(RIM, 0); ctx.stroke();
  } });

  // above the harness: who asked for the runs shown
  const asks = Object.create(null), outside = shown.filter((r) => !r.parent), sources = [...new Set(outside.map(source))];
  sources.forEach((k, i) => {
    const b = 0.7 + i * Math.PI * 2 / sources.length, far = sources.length > 1 ? 0.95 : 0;
    const p = asks[k] = P([Math.cos(b) * far, ASKS, Math.sin(b) * far]);
    const count = outside.filter((r) => source(r) === k).length;
    ctx.font = "12px system-ui, -apple-system, 'Segoe UI', sans-serif";
    const half = ctx.measureText(SOURCES[k]).width / 2 + 9;
    taken.push([p.x - half, p.y - 11, p.x + half, p.y + 11]);     // no name is written across a plate
    draws.push({ z: 95, f: () => {
      ctx.font = "12px system-ui, -apple-system, 'Segoe UI', sans-serif";
      ctx.strokeStyle = C.axis; ctx.lineWidth = 1; ctx.setLineDash([3, 4]);
      ctx.beginPath(); ctx.moveTo(p.x, p.y + 11); ctx.lineTo(core.x, core.y); ctx.stroke();
      ctx.beginPath();
      if (ctx.roundRect) ctx.roundRect(p.x - half, p.y - 11, half * 2, 22, 11); else ctx.rect(p.x - half, p.y - 11, half * 2, 22);
      ctx.fillStyle = C.surface; ctx.fill(); ctx.stroke(); ctx.setLineDash([]);
      ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillStyle = C.ink2; ctx.fillText(SOURCES[k], p.x, p.y + 0.5);
    } });
    scene.hits.push({ x: p.x, y: p.y, r: 16, z: -50, title: SOURCES[k], body: "Who asked", more: count + (count === 1 ? " of the agents shown was asked from here" : " of the agents shown were asked from here") });
  });

  const seat = new Map(), models = new Set(shown.map((r) => r.model).filter(Boolean));
  scene.cast.forEach(({ r, key }, i) => {
    const place = scene.seats.get(key), slot = spread(place.at), home = [Math.cos(slot) * RIM, 0, Math.sin(slot) * RIM];
    const born = calm ? 1 : Math.min(ease((now - place.born) / 0.9), opening ? ease((since - 0.1 - i * 0.05) / 0.45) : 1);
    seat.set(r.id, { key, slot, home, born, pos: mix(CORE, home, born) });
  });
  const hubName = shown.every((r) => r.via) ? [...new Set(shown.map((r) => r.via))].join(", ") : "Harness";

  shown.forEach((r) => {
    const { key, slot, home, born, pos } = seat.get(r.id);
    const a = P(pos), running = r.status === "running", waiting = waits(r);
    const o = verdict(r), inFocus = r.id === star, atWork = running && !waiting && recent(r);
    const says = waiting ? (r.asks.some((x) => x.open) ? "Waiting for you" : "Waiting for an approval") : o.text;

    // the run on stage is open; one under the pointer only lifts, and the others step back from it
    // it opens as it reaches the front, and folds as the wheel carries it away: a dial at the side would sit on the others
    const want = inFocus ? Math.max(0, Math.min(1, (Math.cos(slot + scene.yaw + Math.PI / 2) - 0.6) / 0.25)) : 0, lift = calm ? +(r.id === hoverRun) : (scene.lift.get(key) || 0) + (+(r.id === hoverRun) - (scene.lift.get(key) || 0)) * 0.25;
    if (Math.abs(+(r.id === hoverRun) - lift) > 0.01) busy = true;
    scene.lift.set(key, lift);
    let g = scene.glow.get(key) || 0;
    g = calm ? want : g + (want - g) * 0.14;
    if (Math.abs(want - g) < 0.01) g = want; else busy = true;
    scene.glow.set(key, g);
    const dim = hoverRun && hoverRun !== r.id ? 0.5 : 1, A = (z) => fog(z) * dim;
    const size0 = running ? 0.25 : 0.2, radius = Math.max(9, (size0 + (0.4 - size0) * g) * a.k * born) * (1 + 0.14 * lift);

    // spin-up: a ring leaves the harness as the run appears
    const age = now - r.t0;
    if (!calm && age >= 0 && age < 1.3) draws.push({ z: 99, f: () => {
      ctx.globalAlpha = 1 - age / 1.3; ctx.strokeStyle = C.accent; ctx.lineWidth = 2;
      ring(0.5 + age * 1.6, 0); ctx.stroke(); ctx.globalAlpha = 1;
    } });

    // its shadow on the floor, and the spoke back to the harness
    // the agent that started it, which may be on a later turn by now
    const by = runs.get(r.parent), from0 = by && (seat.has(by.id) ? by : shown.find((x) => x.agent === by.agent && x !== r)), giver = from0 && seat.get(from0.id), under = P([pos[0], FLOOR, pos[2]]);
    draws.push({ z: 98, f: () => {
      ctx.globalAlpha = 0.07 * dim * born; ctx.fillStyle = "#000000";
      ctx.beginPath(); ctx.ellipse(under.x, under.y, radius * 0.95, radius * 0.95 * sp * 0.85, 0, 0, Math.PI * 2); ctx.fill();
      const far = Math.hypot(a.x - core.x, a.y - core.y) || 1, stop = Math.max(0, 1 - radius / far);
      ctx.globalAlpha = 1;
      if (giver) return;
      ctx.globalAlpha = dim; ctx.strokeStyle = g > 0.5 ? C.accent : C.grid; ctx.lineWidth = 1 + g * 0.75;
      ctx.beginPath(); ctx.moveTo(core.x, core.y);
      ctx.lineTo(core.x + (a.x - core.x) * stop, core.y + (a.y - core.y) * stop); ctx.stroke(); ctx.globalAlpha = 1;
    } });

    // work it was handed by another agent: a low curve across the wheel, in colour when it touches the one on stage
    const kin = inFocus || (from0 && from0.id === star) || r.id === hoverRun;
    const bend = giver && [P(giver.pos), P([(giver.pos[0] + pos[0]) * 0.28, 0.35, (giver.pos[2] + pos[2]) * 0.28]), a];
    const curve = (u) => ({ x: (1 - u) * (1 - u) * bend[0].x + 2 * u * (1 - u) * bend[1].x + u * u * bend[2].x,
                            y: (1 - u) * (1 - u) * bend[0].y + 2 * u * (1 - u) * bend[1].y + u * u * bend[2].y });
    if (giver) draws.push({ z: 96, f: () => {
      ctx.globalAlpha = (kin ? 0.75 : 0.8) * dim * born; ctx.strokeStyle = kin ? C.accent : C.grid; ctx.lineWidth = kin ? 1.25 : 1; ctx.setLineDash(kin ? [2, 5] : []);
      ctx.beginPath(); ctx.moveTo(bend[0].x, bend[0].y); ctx.quadraticCurveTo(bend[1].x, bend[1].y, a.x, a.y); ctx.stroke();
      ctx.setLineDash([]); ctx.globalAlpha = 1;
    } });

    // its tools, to the right and the left of its dial, those it used first; the other agents keep theirs out of the picture
    const spots = Object.create(null), kit = g > 0 ? r.tools.slice().sort((p, q) => (r.used[q.name] || 0) - (r.used[p.name] || 0)).slice(0, 6) : [];
    kit.forEach((tool, k) => {
      const b = slot + (k % 2 ? -1 : 1) * (Math.PI / 2 + [-0.1, 0.36, -0.52][k >> 1]);
      const q = P(mix(CORE, [home[0] + Math.cos(b) * 1.72, FLOOR * 0.4, home[2] + Math.sin(b) * 1.72], born));
      const mine = r.queue.filter((x) => (x.alias || x.tool) === tool.name && !FINAL.has(x.state));
      const doing = mine.some((x) => x.state === "running");
      const ran = r.used[tool.name] || 0, used = ran || mine.length;     // allowed, asked for and ran are three things
      const size = Math.max(5.5, 0.15 * q.k * born);
      const gap = Math.hypot(q.x - a.x, q.y - a.y) || 1, edge = Math.min(0.9, radius / gap);
      const from = q.from = { x: a.x + (q.x - a.x) * edge, y: a.y + (q.y - a.y) * edge };
      const tint = !used ? C.axis : tool.risk === "irreversible" ? C.critical : tool.risk === "write" ? C.serious : C.axis;
      const show = g;
      spots[tool.name] = q;
      draws.push({ z: q.z, f: () => {
        ctx.globalAlpha = (used ? 1 : 0.42) * A(q.z) * show;
        ctx.strokeStyle = C.grid; ctx.lineWidth = ran > 1 ? 1.75 : 1; ctx.beginPath(); ctx.moveTo(from.x, from.y); ctx.lineTo(q.x, q.y); ctx.stroke();
        if (doing) { ctx.beginPath(); ctx.arc(q.x, q.y, size * 2.1, 0, Math.PI * 2); ctx.fillStyle = C.accent; ctx.globalAlpha = 0.22; ctx.fill(); ctx.globalAlpha = A(q.z) * show; }
        if (!used) ctx.setLineDash([3, 3]);
        shape(tool.risk, q.x, q.y, size);
        ctx.fillStyle = doing ? C.accent : C.surface; ctx.fill();
        ctx.lineWidth = used && tool.risk === "irreversible" ? 2.5 : 1.5;
        ctx.strokeStyle = tint; ctx.stroke(); ctx.setLineDash([]);
        if (size >= 8.5) glyph(riskIcon(tool.risk), q.x, q.y, size * 1.15, doing ? "#ffffff" : used ? (tint === C.axis ? C.ink2 : tint) : C.axis);
        ctx.globalAlpha = 1;
        if (born > 0.9 && g > 0.6)
          label(tool.name + (ran > 1 ? " \u00d7" + ran : ""), q.x, q.y + size + 4, doing ? C.ink : C.ink2, doing, A(q.z) * show, inFocus ? 2 : 1);
      } });
      scene.hits.push({ x: q.x, y: q.y, r: size + 6, z: q.z, id: r.id, tool: tool.name, title: tool.name,
                        body: (tool.risk || "read") + " tool of " + r.agent,
                        more: ran ? "Ran " + ran + (ran === 1 ? " time" : " times") + " in this run"
                          : used ? "Asked for, and has not run yet" : "Allowed, not used in this run" });
    });

    // actions: one mark per call the model has asked for
    r.queue.forEach((q, j) => {
      const target = spots[q.alias || q.tool] || spots[q.tool];
      if (!target) return;
      const from = target.from || a;
      const since = calm ? 9 : now - q.t, along = (p) => between(from, target, p);
      let p = 0.2, fill = C.surface, stroke = C.accent, mark = "", dash = true, fade = 1, size = 4.5;
      if (q.state === "queued") p = 0.2 + j * 0.05;
      else if (q.state === "approval") { p = 0.5; fill = C.serious; stroke = C.serious; mark = "?"; dash = false; size = 6.5; }
      else if (q.state === "approved") { p = 0.5 + 0.08 * ease(since / 0.3); fill = C.accent; dash = false; }
      else if (q.state === "running") { p = 0.5 + 0.5 * ease(since / 0.5); fill = C.accent; dash = false; size = 5.5; }
      else if (q.state === "done") { p = 1 - ease(since / 0.6); fill = C.good; stroke = C.good; mark = "\u2713"; dash = false; fade = running ? Math.max(0, 1 - (since - 0.6) / 1.2) : 0; }
      else { p = 0.5 - 0.28 * ease(since / 0.5); fill = C.critical; stroke = C.critical; mark = "\u2715"; dash = false; size = 6.5; }
      if (fade <= 0) return;
      const at2 = along(p);
      draws.push({ z: -90, f: () => {
        ctx.globalAlpha = fade * dim;
        ctx.strokeStyle = C.accent; ctx.lineWidth = dash ? 1.25 : 2; ctx.setLineDash(dash ? [3, 4] : []);
        ctx.beginPath(); ctx.moveTo(from.x, from.y); ctx.lineTo(target.x, target.y); ctx.stroke(); ctx.setLineDash([]);
        if (q.state === "approval") {              // a gate across the link, closed
          const dx = target.x - from.x, dy = target.y - from.y, len = Math.hypot(dx, dy) || 1, nx = -dy / len * 9, ny = dx / len * 9;
          const bar = along(0.6), pulse = calm ? 1 : 0.55 + 0.45 * Math.abs(Math.sin(now * 3));
          ctx.globalAlpha = pulse * dim; ctx.strokeStyle = C.serious; ctx.lineWidth = 3;
          for (const off of [-3, 3]) {
            ctx.beginPath(); ctx.moveTo(bar.x + nx + dx / len * off, bar.y + ny + dy / len * off);
            ctx.lineTo(bar.x - nx + dx / len * off, bar.y - ny + dy / len * off); ctx.stroke();
          }
          ctx.globalAlpha = fade * dim;
        }
        ctx.beginPath(); ctx.arc(at2.x, at2.y, size, 0, Math.PI * 2);
        ctx.fillStyle = fill; ctx.fill(); ctx.lineWidth = 1.5; ctx.strokeStyle = stroke;
        if (dash) ctx.setLineDash([2, 2]);
        ctx.stroke(); ctx.setLineDash([]);
        if (mark) {
          ctx.font = "700 9px system-ui, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
          ctx.fillStyle = fill === C.serious ? "#0b0b0b" : "#ffffff"; ctx.fillText(mark, at2.x, at2.y + 0.5);
        }
        ctx.globalAlpha = 1;
      } });
    });

    // Its trace, on the dial: the latest steps in order, the newest at the right front, the older ones
    // round to the left and fading. Each new step turns the dial by one place. A call that went well is
    // one filled step, not a call and an answer. The other agents show only what went wrong or needs a look.
    const mark = scene.mark && scene.mark.id === r.id ? scene.mark.i : Infinity;          // a step pointed at in the row below may be an old one
    const base0 = Math.max(0, Math.min(r.rows.length - 60, mark - 30)), recentRows = r.rows.slice(base0, base0 + 60), done = new Map(), rows = [], open = [];
    recentRows.forEach((q, i) => {
      if (q.ev === "tool_call") open.push(i);
      else if (q.ev === "tool_result" || q.ev === "tool_failed") {      // it answers the oldest call of that tool that has no answer yet
        const j = open.find((x) => recentRows[x].tool === q.tool);
        if (j !== undefined) {
          open.splice(open.indexOf(j), 1);
          if (q.kind === "good") { done.set(j + base0, i + base0); return; }
        }
      }
      rows.push([q, i + base0]);
    });
    const hop = flow.hop && flow.hop.run === r.id ? flow.hop : null;
    // A run at work keeps its newest steps in view. A finished one that is replayed is shown as far as it has played,
    // and the rest faintly. With the pointer
    // on the picture or on a step, or with a stage chosen, every step is shown in full, to be read.
    const upto = hop && hop.replay && !running && !scene.inside && !scene.mark && !scene.stage ? hopAt(hop, r) : Infinity;
    const faint = (q) => q.n > upto || (inFocus && scene.stage && stageOf(q.ev) !== scene.stage);   // or not the stage the reader chose
    let places = 0;
    const seats = rows.map(([q], i) => { if (i && rows[i - 1][0].turn !== q.turn) places += 0.5; return places++; });
    const R = 1.12 * born, step = 0.4, head = slot + 1.15;
    const upTo = (n) => { let j = -1; rows.forEach(([q], i) => { if (q.n <= n) j = i; }); return j; };
    const marked = rows.findIndex(([, i]) => i === mark || done.get(i) === mark);
    // it turns to the step being replayed or pointed at in the row below, else to the newest; under the pointer it holds still
    const goal = seats[marked >= 0 ? marked : upto < Infinity ? Math.max(upTo(upto), 0) : rows.length - 1] || 0;
    let roll = scene.roll.has(r.id) ? scene.roll.get(r.id) : goal;
    if (!(scene.inside && scene.hover && scene.hover.id === r.id) || calm || g < 0.5) { const d = goal - roll; if (calm || Math.abs(d) < 0.02 || Math.abs(d) > 40) roll = goal; else { roll += d * 0.12; busy = true; } }
    scene.roll.set(r.id, roll);
    const on = (place) => { const b = head + (place - roll) * step; return P([pos[0] + Math.cos(b) * R, 0, pos[2] + Math.sin(b) * R]); };
    const seen = (place) => { const d = roll - place; return Math.max(0, Math.min(1, d < 0 ? 1 + d + 1.4 : (TRAIL - d) / 3)); };   // how much of a step is left at the ends of the trail
    if (g < 1) draws.push({ z: a.z + 0.001, f: () => {              // trouble in a run that is not open: a thick piece of rim for each
      ctx.lineCap = "butt";
      rows.filter(([q]) => q.kind === "bad" || q.kind === "warn").slice(-6).forEach(([q], i) => {
        const from = -Math.PI / 2 + i * 0.4;
        ctx.globalAlpha = A(a.z) * (1 - g); ctx.strokeStyle = toneOf(q.kind); ctx.lineWidth = q.kind === "bad" ? 4.5 : 3;
        ctx.beginPath(); ctx.arc(a.x, a.y, radius + 5, from + 0.05, from + 0.35); ctx.stroke();
      });
      ctx.lineCap = "round"; ctx.globalAlpha = 1;
    } });
    if (g > 0) {
      const track = (from, to, z) => draws.push({ z, f: () => {
        ctx.globalAlpha = g * A(a.z) * 0.45; ctx.strokeStyle = C.accent; ctx.lineWidth = 1;
        arc3(R, 0, pos[0], pos[2], from, to, 24); ctx.stroke(); ctx.globalAlpha = 1;
      } });
      track(-scene.yaw, Math.PI - scene.yaw, a.z + 0.5);                // the half behind the run
      track(Math.PI - scene.yaw, Math.PI * 2 - scene.yaw, a.z - 0.5);   // the half in front of it
      rows.forEach(([q, at], i) => {
        const part = seen(seats[i]);
        if (part <= 0) return;
        const p = on(seats[i]), lit = i === marked
          || (scene.hover && scene.hover.id === r.id && scene.hover.bead === at);
        const fresh = now - (r.t0 + q.t), pop = !calm && fresh >= 0 && fresh < 0.4 ? ease(fresh / 0.4) : 1;   // a new step grows into place
        if (pop < 1) busy = true;
        const size = Math.max(3, 0.098 * g * p.k) * pop * (lit ? 1.3 : 1) * (0.7 + 0.3 * part);
        const kind = done.has(at) ? "good" : q.kind, solid = kind !== "info", name = iconOf(q, r), opens = q.turn && (!i || rows[i - 1][0].turn !== q.turn);
        const b = head + (seats[i] - roll) * step, out = opens && P([pos[0] + Math.cos(b) * (R + 0.2), 0, pos[2] + Math.sin(b) * (R + 0.2)]);
        draws.push({ z: p.z < a.z ? a.z - 0.6 : a.z + 0.4, f: () => {      // over its half of the dial, and behind or in front of the run
          const tone = toneOf(kind);
          ctx.globalAlpha = A(p.z) * g * part * (faint(q) ? 0.3 : 1);
          ctx.beginPath();
          if (size >= 6 || kind === "good" || kind === "info") ctx.arc(p.x, p.y, size, 0, Math.PI * 2);
          else if (kind === "bad") ctx.rect(p.x - size, p.y - size, size * 2, size * 2);     // too small for an icon: a square went wrong,
          else { ctx.moveTo(p.x, p.y - size * 1.25); ctx.lineTo(p.x + size * 1.2, p.y + size); ctx.lineTo(p.x - size * 1.2, p.y + size); ctx.closePath(); }   // a triangle needs a look
          ctx.fillStyle = solid ? tone : C.surface; ctx.fill();
          ctx.lineWidth = 1.25; ctx.strokeStyle = tone; ctx.stroke();
          if (size >= 6) glyph(name, p.x, p.y, size * 1.4, solid ? (kind === "warn" || kind === "wait" ? "#0b0b0b" : "#ffffff") : tone);
          if (lit) { ctx.beginPath(); ctx.arc(p.x, p.y, size + 3.5, 0, Math.PI * 2); ctx.strokeStyle = C.accent; ctx.lineWidth = 2; ctx.stroke(); }
          ctx.globalAlpha = 1;
        } });
        if (out && g > 0.9 && part > 0.6) label(String(q.turn), out.x, out.y - 7, C.ink2, false, 0.8, 1.5);   // where a turn begins, its number
        if (g > 0.6 && part > 0.3) scene.hits.push({ x: p.x, y: p.y, r: size + 3, z: p.z, id: r.id, bead: at, turn: q.turn, title: q.text,
                          body: short(q.detail || "", 120), more: (q.turn ? "Turn " + q.turn : "Start") + ". Click to open it." });
      });
    }

    // the hop the diagram is playing now, live or replayed: the same dot, on this run's links
    if (hop) {
      const t = Math.min(1, (clock - hop.t0) / hop.dur), p = hop.back ? 1 - ease(t) : ease(t), key = hop.key;
      const tool = key.startsWith("loop>t:") && spots[key.slice(7)];
      let where = null;
      if (tool) where = (u) => between(tool.from || a, tool, u);
      else if (key.startsWith("h>a:") || key.startsWith("kids:")) where = giver ? curve : (u) => between(core, a, u);
      else if (key.startsWith("s>h:")) { const s = asks[key.slice(4)]; if (s) where = (u) => between(s, core, u); }
      else {                                       // a step inside the loop: along its ring to that step
        const j = upTo(hopAt(hop, r)), from = j > 0 ? seats[j - 1] : seats[j] - 1;
        if (j >= 0 && seen(seats[j]) > 0.3) where = (u) => on(from + (seats[j] - from) * u);     // a step that has left the dial is not played on it
      }
      if (where && (g > 0.5 || !key.startsWith("loop"))) draws.push({ z: -95, f: () => {
        for (let i = 3; i >= 0; i--) {             // the dot, and a short tail behind it
          const u = Math.max(0, Math.min(1, p - (hop.back ? -1 : 1) * i * 0.07)), q = where(u);
          ctx.globalAlpha = 1 - i * 0.27; ctx.beginPath(); ctx.arc(q.x, q.y, 5 - i * 0.9, 0, Math.PI * 2);
          if (hop.replay) { ctx.fillStyle = C.surface; ctx.fill(); ctx.strokeStyle = C.accent; ctx.lineWidth = 1.75; ctx.stroke(); }
          else { ctx.fillStyle = C.accent; ctx.fill(); }
        }
        ctx.globalAlpha = 1;
      } });
    }

    // the run itself: its rim says how it stands, its face says where it is
    const rim = running ? (waiting ? C.serious : C.accent) : o.kind === "good" ? C.good : o.kind === "warn" ? C.warning : C.critical;
    const doing = r.queue.find((x) => x.state === "running");
    const face = waiting ? "wait" : !running && r.status !== "ok" ? "stop"
      : r.stage === "tool" && doing ? riskIcon(doing.risk || r.risks[doing.tool]) : STAGE[r.stage] || "model";
    draws.push({ z: a.z - 0.01, f: () => {
      const al = A(a.z);
      if (g > 0) { ctx.globalAlpha = g * al; ctx.beginPath(); ctx.arc(a.x, a.y, radius + 5.5, 0, Math.PI * 2); ctx.strokeStyle = C.accent; ctx.lineWidth = 2; ctx.stroke(); }
      if (atWork && !calm) {                        // at work: a slow ring leaves it, wider for the one on stage
        const beat = (now * 0.55 + slot) % 1, u = beat < 0 ? beat + 1 : beat;
        ctx.beginPath(); ctx.arc(a.x, a.y, radius + 3 + u * (8 + 8 * g), 0, Math.PI * 2);
        ctx.strokeStyle = C.accent; ctx.globalAlpha = (0.3 + 0.2 * g) * (1 - u) * al; ctx.lineWidth = 2; ctx.stroke();
      }
      ctx.beginPath(); ctx.arc(a.x, a.y, radius, 0, Math.PI * 2);
      if (running || g > 0.5) {
        const grad = ctx.createRadialGradient(a.x - radius * 0.35, a.y - radius * 0.4, radius * 0.15, a.x, a.y, radius);
        grad.addColorStop(0, C.hi); grad.addColorStop(1, C.accent);
        ctx.globalAlpha = al; ctx.fillStyle = grad; ctx.fill();
      } else {                                      // finished, and not on stage: pale, so the eye goes to the work
        ctx.globalAlpha = 1; ctx.fillStyle = C.surface; ctx.fill(); ctx.globalAlpha = 0.14; ctx.fillStyle = C.accent; ctx.fill();
      }
      ctx.globalAlpha = al * (running || g > 0.5 ? 1 : 0.6); ctx.lineWidth = running || g > 0.5 ? 2 : 1.5; ctx.strokeStyle = rim; ctx.stroke();
      ctx.globalAlpha = al;
      if (running || g > 0.5) {
        glyph(face, a.x, a.y, radius * 1.05, C.accent, 3.6);    // a dark edge under the white, so it reads on the highlight
        glyph(face, a.x, a.y, radius * 1.05, "#ffffff");
      } else glyph(face, a.x, a.y, radius * 1.05, C.accent);
      if (!running || waiting) {                    // how it ended, or that it waits: a badge with a mark
        const bx = a.x + radius * 0.75, by = a.y - radius * 0.75, br = 6 + 2 * g, kind = waiting ? "wait" : o.kind;   // o is the verdict: a stop its test case expected is good
        ctx.beginPath(); ctx.arc(bx, by, br, 0, Math.PI * 2); ctx.fillStyle = rim; ctx.fill();
        ctx.lineWidth = 2; ctx.strokeStyle = C.surface; ctx.stroke();
        ctx.font = "700 " + (br + 2) + "px system-ui, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillStyle = kind === "warn" || kind === "wait" ? "#0b0b0b" : "#ffffff"; ctx.fillText(GLYPH[kind], bx, by + 0.5);
      }
      ctx.globalAlpha = 1;
      if (born > 0.6) {
        const front = P([pos[0] + Math.cos(-Math.PI / 2 - scene.yaw) * R, 0, pos[2] + Math.sin(-Math.PI / 2 - scene.yaw) * R]).y + 12;   // the nearest point of its dial
        const y = a.y + radius + 6 + Math.max(0, front - a.y - radius) * g;
        const last = r.rows[r.rows.length - 1], now2 = running && !waiting && last ? last.text.replace(/^Running /, "") : says;   // what it is doing now
        ctx.font = (inFocus ? "600 " : "") + "12px system-ui, -apple-system, 'Segoe UI', sans-serif";
        const lines = wrapName(ctx, r.agent, inFocus ? 300 : Math.max(84, Math.min(150, w / 6.5))), hue = models.size > 1 && r.model && hueOf(r.model).match(/m(\d)$/);
        if (w >= 560 || inFocus || waiting || o.kind === "bad" || r.id === hoverRun) label(lines, a.x, y, running || inFocus ? C.ink : C.ink2, inFocus, Math.max(al, 0.75), inFocus ? 6 : 3 + lift, hue ? HUES[hue[1]] : "", inFocus ? undefined : a.y - radius - 9);
        if (g > 0.6 || waiting) label(short(now2, 48), a.x, y + 1 + 14 * lines.length, waiting ? C.ink : C.ink2, false, g > 0.6 ? g : 1, inFocus ? 5 : 2.5);
      }
    } });
    const holds = nav.level === "fleet" || (nav.level === "agent" && nav.agent === r.agent);   // a click here can hold it in focus
    scene.hits.push({ x: a.x, y: a.y, r: radius + 4, z: a.z, id: r.id, title: r.agent + ": " + says,
                      body: short(r.task || r.id, 90),
                      more: "Turn " + r.steps + ", " + Number(r.tokens || 0).toLocaleString() + " tokens" + (r.via ? "" : ", " + money(r.dollars))
                        + (r.model ? ", " + mshort(r.model) : "") + ". Click to " + (inFocus || !holds ? "open it." : "trace it.")
                        + (inFocus && rows.length > TRAIL ? " Its dial shows the latest steps; the row below has all of them." : "") });
    // While a run is open, the whole of its ring keeps it open: without this, a ring that
    // opens under the pointer carries its steps away from it, closes, and opens again.
    if (g > 0) scene.hits.push({ x: a.x, y: a.y, r: R * a.k * wide + 10, z: 1e6, id: r.id, quiet: true });   // behind everything: any real target wins
  });
  for (const m of [scene.glow, scene.lift]) for (const k of m.keys()) if (!scene.seats.has(k)) m.delete(k);
  for (const id of scene.roll.keys()) if (!seat.has(id)) scene.roll.delete(id);

  if (opening) draws.push({ z: 50, f: () => {
    for (const lag of [0, 0.16]) {                 // two rings run out over the floor, and fade
      const u = (since - lag) / 0.8;
      if (u <= 0 || u >= 1) continue;
      ctx.globalAlpha = (1 - u) * 0.7; ctx.strokeStyle = C.accent; ctx.lineWidth = 0.5 + 2.5 * (1 - u);
      ring(DISC * ease(u), FLOOR * ease(u)); ctx.stroke();
    }
    const flash = 1 - since / 0.35;                // and the hub is bright for a moment
    if (flash > 0) {
      ctx.globalAlpha = flash * 0.45; ctx.fillStyle = C.accent;
      ctx.beginPath(); ctx.arc(core.x, core.y, (0.3 + 1.1 * (1 - flash)) * core.k, 0, Math.PI * 2); ctx.fill();
    }
    ctx.globalAlpha = 1;
  } });

  // the harness: the hub of the wheel, with a spoke toward every seat
  const held = shown.some(waits);
  draws.push({ z: 0, f: () => {
    ctx.strokeStyle = held ? C.serious : C.accent; ctx.lineWidth = 2; ring(0.42, 0); ctx.stroke();
    ctx.strokeStyle = C.accent; ctx.lineWidth = 1;
    for (let i = 0; i < 8; i++) {
      const b = i * Math.PI / 4 - Math.PI / 2, p0 = P([Math.cos(b) * 0.15, 0, Math.sin(b) * 0.15]), p1 = P([Math.cos(b) * 0.42, 0, Math.sin(b) * 0.42]);
      ctx.beginPath(); ctx.moveTo(p0.x, p0.y); ctx.lineTo(p1.x, p1.y); ctx.stroke();
    }
    ring(0.13, 0); ctx.fillStyle = C.accent; ctx.fill();
    label(hubName, core.x, core.y + 0.38 * core.k, C.ink2, false, 1, 4);
  } });
  scene.hits.push({ x: core.x, y: core.y, r: 0.42 * core.k, z: 0, hub: true, title: hubName,
                    body: map.run ? "Click to follow the latest work again." : "Following the latest work.",
                    more: scene.shown + (scene.agents > scene.shown ? " of " + scene.agents : "") + (scene.agents === 1 ? " agent shown" : " agents shown") + (held ? ". A run is waiting for a person." : "") });

  draws.sort((m, k) => k.z - m.z).forEach((d) => d.f());
  // Names never sit on each other: the more important is written first, and one that would
  // cover it goes above its sphere or down a line, or is left out. A number stays where it is or goes.
  labels.sort((m, k) => k[6] - m[6]).forEach(([lines, x, y, color, bold, alpha, rank, dot, top]) => {
    if (alpha < 0.15) return;
    ctx.font = (bold ? "600 " : "") + "12px system-ui, -apple-system, 'Segoe UI', sans-serif";
    const half = Math.max(...lines.map((t) => ctx.measureText(t).width)) / 2 + 4 + (dot ? 5 : 0), tall = lines.length * 14;
    x = Math.max(half, Math.min(w - half, x)); y = Math.min(y, hgt - tall - 1);
    for (const down of rank === 1.5 ? [0] : top === undefined ? [0, 14, 28] : [0, top - tall - y, 14]) {
      const box = [x - half, y + down, x + half, y + down + tall];
      if (box[3] > hgt || taken.some((t) => box[0] < t[2] && box[2] > t[0] && box[1] < t[3] && box[3] > t[1])) continue;
      taken.push(box);
      lines.forEach((t, i) => write(t, x + (dot && !i ? 5 : 0), y + down + i * 14, color, bold, alpha));
      if (dot) {
        ctx.globalAlpha = alpha; ctx.fillStyle = dot; ctx.beginPath();
        ctx.arc(x - ctx.measureText(lines[0]).width / 2 - 3, y + down + 6.5, 3.5, 0, Math.PI * 2); ctx.fill(); ctx.globalAlpha = 1;
      }
      return;
    }
  });
  if (scene.agents > scene.shown) {
    ctx.font = "11.5px system-ui, -apple-system, 'Segoe UI', sans-serif"; ctx.textAlign = "left"; ctx.textBaseline = "bottom"; ctx.fillStyle = C.ink2;
    ctx.fillText(scene.shown + " of " + scene.agents + " agents", 6, hgt - 6);
  }
  scene.hits.sort((m, k) => k.z - m.z);          // the nearest thing under the pointer wins
  if (scene.inside && !scene.drag) {             // the picture moved under a pointer that did not
    const s = sceneHit(scene.px, scene.py);
    if (!sameHit(s, scene.hover)) { scene.hover = s; busy = true; canvas.classList.toggle("over", !!s && !s.quiet); document.getElementById("tip").hidden = true; }
  }
  lanes(now, calm);

  // It turns by itself only while something is happening and the reader is not reaching
  // for it: not under the pointer, not while a run is held in focus, not with motion off.
  // A run at work is drawn on every frame. A replay, or a run that only waits for a person,
  // is drawn on far fewer.
  // A run that has said nothing for half a minute is drawn when its next event comes.
  // Every frame only around something that just happened; a run that has been at work for a
  // while, as a coding session is for hours, is drawn about 19 times a second like a replay.
  const just = (r) => now - (r.t0 + ((r.rows[r.rows.length - 1] || {}).t || 0)) < 3;
  const working = (r) => r.status === "running" && !waits(r) && recent(r);
  const moving = shown.some((r) => (working(r) && just(r)) || now - (r.tEnd || 0) < 2.5);
  const slow = shown.some((r) => waits(r) || working(r)) || (flow.hop && clock - flow.hop.t0 < flow.hop.dur + 80);
  if (window.SARATHI_FREEZE || scene.drag || away()) return;       // out of sight, nothing is drawn
  if (!calm && !scene.inside && !map.run && scene.to === null && Math.abs(scene.vel) < 0.0004 && (moving || slow)) {
    const sway = 0.06 * Math.sin((clock - scene.swayAt) / 3200);    // it sways a little about the run in focus, and stays with it
    scene.yaw += sway - scene.sway; scene.sway = sway;
  }
  if (busy || (!calm && moving)) drawSoon();
  else if (!calm && slow && !scene.wait) scene.wait = setTimeout(() => { scene.wait = 0; drawSoon(); }, 42);
}

// ---------------------------------------------------------------- the steps of the run in focus
// The same steps as the ring, as a row of buttons under the picture: this is how the trace
// is read with a keyboard or a screen reader. It is rebuilt only when the run changes.
const TRACE_HINT = "Point at a step, here or in the picture, to see what happened. Click it to open that turn.";
function markStep(r, i) {
  const q = r.rows[i];
  scene.mark = q ? { id: r.id, i } : null;
  document.getElementById("traceDetail").textContent = !q ? TRACE_HINT
    : (q.turn ? "Turn " + q.turn : "Start") + ", " + q.t.toFixed(1) + " s in: " + q.text + (q.detail ? ". " + short(q.detail, 180) : "");
  drawSoon();
}
function traceSync() {
  const r = runs.get(map.focus), box = document.getElementById("trace"), steps = document.getElementById("traceSteps");
  box.hidden = !r; document.getElementById("traceRow").hidden = !r;
  if (!r) return;
  const key = [r.id, r.events.length, r.status, r.steps, r.tokens, map.run === r.id, r.asks.some((x) => x.open), r.evals.length].join(":");
  // The row moves by itself only while the reader is not using it: not pointing at it, not
  // holding a step, and not having moved it in the last few seconds. Asked only when the row
  // is about to move: reading its position on every frame would make the browser lay out.
  const free = () => {
    if (Math.abs(steps.scrollLeft - scene.rowPut) > 2) { scene.rowAt = performance.now(); scene.rowPut = steps.scrollLeft; }
    return !scene.rowIn && !scene.mark && performance.now() - scene.rowAt > 8000;
  };
  const put = (x) => { steps.scrollLeft = x; scene.rowPut = steps.scrollLeft; };
  if (key !== scene.key) {
    scene.key = key;
    const held = tally(r).held;
    const atEnd = steps.scrollLeft + steps.clientWidth >= steps.scrollWidth - 24;
    document.getElementById("traceName").textContent = r.agent;
    document.getElementById("traceStory").textContent = storyOf(r);
    flowOf(r).forEach((f, i) => {
      scene.stages[i].className = "fstage " + f.tone; scene.stages[i].lastChild.textContent = f.text; scene.stages[i].hidden = !!f.hide;
    });
    document.getElementById("traceState").textContent = (held ? (tally(r).mine ? "Waiting for you" : "Waiting for an approval") : verdict(r).text) + ". Turn " + r.steps + ", "
      + Number(r.tokens || 0).toLocaleString() + " tokens" + (r.via ? "" : ", " + money(r.dollars)) + (r.model ? ", " + mshort(r.model) : "") + ".";
    document.getElementById("traceFollow").hidden = map.run !== r.id;
    if (scene.traceId !== r.id || scene.chips.length > r.rows.length) {   // another run: start the row again
      scene.traceId = r.id; scene.chips = []; scene.mark = null; steps.replaceChildren(); scene.rowPut = steps.scrollLeft;
      if (scene.stage) drawSoon();                                        // the picture was drawn with the old stage
      scene.stage = ""; scene.stages.forEach((b) => b.setAttribute("aria-pressed", "false"));
      document.getElementById("traceDetail").textContent = TRACE_HINT;
    }
    for (let i = scene.chips.length; i < r.rows.length; i++) {            // the same run: add only its new steps
      const q = r.rows[i], turn = q.turn ? "Turn " + q.turn : "Start";
      const b = h("button", { class: "tstep " + q.kind, type: "button", "aria-label": turn + ": " + q.text,
                              onclick: () => openRun(r.id, q.turn), onmouseenter: () => markStep(r, i), onfocus: () => markStep(r, i),
                              onmouseleave: () => markStep(r, scene.chips.indexOf(document.activeElement)),   // a step held by the keyboard stays held
                              onblur: () => markStep(r, -1) },
                  svgIcon(iconOf(q, r)), h("span", {}, short(q.text, 38)));
      steps.append(h("li", !i || r.rows[i - 1].turn !== q.turn ? { class: "turn", "data-turn": turn } : {}, b));
      scene.chips.push(b);
    }
    if (atEnd && free()) put(steps.scrollWidth);                            // stay with the newest step
    scene.shownAs = "";
  }
  // the step being played, the steps a replay has not reached, and the one under the pointer
  const hop = flow.hop && flow.hop.run === r.id ? flow.hop : null, n = hop ? hopAt(hop, r) : -1, replay = !!(hop && hop.replay);
  const hot = scene.hover && scene.hover.id === r.id && scene.hover.bead !== undefined ? scene.hover.bead : -1;
  const shownAs = [n, replay, hot, scene.inside, !!scene.mark, scene.stage].join(":");
  if (shownAs === scene.shownAs) return;
  scene.shownAs = shownAs;
  let last = -1;
  r.rows.forEach((q, i) => { if (q.n <= n) last = i; });
  scene.chips.forEach((b, i) => {
    b.classList.toggle("now", i === last); b.classList.toggle("hot", i === hot);
    b.classList.toggle("later", replay && !scene.inside && !scene.mark && !scene.stage && r.rows[i].n > n);
    b.classList.toggle("off", !!scene.stage && stageOf(r.rows[i].ev) !== scene.stage);
  });
  const el = scene.chips[replay ? last : hot];
  if (el && free()) put(el.parentNode.offsetLeft - steps.clientWidth / 2);   // moves the row only, never the page
}

// The same runs on one clock. Each is a lane, and time runs from left to right for all of
// them alike: runs that work at the same time sit under each other, and a run handed over
// by another sits under its caller and starts where it was called. A mark is a step, placed
// at the moment it was recorded.
// How much time the timeline covers (seconds; 0 is everything shown), and where a tick may fall.
const RANGES = [[15, "15 s"], [60, "1 min"], [300, "5 min"], [1800, "30 min"], [0, "All"]];
const TICKS = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 21600, 43200, 86400];
const dur = (sec) => sec < 60 || (sec < 120 && sec % 60) ? Math.round(sec) + " s" : sec < 7200 ? +(sec / 60).toFixed(1) + " min" : +(sec / 3600).toFixed(1) + " h";
function lanesSync(shown, now, calm) {
  const live = shown.some((r) => r.status === "running");
  const endOf = (r) => r.tEnd || r.t0 + ((r.rows[r.rows.length - 1] || {}).t || 0);
  const last = live ? now : Math.max(...shown.map(endOf));    // a finished trace is read at its own last moment
  const first = Math.min(...shown.map((r) => r.t0));
  if (scene.until && (!scene.range || scene.until >= last)) scene.until = 0;      // caught up: it follows again
  const end = scene.until || last, span = scene.range || Math.max(end - first, 1), from = end - span;
  Object.assign(scene, { tlEnd: end, tlSpan: span, tlFirst: first });
  // While it follows live work the clock moves it: more often when a short time fills the width.
  const every = span <= 20 ? 250 : span <= 90 ? 500 : 1000, follows = live && !scene.until;
  if (follows && !calm && !scene.clock && !away()) scene.clock = setTimeout(() => { scene.clock = 0; drawSoon(); }, every);
  if (scene.pressed) return;                                  // a press on a lane is not rebuilt away before it is a click
  const key = [map.focus, scene.range, scene.until, follows ? Math.floor(now * 1000 / every) : 0,
               ...shown.map((r) => [r.id, r.events.length, r.status, r.asks.some((x) => x.open)].join("."))].join(":");
  if (key === scene.lanesKey) return;
  scene.lanesKey = key;
  const at = (t) => (t - from) / span * 100;
  const step = TICKS.find((x) => span / x <= 7) || Math.ceil(span / 6 / 86400) * 86400, ticks = [];
  for (let k = 1; k * step < span * 0.97; k++)
    ticks.push(h("span", { style: "right:" + (k * step / span * 100).toFixed(2) + "%" }, "\u2212" + dur(k * step)));
  scene.rangeBtns.forEach((b) => b.setAttribute("aria-pressed", String(+b.dataset.range === scene.range)));
  const live1 = document.getElementById("tlLive");
  live1.textContent = scene.until ? (live ? "Back to live" : "Back to latest") : live ? "Live" : "Latest";
  live1.setAttribute("aria-pressed", String(!scene.until)); live1.className = "btn" + (follows ? " live" : "");
  document.getElementById("tlEarlier").setAttribute("aria-disabled", String(!scene.range || from <= first));
  document.getElementById("tlLater").setAttribute("aria-disabled", String(!scene.until));
  document.getElementById("tlSpan").textContent = (scene.range ? (scene.until ? "" : "Last ") + dur(span) : "All " + dur(span))
    + ", " + clock(from) + " to " + (follows ? "now" : clock(end));
  document.getElementById("lanes").setAttribute("style", "--tick:" + (step / span * 100).toFixed(3) + "%");
  const ids = new Set(shown.map((r) => r.id)), under = (r) => ids.has(r.parent) && r.parent !== r.id;
  const sorted = [], depth = new Map();
  const walk = (r, d) => {                                   // a run handed over sits under its caller, at any depth
    if (depth.has(r.id)) return;
    depth.set(r.id, d); sorted.push(r);
    shown.filter((c) => under(c) && c.parent === r.id).forEach((c) => walk(c, d + 1));
  };
  shown.filter((r) => !under(r)).forEach((r) => walk(r, 0));
  shown.forEach((r) => walk(r, 0));                          // two runs that name each other: neither is lost
  // An agent's runs that follow each other share one lane: a lane is an agent, not a turn. Runs of one
  // agent that overlap get a lane each. A run handed over stays under the lane of the run that called it.
  const lanes = [], laneOf = new Map();
  for (const r of sorted) {
    const mark = depth.get(r.id) + "|" + r.agent + "|" + (under(r) ? laneOf.get(r.parent) : "");
    let lane = lanes.find((x) => x.mark === mark && endOf(x.runs[x.runs.length - 1]) <= r.t0 && x.runs[x.runs.length - 1].status !== "running");
    if (!lane) lanes.push(lane = { mark, runs: [], n: lanes.length });
    lane.runs.push(r); laneOf.set(r.id, lane.n);
  }
  const using = ((document.activeElement || {}).dataset || {}).run, names = new Map();   // only a lane's name carries a run
  document.getElementById("lanes").replaceChildren(...lanes.map((lane) => {
    const r = lane.runs.find((x) => x.id === map.focus) || lane.runs[lane.runs.length - 1];      // the run the lane speaks for
    const t = tally(r), held = t.held, doing = r.rows[r.rows.length - 1];
    const says = held ? (t.mine ? "Waiting for you" : "Waiting for an approval")
      : r.status === "running" && doing ? doing.text : verdict(r).text;      // at work: what it is doing now
    const drawn = lane.runs.flatMap((x) => {
      const stop = x.status === "running" ? last : endOf(x), wait = x === r && held;
      const lo = Math.max(0, at(x.t0)), hi = Math.min(100, at(stop));     // what lies outside the time shown is not drawn
      const bar = hi >= 0 && lo <= 100 && h("i", { class: "lbar" + (wait ? " held" : "") + (x.id === map.focus ? " on" : "") });
      if (bar) { bar.style.left = lo + "%"; bar.style.width = Math.max(0, hi - lo) + "%"; }
      return [bar, ...x.rows.filter((q) => x.t0 + q.t >= from && x.t0 + q.t <= end).slice(-120).map((q) => {
        const m = h("i", { class: "lmark " + q.kind, title: q.text + " (" + clock(x.t0 + q.t) + ", " + q.t.toFixed(1) + " s into the run)" });
        m.style.left = at(x.t0 + q.t) + "%";
        return m;
      })];
    });
    const pickAt = (e) => {                          // the run under the pointer, else the lane's latest
      const box = e.currentTarget.getBoundingClientRect(), when = from + (e.clientX - box.left) / (box.width || 1) * span;
      scene.pick((lane.runs.find((x) => x.t0 <= when && when <= (x.status === "running" ? last : endOf(x))) || r).id);
    };
    const d = depth.get(r.id), on = lane.runs.some((x) => x.id === map.focus);
    for (const x of lane.runs) names.set(x.id, null);
    const name = h("button", { class: "lname" + (d ? " child" : ""), type: "button", title: short(r.task || r.id, 90),
                    "data-run": r.id, style: d > 1 ? "padding-left:" + (4 + 14 * (d - 1)) + "px" : null,
                    "aria-label": r.agent + ": " + says + (lane.runs.length > 1 ? ", " + lane.runs.length + " runs" : "")
                      + (under(r) ? ", handed over by " + runs.get(r.parent).agent : "")
                      + (modelOf(lane.runs) ? ", on " + modelOf(lane.runs) : ""),
                    onclick: () => scene.pick(r.id) }, r.agent);
    for (const x of lane.runs) names.set(x.id, name);
    const model = modelOf(lane.runs);
    return h("div", { class: "lane" + (on ? " on" : "") }, name,
      h("span", { class: "lmodel" + hueOf(model), title: model ? "The model it is on: " + model : "" }, mshort(model)),
      h("div", { class: "ltrack", "aria-hidden": "true", onclick: pickAt }, drawn),
      h("span", { class: "lsays", title: says }, says));
  }), h("div", { class: "lane laxis", "aria-hidden": "true" }, h("span", {}, ""), h("span", { class: "lmodel" }, ""),
        h("div", { class: "ltrack" }, ticks, h("span", { class: "end", style: "right:0" }, follows ? "now" : clock(end))), h("span", {}, "")));
  if (using && names.has(using)) names.get(using).focus();    // the lane in use keeps the keyboard
}

function sceneHit(x, y) { return scene.hits.slice().reverse().find((s) => Math.hypot(s.x - x, s.y - y) <= s.r) || null; }
const sameHit = (m, k) => !!m === !!k && (!m || (m.id === k.id && m.bead === k.bead && m.tool === k.tool && m.hub === k.hub && m.title === k.title && m.quiet === k.quiet));

(function wireScene() {
  const canvas = document.getElementById("scene"), tip = document.getElementById("tip"), byId = (id) => document.getElementById(id);
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  palette();
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { palette(); drawSoon(); });
  window.addEventListener("resize", drawSoon);
  byId("sceneLegend").append(...LEGEND.map(([name, text]) => h("span", {}, svgIcon(name), text)),
    h("p", {}, "There is one sphere for each agent. The one at the front is on stage: its latest steps ride the dial around it, the newest at the right, and its tools stand beside it. "
      + "Click another agent, or turn the wheel, to bring it forward. A solid sphere is at work; a pale one has finished. A thick piece of rim is a step that needs a look or went wrong. "
      + "On the dial, a filled step went well (green), needs a look (yellow) or went wrong (red); an outlined step is routine; a number marks where a turn begins. "
      + "A tool is a circle if it only reads, a diamond if it writes and a hexagon if its action cannot be undone; dashed means allowed but not used. "
      + "A hollow moving dot is a replay, not live work. The row under the picture has every step."));

  // Choosing a run holds it in focus here and in the diagram above, and turns it to face the reader.
  const pickRun = (id) => {
    const r = runs.get(id);
    if (!r) return;
    if (nav.level === "fleet" || (nav.level === "agent" && nav.agent === r.agent)) { map.run = id; map.pin = ""; render(); }
    else openRun(id);
    if (map.focus !== id) return drawSoon();
    castNow();
    scene.to = -Math.PI / 2 - seatOf(id); scene.vel = 0;
    scene.faced = id; scene.facedAt = performance.now();           // the reader chose: the camera does not turn back by itself
    drawSoon();
  };
  scene.pick = pickRun;
  // The timeline's controls: how much time it covers, earlier and later, and back to live.
  const again = () => { scene.lanesKey = ""; drawSoon(); };
  document.getElementById("lanes").addEventListener("pointerdown", () => { scene.pressed = true; });
  for (const up of ["pointerup", "pointercancel"]) addEventListener(up, () => { if (scene.pressed) { scene.pressed = false; drawSoon(); } });
  scene.range = 60; scene.until = 0;
  scene.rangeBtns = RANGES.map(([sec, text]) => h("button", { class: "btn", type: "button", "data-range": sec, "aria-pressed": "false",
    onclick: () => { scene.range = sec; again(); } }, text));
  document.getElementById("tlRange").replaceChildren(...scene.rangeBtns);
  document.getElementById("tlEarlier").addEventListener("click", () => {
    if (scene.range && scene.tlEnd - scene.tlSpan > scene.tlFirst) scene.until = scene.tlEnd - scene.tlSpan / 2;
    again();
  });
  document.getElementById("tlLater").addEventListener("click", () => { if (scene.until) scene.until += scene.tlSpan / 2; again(); });
  document.getElementById("tlLive").addEventListener("click", () => { scene.until = 0; again(); });
  const followLive = () => {
    if (document.activeElement === byId("traceFollow")) byId("traceOpen").focus();   // the button is about to hide
    map.run = ""; map.pin = ""; render(); drawSoon();
  };
  const stepRun = (by) => { const ids = scene.cast.map((c) => c.r.id), i = Math.max(ids.indexOf(map.focus), 0); pickRun(ids[(i + by + ids.length) % ids.length]); };
  const zoom = (by) => { scene.zoom = clamp(scene.zoom * by, 0.6, 2); drawSoon(); };
  const act = (s) => {
    if (!s || s.quiet) return;
    if (s.hub) followLive();
    else if (s.bead !== undefined) openRun(s.id, s.turn);
    else if (s.id) s.id === map.focus && !s.tool ? openRun(s.id) : pickRun(s.id);
  };
  // the flow: six stages, made once; choosing one picks out its steps in the ring and the row
  scene.stages = FLOW.map(([id, name, icon]) => {
    const b = h("button", { class: "fstage", type: "button", "aria-pressed": "false", onclick: () => {
      scene.stage = scene.stage === id ? "" : id;
      scene.stages.forEach((x, i) => x.setAttribute("aria-pressed", String(FLOW[i][0] === scene.stage)));
      drawSoon();
    } }, svgIcon(icon), h("b", {}, name), h("span", {}, ""));
    byId("traceFlow").append(h("li", {}, b));
    return b;
  });
  byId("traceSteps").addEventListener("pointerenter", () => { scene.rowIn = true; });
  byId("traceSteps").addEventListener("pointerleave", () => { scene.rowIn = false; scene.rowAt = performance.now(); });
  byId("tracePrev").addEventListener("click", () => stepRun(-1));
  byId("traceNext").addEventListener("click", () => stepRun(1));
  byId("traceFollow").addEventListener("click", followLive);
  byId("traceOpen").addEventListener("click", () => { if (runs.get(map.focus)) openRun(map.focus); });
  byId("zoomIn").addEventListener("click", () => zoom(1.15));
  byId("zoomOut").addEventListener("click", () => zoom(1 / 1.15));
  byId("viewReset").addEventListener("click", () => {
    Object.assign(scene, VIEW, { vel: 0, to: runs.get(map.focus) ? -Math.PI / 2 - seatOf(map.focus) : null }); drawSoon();
  });

  const hit = (ev) => {                          // what is under the pointer, which is also remembered
    const box = canvas.getBoundingClientRect();
    scene.px = ev.clientX - box.left; scene.py = ev.clientY - box.top;
    return sceneHit(scene.px, scene.py);
  };
  canvas.addEventListener("pointerdown", (ev) => {
    scene.opened = -1e9;                         // the reader is here: the opening is over
    if (ev.button) return;                       // only the main button turns and picks
    scene.drag = { x: ev.clientX, y: ev.clientY, yaw: scene.yaw, pitch: scene.pitch, moved: false, last: ev.clientX, v: 0 };
    scene.vel = 0; scene.to = null; canvas.setPointerCapture(ev.pointerId);
  });
  canvas.addEventListener("pointermove", (ev) => {
    const d = scene.drag;
    if (d) {
      const dx = ev.clientX - d.x, dy = ev.clientY - d.y;
      if (Math.hypot(dx, dy) > 3) d.moved = true;
      scene.yaw = d.yaw + dx * 0.004; scene.pitch = clamp(d.pitch + dy * 0.004, ...TILT);
      d.v = (ev.clientX - d.last) * 0.004; d.last = ev.clientX;
      tip.hidden = true; drawSoon(); return;
    }
    const s = hit(ev), changed = !sameHit(s, scene.hover);
    scene.inside = true; scene.hover = s;
    canvas.classList.toggle("over", !!s && !s.quiet);
    if (changed) drawSoon();
    if (!s || s.quiet) { tip.hidden = true; return; }
    tip.replaceChildren(h("b", {}, s.title), h("span", {}, s.body), s.more && h("i", {}, s.more));
    tip.hidden = false;
    tip.style.left = Math.min(ev.clientX + 14, window.innerWidth - 340) + "px";
    tip.style.top = ev.clientY + 14 + "px";
  });
  canvas.addEventListener("pointerup", (ev) => {
    const was = scene.drag; scene.drag = null;
    const s = hit(ev);
    if (was && !was.moved) { scene.settle = "stay"; act(s); }
    else if (was) { scene.settle = "near"; if (!REDUCED) scene.vel = clamp(was.v, -0.05, 0.05); }     // let go while turning: it coasts, then settles
    scene.inside = ev.pointerType === "mouse"; scene.hover = scene.inside ? s : null;   // a finger does not hover
    drawSoon();
  });
  canvas.addEventListener("pointercancel", () => { scene.settle = scene.drag ? "near" : ""; scene.drag = null; drawSoon(); });
  canvas.addEventListener("pointerleave", () => { tip.hidden = true; scene.hover = null; scene.inside = false; canvas.classList.remove("over"); drawSoon(); });
  canvas.addEventListener("wheel", (ev) => {     // a pinch, or the wheel with Ctrl: a plain wheel still scrolls the page
    if (!ev.ctrlKey && !ev.metaKey) return;
    ev.preventDefault(); zoom(ev.deltaY < 0 ? 1.08 : 1 / 1.08);
  }, { passive: false });
  canvas.addEventListener("keydown", (ev) => {
    if (ev.ctrlKey || ev.metaKey || ev.altKey) return;             // the browser's own keys stay the browser's
    scene.opened = -1e9;
    const turn = { ArrowLeft: -1, ArrowRight: 1 }[ev.key], tilt = { ArrowUp: 0.08, ArrowDown: -0.08 }[ev.key];
    if (turn) { stepRun(turn); byId("traceDetail").textContent = runs.get(map.focus).agent + " is at the front. " + byId("traceState").textContent; }                    // the next agent round the wheel comes to the front
    else if (tilt) scene.pitch = clamp(scene.pitch + tilt, ...TILT);
    else if (ev.key === "+" || ev.key === "=") zoom(1.15);
    else if (ev.key === "-") zoom(1 / 1.15);
    else if (ev.key === "Enter" && runs.get(map.focus)) openRun(map.focus);
    else return;
    ev.preventDefault(); drawSoon();
  });
})();
drawSoon();
"""
