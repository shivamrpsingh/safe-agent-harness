"""The single page served by LiveView. No external files, fonts, or scripts.

Event text is written with textContent only, never as HTML: tool results can contain
anything, including markup planted by a web page the agent read.
"""

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Agent harness: live view</title>
<style>
:root {
  color-scheme: light;
  --page: #f9f9f9; --surface: #ffffff; --ink: #191919; --ink-2: #666666;
  --hairline: rgba(11,11,11,0.10); --grid: #e7e7e7; --axis: #c2c2c2;
  --accent: #257de0; --accent-wash: #e9f2fd; --track: #cce3fd;
  --good: #0aac23; --warning: #fbb315; --serious: #f18a59; --critical: #dc3c3d;
  --good-text: #006c10; --accent-hi: #9dc8f7;
}
@media (prefers-color-scheme: dark) {
  :root {
    color-scheme: dark;
    --page: #0b0b0b; --surface: #191919; --ink: #efefef; --ink-2: #9c9c9c;
    --hairline: rgba(255,255,255,0.10); --grid: #303030; --axis: #474747;
    --accent: #338ced; --accent-wash: #14253a; --track: #0e3d7e;
    --good-text: #53c556; --accent-hi: #cce3fd;
  }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--page); color: var(--ink);
  font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 1240px; margin: 0 auto; padding: 20px 20px 48px; }
h1 { font-size: 18px; margin: 0; font-weight: 650; }
h2 { font-size: 12px; margin: 0 0 10px; font-weight: 600; color: var(--ink-2);
  text-transform: uppercase; letter-spacing: 0.04em; }
.top { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; }
.sub { color: var(--ink-2); }
.conn { margin-left: auto; color: var(--ink-2); display: flex; align-items: center; gap: 6px; }
.dot { width: 8px; height: 8px; border-radius: 50%; background: var(--axis); }
.conn.on .dot { background: var(--good); }
.card { background: var(--surface); border: 1px solid var(--hairline); border-radius: 10px;
  padding: 16px; }
.task { font-size: 16px; margin: 0 0 14px; }
.task b { font-weight: 600; }

/* pipeline */
.pipe { display: grid; grid-template-columns: repeat(6, 1fr); gap: 22px; }
.stage { position: relative; border: 1px solid var(--hairline); border-radius: 8px;
  padding: 10px 12px; min-height: 76px; background: var(--surface); }
.stage:not(:last-child)::after { content: ""; position: absolute; right: -16px; top: 50%;
  width: 8px; height: 8px; border-top: 2px solid var(--axis); border-right: 2px solid var(--axis);
  transform: translateY(-50%) rotate(45deg); }
.stage .name { font-weight: 600; display: flex; align-items: center; gap: 6px; }
.stage .what { color: var(--ink-2); font-size: 12px; margin-top: 2px; }
.stage .now { font-size: 12px; margin-top: 6px; min-height: 17px; }
.stage.active { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent);
  background: var(--accent-wash); }
.stage.idle { opacity: 0.6; }
.stage.stopped { border-color: var(--critical); box-shadow: 0 0 0 1px var(--critical); }
.pulse { width: 8px; height: 8px; border-radius: 50%; background: var(--accent);
  animation: pulse 1.1s ease-in-out infinite; }
@keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.25; } }
@media (prefers-reduced-motion: reduce) { .pulse { animation: none; } }

.cols { display: grid; grid-template-columns: minmax(0, 2fr) minmax(260px, 1fr); gap: 16px;
  margin-top: 16px; align-items: start; }
.rail { display: grid; gap: 16px; }

/* icons: status color always comes with a glyph and a label */
.ic { flex: none; width: 18px; height: 18px; border-radius: 50%; display: inline-grid;
  place-items: center; font-size: 11px; font-weight: 700; line-height: 1; color: #ffffff; }
.ic.good { background: var(--good); }
.ic.bad { background: var(--critical); }
.ic.warn { background: var(--warning); color: #0b0b0b; }
.ic.wait { background: var(--serious); color: #0b0b0b; }
.ic.info { background: transparent; border: 1.5px solid var(--axis); color: var(--ink-2); }

/* story */
.rows { list-style: none; margin: 0; padding: 0 6px 0 0; max-height: max(240px, calc(100vh - 425px));
  overflow-y: auto; }  /* the newest step stays on screen without scrolling the page */
.row { display: grid; grid-template-columns: 18px minmax(0, 1fr) auto; gap: 10px;
  padding: 9px 0; border-top: 1px solid var(--grid); }
.row:first-child { border-top: 0; }
.row .text { font-weight: 500; }
.row .detail { color: var(--ink-2); font-size: 12.5px; margin-top: 2px; overflow-wrap: anywhere; }
.row .detail.mono { font-family: ui-monospace, "Cascadia Mono", Consolas, monospace; font-size: 12px; }
.row .t { color: var(--ink-2); font-size: 12px; font-variant-numeric: tabular-nums; }
.chip { display: inline-block; border: 1px solid var(--axis); border-radius: 4px;
  padding: 0 6px; font-size: 11px; color: var(--ink); margin-left: 6px; vertical-align: 1px; }
.chip.irreversible { border-color: var(--critical); }
.chip.write { border-color: var(--serious); }

/* outcome tile */
.outcome { display: flex; gap: 10px; align-items: flex-start; }
.outcome .big { font-size: 20px; font-weight: 650; line-height: 1.2; }
.outcome .why { color: var(--ink-2); margin-top: 4px; }
ul.plain { margin: 10px 0 0; padding-left: 18px; }
ul.plain li { margin: 3px 0; overflow-wrap: anywhere; }

/* meters: one hue, light track and darker fill */
.meter { margin: 0 0 12px; }
.meter:last-child { margin-bottom: 0; }
.meter .top { justify-content: space-between; gap: 8px; }
.meter .label { color: var(--ink-2); }
.meter .val { font-variant-numeric: tabular-nums; }
.bar { height: 8px; border-radius: 4px; background: var(--track); margin-top: 5px; overflow: hidden; }
.bar > i { display: block; height: 100%; border-radius: 4px; background: var(--accent);
  transition: width 0.3s ease; min-width: 0; }
.meter .note { font-size: 12px; margin-top: 4px; display: flex; align-items: center; gap: 6px; }

.tool { display: flex; justify-content: space-between; gap: 8px; padding: 5px 0;
  border-top: 1px solid var(--grid); }
.tool:first-of-type { border-top: 0; }
.tool code, td code { font-family: ui-monospace, "Cascadia Mono", Consolas, monospace; font-size: 12.5px; }

details { margin-top: 16px; }
summary { cursor: pointer; color: var(--ink-2); }
.scroll { overflow-x: auto; margin-top: 10px; }
table { border-collapse: collapse; width: 100%; font-size: 12.5px; }
th, td { text-align: left; padding: 5px 10px 5px 0; border-top: 1px solid var(--grid);
  vertical-align: top; }
th { color: var(--ink-2); font-weight: 600; border-top: 0; }
td.num { font-variant-numeric: tabular-nums; white-space: nowrap; }
td.json { overflow-wrap: anywhere; font-family: ui-monospace, "Cascadia Mono", Consolas, monospace; }
.empty { text-align: center; padding: 48px 16px; color: var(--ink-2); }
.empty code { display: block; margin-top: 12px; color: var(--ink);
  font-family: ui-monospace, "Cascadia Mono", Consolas, monospace; }

/* about to do */
.next { display: grid; grid-template-columns: 18px minmax(0, 1fr); gap: 10px; padding: 8px 0;
  border-top: 1px solid var(--grid); }
.next:first-of-type { border-top: 0; }
.next .what { font-weight: 500; }
.next .state { color: var(--ink-2); font-size: 12.5px; margin-top: 1px; }
.next .args { color: var(--ink-2); font: 12px ui-monospace, "Cascadia Mono", Consolas, monospace;
  margin-top: 2px; overflow-wrap: anywhere; }
.next.live .what { color: var(--ink); }
.idle-note { color: var(--ink-2); }
.ask { border-top: 1px solid var(--hairline); padding: 10px 0; }
.ask:first-of-type { border-top: 0; padding-top: 0; }
.ask .what { font-weight: 500; overflow-wrap: anywhere; }
.ask .why { color: var(--ink-2); font-size: 12.5px; margin-top: 2px; overflow-wrap: anywhere; }
.ask textarea { width: 100%; margin-top: 8px; min-height: 64px; font: inherit; color: var(--ink);
  background: var(--page); border: 1px solid var(--axis); border-radius: 6px; padding: 6px 8px; }
.ask .why.mono { font: 12px ui-monospace, "Cascadia Mono", Consolas, monospace;
  white-space: pre-wrap; max-height: 260px; overflow: auto; }
.ask .acts { display: flex; gap: 8px; margin-top: 8px; }
.btn { font: inherit; font-weight: 600; cursor: pointer; border-radius: 6px; padding: 6px 14px;
  border: 1px solid var(--axis); background: var(--surface); color: var(--ink); }
.btn.yes { background: var(--accent); border-color: var(--accent); color: #fff; }
.btn:focus-visible, .ask textarea:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.card.needs { border-color: var(--warning); box-shadow: 0 0 0 1px var(--warning); }
.totals { display: flex; gap: 22px; flex-wrap: wrap; margin: 14px 0 0; }
.totals div { font-variant-numeric: tabular-nums; }
.totals b { font-size: 17px; font-weight: 650; display: block; }
.totals span { color: var(--ink-2); font-size: 12px; }
.start { display: flex; gap: 8px; margin: 14px 0 0; flex-wrap: wrap; }
.start input, .start select { font: inherit; color: var(--ink); background: var(--surface);
  border: 1px solid var(--axis); border-radius: 6px; padding: 6px 10px; }
.start input { flex: 1; min-width: 240px; }
.start input:focus-visible, .start select:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.start .msg { align-self: center; color: var(--ink-2); font-size: 12.5px; }
.score { font-variant-numeric: tabular-nums; color: var(--ink-2); font-size: 12.5px; }

@media (max-width: 900px) {
  .pipe { grid-template-columns: repeat(2, 1fr); gap: 12px; }
  .stage::after { display: none; }
  .cols { grid-template-columns: 1fr; }
}
/* levels: fleet, agent, run */
.bar2 { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin: 16px 0 12px; }
.crumbs { display: flex; gap: 4px; align-items: center; flex-wrap: wrap; flex: 1; min-width: 200px; }
.crumbs button, .link { font: inherit; color: var(--accent); background: none; border: 0;
  padding: 2px 4px; cursor: pointer; text-align: left; border-radius: 4px; }
.crumbs button[aria-current] { color: var(--ink); font-weight: 600; cursor: default; }
.crumbs button:focus-visible, .link:focus-visible, .pick:focus-visible, .agent:focus-visible,
.filters button:focus-visible, summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.crumbs .sep { color: var(--ink-2); }
.pick { font: inherit; color: var(--ink); background: var(--surface); border: 1px solid var(--axis);
  border-radius: 6px; padding: 4px 8px; }
.bar2 .msg { color: var(--ink-2); font-size: 12.5px; }
.btn[aria-pressed="true"] { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }
#asks:not(:empty), #sceneSlot { margin-bottom: 16px; }
#sceneSlot[hidden] { display: none; }
.fleet { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 16px; align-items: start; }
.agent { text-align: left; font: inherit; color: inherit; cursor: pointer; display: block; width: 100%;
  transition: transform 0.15s ease, box-shadow 0.15s ease; }
.agent:hover { transform: translateY(-2px); box-shadow: 0 6px 18px rgba(0,0,0,0.12); }
.agent > span { display: block; }
.agent > .kv, .agent > .strip, .agent > .checks { display: flex; }
.aname { font-size: 16px; font-weight: 650; }
.strip { display: flex; gap: 3px; flex-wrap: wrap; margin: 10px 0; }
.ic.sm { width: 14px; height: 14px; font-size: 9px; }
.kv { display: flex; gap: 18px; flex-wrap: wrap; font-variant-numeric: tabular-nums; }
.kv > span > b { display: block; font-weight: 650; }
.kv > span > span { color: var(--ink-2); font-size: 12px; }
.checks { display: flex; gap: 12px; flex-wrap: wrap; margin-top: 10px; font-size: 12.5px; color: var(--ink-2); }
.checks span { display: inline-flex; gap: 5px; align-items: center; }
.chip.off { border-style: dashed; border-color: var(--axis); color: var(--ink-2); }
.chip.wait { border-color: var(--warning); }
.why2 { color: var(--ink-2); font-size: 12.5px; margin-top: 2px; }
.filters { display: flex; gap: 6px; flex-wrap: wrap; margin: 0 0 10px; }
.filters button { font: inherit; cursor: pointer; border: 1px solid var(--hairline); background: var(--surface);
  color: var(--ink); border-radius: 999px; padding: 3px 12px; }
.filters button[aria-pressed="true"] { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }
.story { max-height: max(260px, calc(100vh - 380px)); overflow-y: auto; padding-right: 6px; }
.story .rows { max-height: none; overflow: visible; padding: 0 0 0 28px; }
details.turn { margin: 0; border-top: 1px solid var(--grid); }
details.turn:first-child { border-top: 0; }
details.turn > summary { display: grid; grid-template-columns: 18px minmax(0, 1fr) auto; gap: 10px;
  padding: 9px 0; color: var(--ink); font-weight: 500; list-style: none; }
details.turn > summary::-webkit-details-marker { display: none; }
details.turn > summary .t { color: var(--ink-2); font-size: 12px; font-weight: 400; }
details.turn[open] > summary { color: var(--accent); }
.loopline { color: var(--ink-2); font-size: 12.5px; margin: 12px 0 0; }
.stack { display: grid; gap: 16px; }
body.lite .pulse { animation: none; }
body.lite .agent, body.lite .bar > i { transition: none; }
@media (prefers-reduced-motion: reduce) { .agent, .bar > i { transition: none; } }
</style>
</head>
<body>
<main>
  <div class="top">
    <h1>Agent harness: live view</h1>
    <span class="sub">The model proposes. The harness decides what runs.</span>
    <span class="conn" id="conn"><span class="dot"></span><span id="connText">Connecting</span></span>
  </div>
  <div class="totals" id="totals" aria-label="Totals for every run on this page"></div>
  <form class="start" id="start" hidden>
    <label for="startTask" class="msg">Start a run</label>
    <select id="startAgent" aria-label="Agent"></select>
    <input id="startTask" maxlength="4000" placeholder="Type a task for the agent" autocomplete="off">
    <button class="btn yes" type="submit">Run</button>
    <span class="msg" id="startMsg" role="status"></span>
  </form>
  <div class="bar2">
    <nav class="crumbs" id="crumbs" aria-label="Where you are"></nav>
    <label class="msg" for="who">View as</label>
    <select class="pick" id="who">
      <option value="operator">Operator</option>
      <option value="developer">Developer</option>
      <option value="pm">Product manager</option>
    </select>
    <label class="msg" for="detail">Detail</label>
    <select class="pick" id="detail">
      <option value="lite">Lite</option>
      <option value="standard">Standard</option>
      <option value="full">Full</option>
    </select>
    <button class="btn" id="sceneBtn" type="button" aria-pressed="false">3D scene</button>
  </div>
  <div id="asks"></div>
  <div id="sceneSlot" hidden></div>
  <div id="tip" hidden></div>
  <div id="app"><div class="card empty">Waiting for a run.
    <code>agent = Harness(models, tools, tracer=Tracer(view))</code></div></div>
</main>
<script>
"use strict";
const STAGES = [
  ["task", "Task", "What was asked"],
  ["model", "Model", "Proposes the next action"],
  ["gate", "Gate", "Arguments, risk, approval"],
  ["tool", "Tool", "The action runs"],
  ["checks", "Checks", "Output and verification"],
  ["answer", "Answer", "What goes back"],
];
const STOPS = {
  completed: "Completed", budget: "Stopped: budget reached", stalled: "Stopped: no progress",
  rate_limited: "Stopped: rate limit reached", disabled: "Stopped: kill switch is on",
  output_rejected: "Stopped: the answer failed a safety check",
  verification_failed: "Stopped: the answer failed verification",
  error: "Stopped: internal error",
  truncated: "Stopped: the model's reply was cut off",
  empty_reply: "Stopped: the model returned no answer",
  preflight: "Stopped: the configuration is not safe for production",
};
const TOKEN = "__TOKEN__";
const AGENTS = "__AGENTS__";          // agents this page may start runs on
const DETAIL = "__DETAIL__";          // how much to show at first: lite, standard, or full
const WHERE = { step: "Check during the run", final: "Check of the answer", after: "Check after the work",
                case: "Its test case" };
const ABOUT = { task: "Task", model: "Model", system: "System", sdlc: "Release test" };
const GLYPH = { good: "\u2713", bad: "\u2715", warn: "!", wait: "\u2026", info: "\u00b7" };
const LABEL = { good: "OK", bad: "Blocked or failed", warn: "Warning", wait: "Waiting", info: "Step" };

const NEXT = {
  queued: ["info", "Waiting its turn"], approval: ["wait", "Waiting for approval"],
  approved: ["info", "Approved, about to run"], running: ["info", "Running now"],
  done: ["good", "Done"], blocked: ["bad", "Blocked"], unknown: ["bad", "Outcome unknown"],
  failed: ["bad", "Failed"], skipped: ["bad", "Did not run"],
};
const FINAL = new Set(["done", "blocked", "unknown", "failed", "skipped"]);

const runs = new Map();
let order = [], selected = null, follow = true, queued = false, lastTs = 0;
let stick = true, storyTop = 0;      // keep the newest step in view unless the reader scrolled up

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return el;
}
const icon = (kind) => h("span", { class: "ic " + kind, role: "img", "aria-label": LABEL[kind] }, GLYPH[kind]);
const short = (v, n) => { const s = typeof v === "string" ? v : JSON.stringify(v); return s.length > n ? s.slice(0, n - 1) + "\u2026" : s; };
const money = (v) => "$" + Number(v || 0).toFixed(2);

function newRun(id, e) {
  const r = { id, t0: e.ts || 0, task: "", limits: {}, tools: [], rows: [], events: [],
              steps: 0, tokens: 0, dollars: 0, seconds: 0, stage: "task", note: "",
              status: "running", stop: "", reason: "", unresolved: [], risks: {},
              agent: "agent", model: "", queue: [], env: "", asks: [], evals: [], fallbacks: [],
              parent: "", used: {}, lastUse: {}, turn: 0 };
  runs.set(id, r); order.push(id);
  return r;
}
function row(r, e, kind, text, detail, mono, chip) {
  r.rows.push({ kind, text, detail: detail || "", mono: !!mono, chip: chip || "", turn: r.turn,
                t: Math.max(0, (e.ts || r.t0) - r.t0) });
}
function at(r, stage, note) { r.stage = stage; r.note = note || ""; }

// The calls the model has asked for in this step, and how far each has got.
function item(r, tool) {
  return r.queue.find((q) => (q.tool === tool || q.alias === tool) && !FINAL.has(q.state));
}
function move(r, e, tool, state, note) {
  const q = item(r, tool);
  if (!q) return;
  q.state = state; q.t = e.ts || 0;
  if (note) q.note = note;
}
function settle(r, e, state) {            // anything still open when the step or run ends
  for (const q of r.queue) if (!FINAL.has(q.state)) { q.state = state; q.t = e.ts || 0; }
}

function reduce(r, e) {
  const t = e.tool || "";
  switch (e.event) {
    case "run_start":
    case "run_resumed":
      r.task = e.task || r.task; r.limits = e; r.status = "running";
      r.agent = e.agent || r.agent; r.env = e.env || r.env; r.parent = e.parent || r.parent;
      r.evals = r.evals.filter((v) => v.where !== "after");   // the whole run is checked again when it ends
      if (e.tools) { r.tools = e.tools; for (const x of e.tools) r.risks[x.name] = x.risk; }
      if (e.event === "run_resumed") {
        r.steps = e.steps || r.steps;
        row(r, e, "info", "Resumed from a checkpoint",
            e.in_flight ? "A step was in flight when the run stopped. It is finished first." : "");
      } else row(r, e, "info", "Task received", r.task);
      at(r, "model", "Thinking"); break;
    case "model_step":
      r.steps = e.step; r.tokens = e.tokens; r.dollars = e.dollars; r.seconds = e.seconds;
      r.model = e.model || r.model; r.turn = e.step || r.turn + 1;
      settle(r, e, "failed");
      r.queue = (e.planned || (e.tool_calls || []).map((name) => ({ tool: name, risk: r.risks[name] || "", args: {} })))
        .map((c) => ({ tool: c.tool, risk: c.risk, args: c.args || {}, state: "queued", t: e.ts || 0, note: "" }));
      if (e.tool_calls && e.tool_calls.length) {
        row(r, e, "info", "The model asked to run " + e.tool_calls.join(", "), "Step " + e.step + ", model " + e.model);
        at(r, "gate", "Checking the request");
      } else {
        row(r, e, "info", "The model wrote its answer", "Step " + e.step + ", model " + e.model);
        at(r, "checks", "Checking the answer");
      }
      break;
    case "model_failed":
      row(r, e, "warn", "Model " + e.model + " failed. Trying the next one.", e.error); break;
    case "model_fallback":
      if (!r.fallbacks.includes(e.to)) r.fallbacks.push(e.to);
      row(r, e, "warn", "Backup model " + e.to + " answered instead of " + e.frm); break;
    case "model_skipped":
      row(r, e, "warn", "Model " + e.model + " is paused after repeated failures", "It will be tried again shortly."); break;
    case "tool_skipped":
      row(r, e, "warn", t + " is paused after repeated failures", "It will be tried again shortly."); break;
    case "env_blocked":
      row(r, e, "bad", "Blocked: " + t + " is not available in " + e.env, "The tool did not run.");
      move(r, e, t, "blocked", "Not available in " + e.env); at(r, "gate", "Blocked"); break;
    case "preflight_failed":
      row(r, e, "bad", "The agent's own audit found blocking problems", (e.findings || []).join(", ")); break;
    case "run_error":
      row(r, e, "bad", "Internal error", e.error, true); break;
    case "monitor_error":
      row(r, e, "warn", "The monitor failed. The run continues without its check.", e.error); break;
    case "eval":
      r.evals.push({ where: e.where, passed: e.passed, score: e.score, reasons: e.reasons || [],
                     about: Object.hasOwn(ABOUT, e.about) ? e.about : "task", step: Number(e.step) || 0,
                     stage: e.stage || "" });
      if (e.where === "step" || e.where === "case" || (e.where === "after" && !e.passed))   // a quiet pass after the work adds no row
        row(r, e, e.passed ? "good" : "warn", (WHERE[e.where] || "Check") + (e.passed ? ": passed" : ": found a problem"),
            (e.reasons || []).join("; "));
      break;
    case "correction_suggested":
      row(r, e, "wait", "A correction was suggested", e.text); break;
    case "correction_applied":
      row(r, e, "good", e.edited ? "Correction approved with an edit, and given to the agent" : "Correction approved and given to the agent", e.text);
      at(r, "model", "Applying the correction"); break;
    case "correction_rejected":
      row(r, e, "info", "Correction not applied", e.reason); break;
    case "decision_requested":
      r.asks.push({ id: e.id, kind: e.kind, tool: e.tool || "", args: e.args || {}, undo: e.undo || "",
                    text: e.text || "", draft: e.text || "", reasons: e.reasons || [], open: true, sent: "", exact: false });
      loadExact();
      break;
    case "decision_made": {
      const a = r.asks.find((x) => x.id === e.id);
      if (a) a.open = false;
      if (e.by === "timeout") row(r, e, "bad", "Nobody answered in time, so the answer is no");
      break;
    }
    case "args_rejected":
      row(r, e, "bad", "Blocked: " + t + " was called with invalid arguments", "The tool did not run.");
      move(r, e, t, "blocked", "The arguments were not valid");
      at(r, "gate", "Blocked bad arguments"); break;
    case "idempotency_rejected":
      row(r, e, "bad", e.reason === "missing" ? "Blocked: " + t + " needs an idempotency key"
          : "Blocked: " + t + " already ran with this key", "The tool did not run.");
      move(r, e, t, "blocked", e.reason === "missing" ? "No idempotency key" : "This key was already used");
      at(r, "gate", "Blocked"); break;
    case "approval_requested":
      row(r, e, "wait", t + " cannot be undone, so it needs approval", e.undo ? "Undo: " + e.undo : "", false, "irreversible");
      move(r, e, t, "approval");
      at(r, "gate", "Waiting for approval"); break;
    case "approval_granted":
      row(r, e, "good", "Approved: " + t); move(r, e, t, "approved"); at(r, "gate", "Approved"); break;
    case "approval_denied":
      row(r, e, "bad", "Not approved: " + t, "The tool did not run.");
      move(r, e, t, "blocked", "Not approved"); at(r, "gate", "Not approved"); break;
    case "approver_error":
      row(r, e, "bad", "The approver failed, so the answer is no", e.error); break;
    case "tool_submitted":
      row(r, e, "info", "Recorded as submitted before running",
          "Key " + e.key + ". If the run dies now, " + t + " is checked, not sent again."); break;
    case "tool_call":
      r.used[t] = (r.used[t] || 0) + 1; r.lastUse[t] = e.ts || 0;
      row(r, e, "info", "Running " + t, short(e.args || {}, 220), true, e.risk);
      move(r, e, t, "running");
      at(r, "tool", "Running " + t); break;
    case "tool_result":
      if (e.status === "environment_failure")
        row(r, e, "warn", "Environment problem in " + t + ", not a real failure", short(e.result || "", 260), true);
      else if (e.status === "failed")
        row(r, e, "bad", t + " reported a failure", short(e.result || "", 260), true);
      else row(r, e, "good", t + " finished" + (e.resource_id ? " (" + e.resource_id + ")" : ""), short(e.result || "", 260), true);
      move(r, e, t, e.status === "failed" ? "failed" : "done", e.status === "environment_failure" ? "Environment problem" : "");
      at(r, "model", "Thinking"); break;
    case "tool_failed":
      row(r, e, "bad", t + " failed", e.error || "", true);
      if (!e.fallback) { move(r, e, t, "failed", "Failed"); at(r, "model", "Thinking"); }
      break;
    case "unknown_tool":
      row(r, e, "bad", "The model asked for a tool that does not exist: " + t, "Nothing ran."); break;
    case "output_redacted":
      row(r, e, "warn", "The output check removed personal or secret data from the answer"); break;
    case "output_blocked":
      row(r, e, "bad", "The output check blocked the answer", e.reason || ""); break;
    case "tool_fallback": {
      row(r, e, "warn", e.frm + " failed. Using " + e.to + " instead.");
      const q = item(r, e.frm);
      if (q) { q.alias = e.to; q.note = "Using " + e.to + " instead"; }
      break;
    }
    case "injection_suspected":
      row(r, e, "warn", "Possible planted instructions in the output of " + t,
          "Treated as data, not as instructions. Matched: " + (e.patterns || []).join(", ")); break;
    case "reconciled":
      if (e.happened) row(r, e, "good", "Checked the external system: " + t + " already happened", "It was not sent again.");
      else row(r, e, "info", "Checked the external system: " + t + " did not happen", "It is safe to run now.");
      break;
    case "reconcile_error":
      row(r, e, "warn", "Could not check whether " + t + " happened", e.error); break;
    case "outcome_unknown":
      row(r, e, "bad", "Could not confirm whether " + t + " happened",
          "It was not sent again. A person needs to check. Key " + e.key + ".");
      move(r, e, t, "unknown", "Not sent again. A person needs to check"); break;
    case "stalled":
      row(r, e, "bad", "No progress: " + t + " gave the same result " + e.repeats + " times"); break;
    case "verification_failed":
      row(r, e, e.retrying ? "warn" : "bad",
          e.retrying ? "The answer did not pass verification. Sent back to the model." : "The answer did not pass verification",
          (e.reasons || []).join("; "));
      at(r, e.retrying ? "model" : "checks", e.retrying ? "Trying again" : "Failed verification"); break;
    case "verification_passed":
      row(r, e, "good", "The answer passed verification", e.artifact ? "Checked: " + e.artifact : ""); break;
    case "degraded":
      r.reason = e.reason || ""; break;
    case "run_end":
      r.status = e.status; r.stop = e.stop_reason; r.unresolved = e.unresolved || [];
      r.tEnd = e.ts || 0; settle(r, e, "skipped");
      for (const a of r.asks) a.open = false;
      r.steps = e.steps; r.tokens = e.tokens; r.dollars = e.dollars;
      if (e.status === "ok") { at(r, "answer", "Returned"); row(r, e, "good", "Answer returned", e.answer || ""); }
      else row(r, e, "bad", STOPS[e.stop_reason] || "Stopped", e.answer || r.reason);
      break;
  }
}

function outcome(r) {
  if (r.status === "running") return { kind: "wait", big: "Running", why: "Turn " + r.steps + " so far." };
  if (r.status === "ok" && r.unresolved.length)
    return { kind: "warn", big: "Completed with open items", why: "The run finished, but something was not done." };
  if (r.status === "ok" && r.fallbacks.length)
    return { kind: "warn", big: "Completed on a backup", why: "The first model failed, so " + r.fallbacks.join(", ") + " answered." };
  if (r.status === "ok") return { kind: "good", big: "Completed", why: "The model returned an answer and every check passed." };
  return { kind: "bad", big: STOPS[r.stop] || "Stopped", why: r.reason };
}
// How the run should be read at a glance. A test case's own verdict wins: a run that was
// meant to be stopped, and was, went well.
function verdict(r) {
  const o = outcome(r), cases = r.evals.filter((v) => v.about === "sdlc");
  if (!cases.length || r.status === "running") return { kind: o.kind, text: o.big };
  return cases.every((v) => v.passed) ? { kind: "good", text: o.big + ", as its test case expected" }
                                      : { kind: "bad", text: o.big + ", and its test case failed" };
}

// ---------------------------------------------------------------- who is looking, and where
function saved(key, value) {               // localStorage can be off; the page works without it
  try { if (value === undefined) return localStorage.getItem(key); localStorage.setItem(key, value); }
  catch (err) { /* private mode */ }
  return null;
}
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
const LEVELS = ["lite", "standard", "full"];
let who = saved("sarathi.who") || "operator";
const BASE = LEVELS.includes(DETAIL) ? DETAIL : "standard";   // the project's own setting
const kept = (saved("sarathi.detail") || "").split(":");      // a choice made under another setting is dropped
let detail = kept[0] === BASE && LEVELS.includes(kept[1]) ? kept[1] : BASE;
let asksKey = "", asksMoved = 0;                               // when the list of open questions last changed
let nav = { level: who === "developer" ? "run" : "fleet", agent: "" };
let filter = "all", sceneOn = detail === "full", focusTurn = null;
const turnOpen = new Map();                // turns the reader opened or closed by hand
follow = who === "developer";

function go(change) {                      // a move between levels, animated where the browser can
  const act = () => { change(); render(); };
  if (document.startViewTransition && !REDUCED && detail !== "lite") document.startViewTransition(act);
  else act();
}
const openFleet = () => go(() => { nav = { level: "fleet", agent: "" }; follow = false; });
const openAgent = (name) => go(() => { nav = { level: "agent", agent: name }; follow = false; });
function openRun(id, turn) {
  go(() => {
    const r = runs.get(id);
    selected = id; stick = turn === undefined; follow = false;
    nav = { level: "run", agent: r ? r.agent : "" };
    if (turn !== undefined) { turnOpen.set(id + ":" + turn, true); focusTurn = turn; }
  });
}

const sumOf = (list, key) => list.reduce((n, x) => n + (Number(x[key]) || 0), 0);
function stats(list) {
  const done = list.filter((x) => x.status !== "running");
  const well = done.filter((x) => verdict(x).kind !== "bad").length;
  return { n: list.length, running: list.length - done.length,
           early: list.filter((x) => x.status === "degraded").length,
           waiting: list.filter((x) => x.asks.some((a) => a.open)).length,
           tokens: sumOf(list, "tokens"), dollars: sumOf(list, "dollars"),
           rate: done.length ? Math.round(100 * well / done.length) : null };
}
// For each thing a check can be about: in how many runs every such check passed.
function checkCounts(list) {
  const out = {};
  for (const r of list) {
    const seen = {};
    for (const v of r.evals) seen[v.about] = seen[v.about] !== false && v.passed;
    for (const a of Object.keys(seen)) { out[a] = out[a] || [0, 0]; out[a][1]++; if (seen[a]) out[a][0]++; }
  }
  return out;
}
const failing = (r) => [...new Set(r.evals.filter((v) => !v.passed).map((v) => v.about))];
const kv = (big, label) => h("span", {}, h("b", {}, big), h("span", {}, label));
const smallIcon = (kind, title) => h("span", { class: "ic sm " + kind, title: title || LABEL[kind] }, GLYPH[kind]);
function checksLine(list) {
  const c = checkCounts(list), keys = Object.keys(ABOUT).filter((a) => c[a]);
  if (!keys.length) return null;
  return h("span", { class: "checks" }, keys.map((a) => h("span", {},
    smallIcon(c[a][0] === c[a][1] ? "good" : "warn"), ABOUT[a] + " " + c[a][0] + " of " + c[a][1])));
}

// ---------------------------------------------------------------- level 1: the fleet
function fleetView(all) {
  const by = new Map();
  for (const r of all) { if (!by.has(r.agent)) by.set(r.agent, []); by.get(r.agent).push(r); }
  return h("div", { class: "fleet" }, [...by].map(([name, list]) => {
    const s = stats(list), envs = [...new Set(list.map((r) => r.env).filter(Boolean))];
    const bosses = [...new Set(list.map((r) => runs.get(r.parent)).filter(Boolean).map((p) => p.agent))];
    const recent = list.slice(-30);
    return h("button", { class: "card agent", "data-key": "agent:" + name, onclick: () => openAgent(name) },
      h("span", { class: "aname" }, name, envs.map((x) => h("span", { class: "chip" }, x)),
        s.waiting ? h("span", { class: "chip wait" }, s.waiting + " waiting for you") : null),
      bosses.length ? h("span", { class: "why2" }, "Works for " + bosses.join(", ")) : null,
      h("span", { class: "strip", role: "img", "aria-label": "Its latest " + recent.length + " runs, oldest first: "
          + recent.map((r) => LABEL[verdict(r).kind]).join(", ") },
        recent.map((r) => smallIcon(verdict(r).kind, verdict(r).text + ": " + short(r.task, 60)))),
      h("span", { class: "kv" }, kv(String(s.n), s.n === 1 ? "run" : "runs"), kv(String(s.running), "running now"),
        kv(s.rate === null ? "\u2013" : s.rate + "%", "went well"),
        kv(s.tokens.toLocaleString(), "tokens"), kv(money(s.dollars), "spent"),
        who === "pm" && s.n ? kv(money(s.dollars / s.n), "a run") : null),
      checksLine(list));
  }));
}

// ---------------------------------------------------------------- level 2: one agent
const FILTERS = [["all", "All"], ["running", "Running"], ["early", "Stopped early"],
                 ["waiting", "Waiting for you"], ["flagged", "Flagged by a check"]];
const PASS = { all: () => true, running: (r) => r.status === "running", early: (r) => r.status === "degraded",
               waiting: (r) => r.asks.some((a) => a.open), flagged: (r) => failing(r).length > 0 };
const clock = (ts) => ts ? new Date(ts * 1000).toLocaleTimeString() : "";

function toolsOf(list) {                   // what the agent may use, and what it did use
  const out = new Map();
  for (const r of list) for (const t of r.tools) {
    const x = out.get(t.name) || { name: t.name, risk: t.risk, runs: 0, calls: 0, last: 0 };
    if (r.used[t.name]) { x.runs++; x.calls += r.used[t.name]; x.last = Math.max(x.last, r.lastUse[t.name] || 0); }
    out.set(t.name, x);
  }
  return [...out.values()];
}
function toolRow(x, total) {
  return h("div", { class: "tool" },
    h("span", {}, h("code", {}, x.name), h("span", { class: "chip " + (x.calls ? x.risk : "off") }, x.risk)),
    h("span", { class: "why2" }, !x.calls ? "allowed, not used"
      : total === 1 ? "used " + x.calls + (x.calls === 1 ? " time" : " times")
      : "used in " + x.runs + " of " + total + " runs, last at " + clock(x.last)));
}
function agentView(name, list) {
  const s = stats(list), rows = list.filter(PASS[filter]).reverse();
  const cap = detail === "lite" ? 50 : 200;
  return h("div", { class: "stack" },
    h("div", { class: "card" }, h("h2", {}, "Agent"), h("div", { class: "aname" }, name),
      h("div", { class: "kv", style: "margin-top:10px" }, kv(String(s.n), "runs"), kv(String(s.running), "running now"),
        kv(String(s.early), "stopped early"), kv(s.rate === null ? "\u2013" : s.rate + "%", "went well"),
        kv(s.tokens.toLocaleString(), "tokens"), kv(money(s.dollars), "spent")),
      checksLine(list)),
    h("div", { class: "cols", style: "margin-top:0" },
      h("div", { class: "card" }, h("h2", {}, "Runs"),
        h("div", { class: "filters", role: "group", "aria-label": "Show" }, FILTERS.map(([key, label]) =>
          h("button", { "aria-pressed": String(filter === key), "data-key": "filter:" + key,
                        onclick: () => { filter = key; render(); } },
            label + " " + list.filter(PASS[key]).length))),
        rows.length ? h("div", { class: "scroll" }, h("table", {},
          h("thead", {}, h("tr", {}, ["", "Task", "Turns", "Tokens", "Cost", "Started", "Notes"].map((x) => h("th", {}, x)))),
          h("tbody", {}, rows.slice(0, cap).map((r) => {
            const v = verdict(r), boss = runs.get(r.parent), bad = failing(r);
            const kids = order.filter((id) => runs.get(id).parent === r.id).length;
            return h("tr", {}, h("td", {}, icon(v.kind)),
              h("td", {}, h("button", { class: "link", "data-key": "run:" + r.id, title: v.text,
                                        onclick: () => openRun(r.id) }, short(r.task || r.id, 90))),
              h("td", { class: "num" }, r.steps), h("td", { class: "num" }, Number(r.tokens || 0).toLocaleString()),
              h("td", { class: "num" }, money(r.dollars)), h("td", { class: "num" }, clock(r.t0)),
              h("td", {}, [r.asks.some((a) => a.open) ? "waiting for you" : "",
                           bad.length ? "check: " + bad.map((a) => ABOUT[a].toLowerCase()).join(", ") : "",
                           boss ? "called by " + boss.agent : "", kids ? "called " + kids + " more" : ""]
                          .filter(Boolean).join("; ")));
          })))) : h("div", { class: "idle-note" }, "No runs match."),
        rows.length > cap ? h("div", { class: "why2" }, "Showing the latest " + cap + " of " + rows.length + ".") : null),
      h("div", { class: "card" }, h("h2", {}, "Tools it may use"),
        toolsOf(list).map((x) => toolRow(x, list.length)),
        h("div", { class: "why2", style: "margin-top:10px" },
          "A dashed label is a tool the agent is allowed to use but has not called."))));
}

// Trace events are redacted. Before anyone approves, fetch the exact values with the token.
function loadExact() {
  fetch("pending.json" + location.search, { headers: { "X-Sarathi-Token": TOKEN } })
    .then((res) => res.ok ? res.json() : {})
    .then((all) => {
      for (const r of runs.values()) for (const a of r.asks) {
        const d = all[a.id];
        if (!d || a.exact) continue;
        if (d.args) a.args = d.args;
        if (typeof d.undo === "string") a.undo = d.undo;
        if (typeof d.text === "string") { a.text = d.text; a.draft = d.text; }
        if (Array.isArray(d.reasons)) a.reasons = d.reasons;
        a.exact = true;
      }
      render();
    }).catch(() => {});
}
// Send a decision back to the harness, which is waiting for it.
function decide(a, ok) {
  // Another run's question may have just closed and moved this button under the pointer.
  if (performance.now() - asksMoved < 700) {
    a.note = "The list of questions just changed. Check this is the one you mean, then press again.";
    return render();
  }
  a.note = ""; a.sent = "Sending";
  const body = { id: a.id, ok };
  if (ok && a.kind === "correction" && a.draft.trim() && a.draft !== a.text) body.text = a.draft;
  fetch("decide" + location.search, { method: "POST", body: JSON.stringify(body),
      headers: { "Content-Type": "application/json", "X-Sarathi-Token": TOKEN } })
    .then((res) => { a.sent = res.ok ? "Sent" : "This question is no longer open"; if (!res.ok) a.open = false; })
    .catch(() => { a.sent = "Could not reach the harness. Try again."; })
    .finally(render);
  render();
}
// Every open question, from every run, at every level: a person should not have to hunt.
function askCard(all) {
  const open = all.flatMap((r) => r.asks.filter((a) => a.open).map((a) => [r, a]));
  const key = open.map(([, a]) => a.id).join(" ");
  if (key !== asksKey) { asksKey = key; asksMoved = performance.now(); }
  if (!open.length) return null;
  return h("div", { class: "card needs", role: "region", "aria-label": "Needs your decision" },
    h("h2", {}, "Needs your decision"),
    open.map(([r, a]) => h("div", { class: "ask" },
      h("div", { class: "why" }, r.agent + ": ", h("button", { class: "link", "data-key": "ask:" + a.id,
                 onclick: () => openRun(r.id) }, short(r.task || r.id, 80))),
      a.kind === "approval"
        ? [h("div", { class: "what" }, "Run " + a.tool + "? It cannot be undone."),
           h("div", { class: "why mono", tabindex: "0", "aria-label": "Arguments" }, JSON.stringify(a.args, null, 1)),
           h("div", { class: "why" }, "Undo: " + (a.undo || "not stated"))]
        : [h("div", { class: "what" }, "Give the agent this correction?"),
           a.reasons.length ? h("div", { class: "why" }, "Why: " + a.reasons.join("; ")) : null,
           h("textarea", { "data-ask": a.id, "aria-label": "Correction text. You can edit it before approving.",
                           oninput: (ev) => { a.draft = ev.target.value; } }, a.draft)],
      a.note ? h("div", { class: "why", role: "status" }, a.note) : null,
      a.sent ? h("div", { class: "why", role: "status" }, a.sent)
        : h("div", { class: "acts" },
            a.exact ? h("button", { class: "btn yes", "data-key": "yes:" + a.id, onclick: () => decide(a, true) }, "Approve")
              : h("button", { class: "btn", "data-key": "load:" + a.id, onclick: loadExact }, "Load the exact values to approve"),
            h("button", { class: "btn", "data-key": "no:" + a.id, onclick: () => decide(a, false) },
              a.kind === "approval" ? "Deny" : "Reject")))));
}
function evalCard(r) {
  if (!r.evals.length) return null;
  const shown = detail === "full" ? r.evals : r.evals.filter((v) => !v.passed || v.where !== "step").slice(-8);
  const stage = (r.evals.find((v) => v.stage) || {}).stage || r.env;
  return h("div", { class: "card" }, h("h2", {}, "Evaluation" + (stage ? " (" + stage + ")" : "")),
    shown.map((v) => h("div", { class: "next" }, icon(v.passed ? "good" : "warn"),
      h("div", {}, h("div", { class: "what" }, ABOUT[v.about] + ": " + (WHERE[v.where] || "check").toLowerCase() + " ",
          h("span", { class: "score" }, (v.passed ? "passed" : "did not pass")
            + (v.score === null || v.score === undefined ? "" : ", score " + Number(v.score).toFixed(2)))),
        v.reasons.length ? h("div", { class: "state" }, v.reasons.join("; ")) : null,
        !v.passed && v.step ? h("button", { class: "link", "data-key": "goto:" + v.about + v.where + v.step,
            onclick: () => openRun(r.id, v.step) }, "Go to turn " + v.step) : null))));
}

function meter(label, used, max, fmt) {
  const has = max !== null && max !== undefined;
  const pct = has && max > 0 ? Math.min(100, (used / max) * 100) : 0;
  const text = fmt(used) + (has ? " of " + fmt(max) : " (no limit)");
  return h("div", { class: "meter", title: label + ": " + text },
    h("div", { class: "top" }, h("span", { class: "label" }, label), h("span", { class: "val" }, text)),
    has ? h("div", { class: "bar", role: "meter", "aria-label": label, "aria-valuemin": 0,
                     "aria-valuemax": max, "aria-valuenow": Math.min(used, max) },
            h("i", { style: "width:" + pct.toFixed(1) + "%" })) : null,
    has && used >= max ? h("div", { class: "note" }, icon("warn"), "Limit reached") : null);
}

// ---------------------------------------------------------------- level 3: one run and its loop
const RANK = { bad: 4, warn: 3, wait: 2, good: 1, info: 0 };
function runView(r) {
  const o = outcome(r), v = verdict(r), idx = STAGES.findIndex((s) => s[0] === r.stage);
  const L = r.limits || {}, deep = who === "developer" || detail === "full";

  const pipe = h("div", { class: "pipe" }, STAGES.map(([key, name, what], i) => {
    let state = i < idx ? "done" : i > idx ? "idle" : "active";
    if (r.status === "degraded" && i === idx) state = "stopped";
    if (r.status === "ok" && i === idx) state = "done";
    const mark = state === "active" ? h("span", { class: "pulse", role: "img", "aria-label": "Active" })
               : state === "done" ? icon("good") : state === "stopped" ? icon("bad") : null;
    return h("div", { class: "stage " + state }, h("div", { class: "name" }, mark, name),
             h("div", { class: "what" }, what),
             h("div", { class: "now" }, i === idx ? (r.status === "degraded" ? "Stopped here" : r.note) : ""));
  }));
  const loop = h("p", { class: "loopline" }, "The loop: Model, Gate, Tool, Checks, then back to Model until it answers. "
    + (r.steps ? "Turn " + (L.max_steps ? Math.min(r.steps, L.max_steps) + " of at most " + L.max_steps : r.steps) + "."
               : "Not started."));

  // one group for each turn of the loop; the step level opens in place
  const turns = [];
  for (const x of r.rows) {
    const last = turns[turns.length - 1];
    if (last && last.n === x.turn) last.rows.push(x); else turns.push({ n: x.turn, rows: [x] });
  }
  const story = h("div", { class: "story", id: "story", tabindex: "0", "aria-label": "Turns of the loop, oldest first" },
    turns.map((t, i) => {
      const key = r.id + ":" + t.n, worst = t.rows.reduce((a, x) => RANK[x.kind] > RANK[a] ? x.kind : a, "info");
      const head = t.rows.find((x) => x.kind !== "info" && RANK[x.kind] === RANK[worst]) || t.rows[0];
      const open = turnOpen.has(key) ? turnOpen.get(key) : who !== "pm" && detail !== "lite" && (deep || i === turns.length - 1);
      const box = h("details", { class: "turn", "data-turn": t.n }, h("summary", { "data-key": "turn:" + key },
          icon(worst), h("span", {}, (t.n ? "Turn " + t.n : "Start") + ": " + head.text),
          h("span", { class: "t" }, t.rows.length + (t.rows.length === 1 ? " step, +" : " steps, +") + t.rows[0].t.toFixed(1) + "s")),
        h("ol", { class: "rows" }, t.rows.map((x) => h("li", { class: "row" }, icon(x.kind),
          h("div", {}, h("div", { class: "text" }, x.text, x.chip ? h("span", { class: "chip " + x.chip }, x.chip) : null),
            x.detail ? h("div", { class: "detail" + (x.mono ? " mono" : "") }, x.detail) : null),
          h("span", { class: "t" }, "+" + x.t.toFixed(1) + "s")))));
      box.open = open;
      box.firstChild.addEventListener("click", () => turnOpen.set(key, !box.open));   // the reader's own choice
      return box;
    }));

  const pending = r.queue.filter((q) => !FINAL.has(q.state)).length;
  const next = h("div", { class: "card" }, h("h2", {}, r.agent + " is about to do"),
    r.queue.length ? r.queue.map((q) => {
      const [kind, label] = NEXT[q.state];
      return h("div", { class: "next" + (FINAL.has(q.state) ? "" : " live") },
        q.state === "running" ? h("span", { class: "pulse", role: "img", "aria-label": "Running", style: "margin:5px" }) : icon(kind),
        h("div", {}, h("div", { class: "what" }, q.tool, q.risk ? h("span", { class: "chip " + q.risk }, q.risk) : null),
          h("div", { class: "state" }, label + (q.note ? ": " + q.note : "")),
          Object.keys(q.args).length ? h("div", { class: "args" }, short(q.args, 140)) : null));
    }) : h("div", { class: "idle-note" }, r.status === "running"
      ? "Nothing queued. The model is deciding the next step." : "Nothing queued. The run has ended."),
    r.queue.length && !pending && r.status === "running"
      ? h("div", { class: "idle-note", style: "margin-top:8px" }, "This step is finished. The model is deciding the next one.") : null);

  const boss = runs.get(r.parent), kids = order.map((id) => runs.get(id)).filter((x) => x.parent === r.id);
  const rail = h("div", { class: "rail" },
    h("div", { class: "card" }, h("h2", {}, "Outcome of " + r.agent + (r.env ? " (" + r.env + ")" : "")),
      h("div", { class: "outcome" }, icon(v.kind), h("div", {}, h("div", { class: "big" }, o.big),
        o.why ? h("div", { class: "why" }, o.why) : null,
        v.text !== o.big ? h("div", { class: "why" }, v.kind === "good" ? "Its test case expected this, so the run went as it should."
                                                                    : "Its test case did not pass.") : null,
        h("div", { class: "why" }, Number(r.tokens || 0).toLocaleString() + " tokens, " + money(r.dollars)
          + ", " + r.steps + " turns" + (r.model ? ", model " + r.model : "")),
        boss ? h("div", { class: "why" }, "Called by ", h("button", { class: "link", "data-key": "boss",
            onclick: () => openRun(boss.id) }, boss.agent + ": " + short(boss.task, 50))) : null)),
      r.unresolved.length ? h("div", {}, h("div", { class: "why", style: "margin-top:12px" }, "Not resolved:"),
        h("ul", { class: "plain" }, r.unresolved.map((u) => h("li", {}, u)))) : null),
    who === "pm" ? null : next,
    kids.length ? h("div", { class: "card" }, h("h2", {}, "Handed work to"), kids.map((k) =>
      h("div", { class: "next" }, icon(verdict(k).kind), h("div", {},
        h("button", { class: "link", "data-key": "kid:" + k.id, onclick: () => openRun(k.id) }, k.agent + ": " + short(k.task, 60)),
        h("div", { class: "state" }, verdict(k).text))))) : null,
    evalCard(r),
    h("div", { class: "card" }, h("h2", {}, "Budget used"),
      meter("Turns", r.steps, L.max_steps, (n) => String(n)),
      meter("Tokens", r.tokens, L.max_tokens, (n) => Number(n).toLocaleString()),
      meter("Cost", r.dollars, L.max_dollars, money),
      meter("Time", r.seconds, L.max_seconds, (n) => Number(n).toFixed(1) + "s")),
    r.tools.length ? h("div", { class: "card" }, h("h2", {}, "Tools: used and allowed"),
      toolsOf([r]).map((x) => toolRow(x, 1))) : null);

  const table = deep && detail !== "lite" ? h("details", {}, h("summary", {}, "All " + r.events.length + " events as a table"),
    h("div", { class: "scroll" }, h("table", {},
      h("thead", {}, h("tr", {}, h("th", {}, "Time"), h("th", {}, "Event"), h("th", {}, "Details"))),
      h("tbody", {}, r.events.map((e) => {
        const rest = Object.assign({}, e); delete rest.ts; delete rest.trace_id; delete rest.event;
        return h("tr", {}, h("td", { class: "num" }, "+" + Math.max(0, (e.ts || r.t0) - r.t0).toFixed(2) + "s"),
                 h("td", {}, h("code", {}, e.event)), h("td", { class: "json" }, JSON.stringify(rest)));
      }))))) : null;

  return [h("div", { class: "stack" },
    h("div", { class: "card" }, h("p", { class: "task" }, h("b", {}, "Task: "), r.task || "(none)"), pipe, loop),
    h("div", { class: "cols", style: "margin-top:0" },
      h("div", { class: "card" }, h("h2", {}, "What happened, turn by turn"), story, table), rail)), story];
}

function render() {
  queued = false;
  const active = document.activeElement || document.body;
  const typing = active.dataset.ask, caret = typing ? active.selectionStart : 0;   // keep the cursor
  const held = active.dataset.key;                                                 // and the focus
  const all = order.map((id) => runs.get(id));
  const s = stats(all), stat = (big, label) => h("div", {}, h("b", {}, big), h("span", {}, label));
  document.getElementById("totals").replaceChildren(...(all.length ? [
    stat(String(new Set(all.map((x) => x.agent)).size), "agents"), stat(String(s.n), "runs"),
    stat(String(s.running), "running now"), stat(String(s.early), "stopped early"),
    stat(s.tokens.toLocaleString(), "tokens used"), stat(money(s.dollars), "spent"),
    stat(String(s.waiting), "waiting for you"),
  ] : []));
  document.body.className = detail + " view-" + who;
  document.getElementById("sceneBtn").hidden = detail === "lite";
  document.getElementById("asks").replaceChildren(askCard(all) || "");

  const r = runs.get(selected);
  if (nav.level === "run" && r) nav.agent = r.agent;
  if (nav.level === "run" && !r && all.length) nav = { level: "fleet", agent: "" };
  if (nav.level === "agent" && !all.some((x) => x.agent === nav.agent)) nav = { level: "fleet", agent: "" };
  const crumb = (text, act, here) => h("button", here ? { "aria-current": "page", disabled: "" }
                                                     : { "data-key": "crumb:" + text, onclick: act }, text);
  const sep = () => h("span", { class: "sep", "aria-hidden": "true" }, "\u203a");
  document.getElementById("crumbs").replaceChildren(...[
    crumb("All agents", openFleet, nav.level === "fleet"),
    nav.level !== "fleet" ? [sep(), crumb(nav.agent, () => openAgent(nav.agent), nav.level === "agent")] : [],
    nav.level === "run" && r ? [sep(), crumb(short(r.task || r.id, 60), null, true)] : [],
  ].flat());

  const app = document.getElementById("app");
  let story = null;
  if (!all.length) { /* the page's own "Waiting for a run" stays */ }
  else if (nav.level === "fleet") app.replaceChildren(fleetView(all));
  else if (nav.level === "agent") app.replaceChildren(agentView(nav.agent, all.filter((x) => x.agent === nav.agent)));
  else if (r) { let view; [view, story] = runView(r); app.replaceChildren(view); }

  if (story) {
    story.scrollTop = stick ? story.scrollHeight : storyTop;
    if (focusTurn !== null) {
      const box = story.querySelector('details[data-turn="' + focusTurn + '"]');
      if (box) box.scrollIntoView({ block: "nearest" });
      focusTurn = null; storyTop = story.scrollTop;
    }
    story.addEventListener("scroll", () => {
      storyTop = story.scrollTop;
      stick = story.scrollHeight - story.scrollTop - story.clientHeight < 40;
    });
  }
  const box = typing && document.querySelector('textarea[data-ask="' + CSS.escape(typing) + '"]');
  if (box) { box.focus(); box.setSelectionRange(caret, caret); }
  else if (held) { const el = document.querySelector('[data-key="' + CSS.escape(held) + '"]'); if (el) el.focus(); }
  drawSoon();
}

function onEvent(e) {
  if (!e || !e.trace_id) return;
  const r = runs.get(e.trace_id) || newRun(e.trace_id, e);
  r.events.push(e);
  if (e.ts) {
    lastTs = Math.max(lastTs, e.ts);
    clockSkew = Math.min(clockSkew, Date.now() / 1000 - e.ts);
  }
  reduce(r, e);
  drawSoon();
  if (follow || selected === null) selected = order[order.length - 1];
  if (!queued) { queued = true; requestAnimationFrame(render); }
}

// ---------------------------------------------------------------- the optional 3D scene
// Its code is a second file, fetched the first time someone asks for it.
let drawSoon = () => {}, clockSkew = Infinity, sceneLoaded = false;
function showScene() {
  const slot = document.getElementById("sceneSlot"), btn = document.getElementById("sceneBtn");
  const on = sceneOn && detail !== "lite";
  btn.setAttribute("aria-pressed", String(on));
  slot.hidden = !on;
  if (on && !sceneLoaded) {
    sceneLoaded = true;
    document.head.append(h("script", { src: "scene.js" + location.search }));
  }
  drawSoon();
}
(function wireControls() {
  const whoBox = document.getElementById("who"), detailBox = document.getElementById("detail");
  whoBox.value = who; detailBox.value = detail;
  whoBox.addEventListener("change", () => {
    who = whoBox.value; saved("sarathi.who", who);
    if (who === "developer" && order.length) {          // a developer starts at the latest run
      follow = true; selected = order[order.length - 1]; nav = { level: "run", agent: "" };
    }
    render();
  });
  detailBox.addEventListener("change", () => {
    detail = detailBox.value; saved("sarathi.detail", BASE + ":" + detail); showScene(); render();
  });
  document.getElementById("sceneBtn").addEventListener("click", () => { sceneOn = !sceneOn; showScene(); });
  showScene();
})();

(function wireStart() {
  if (!Array.isArray(AGENTS) || !AGENTS.length) return;
  const form = document.getElementById("start"), pick = document.getElementById("startAgent");
  const task = document.getElementById("startTask"), msg = document.getElementById("startMsg");
  pick.replaceChildren(...AGENTS.map((name) => h("option", { value: name }, name)));
  pick.hidden = AGENTS.length === 1;
  form.hidden = false;
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    if (!task.value.trim()) return;
    msg.textContent = "Starting";
    fetch("run" + location.search, { method: "POST",
        body: JSON.stringify({ agent: pick.value, task: task.value }),
        headers: { "Content-Type": "application/json", "X-Sarathi-Token": TOKEN } })
      .then((res) => res.text().then((text) => {
        msg.textContent = res.ok ? "Started. It appears below." : text;
        if (res.ok) { task.value = ""; follow = true; nav = { level: "run", agent: pick.value }; }
      }))
      .catch(() => { msg.textContent = "Could not reach the harness."; });
  });
})();

let lastId = -1;
function connect() {
  const es = new EventSource("events" + location.search);
  const conn = document.getElementById("conn"), text = document.getElementById("connText");
  es.onopen = () => { conn.classList.add("on"); text.textContent = "Live"; };
  es.onerror = () => { conn.classList.remove("on"); text.textContent = "Reconnecting"; };
  es.onmessage = (m) => {
    const id = Number(m.lastEventId);
    if (id <= lastId) return;
    lastId = id;
    try { onEvent(JSON.parse(m.data)); } catch (err) { /* skip a malformed event */ }
  };
}
connect();
</script>
</body>
</html>
"""
