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
.runs { display: flex; gap: 8px; flex-wrap: wrap; margin: 16px 0 12px; }
.run { border: 1px solid var(--hairline); background: var(--surface); color: var(--ink);
  border-radius: 999px; padding: 5px 12px; font: inherit; cursor: pointer; max-width: 320px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.run[aria-pressed="true"] { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }
.run:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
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

/* scene: agents around the harness */
#topRow { margin-top: 0; margin-bottom: 16px; }
#topRow[hidden] { display: none; }
#sceneCard { padding-bottom: 12px; }
.scenehead { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; }
.scenehead h2 { margin: 0; }
.scenehead .count { color: var(--ink); }
.scenehead .hint { margin-left: auto; color: var(--ink-2); font-size: 12px; }
#scene { display: block; width: 100%; height: 380px; margin-top: 6px; cursor: grab;
  touch-action: none; border-radius: 8px; }
#scene:active { cursor: grabbing; }
#scene:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.legend { display: flex; gap: 16px; flex-wrap: wrap; color: var(--ink-2); font-size: 12px;
  margin-top: 6px; }
.legend span { display: inline-flex; align-items: center; gap: 6px; }
.legend svg { flex: none; }
#tip { position: fixed; pointer-events: none; background: var(--surface); color: var(--ink);
  border: 1px solid var(--hairline); border-radius: 6px; padding: 6px 9px; font-size: 12.5px;
  max-width: 300px; box-shadow: 0 4px 14px rgba(0,0,0,0.18); z-index: 5; }
#tip[hidden] { display: none; }
#tip b { display: block; font-weight: 600; }
#tip span { color: var(--ink-2); }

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
  #scene { height: 260px; }
  .scenehead .hint { margin-left: 0; }
}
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
  <div class="runs" id="runs" aria-label="Runs"></div>
  <div class="cols" id="topRow" hidden>
  <div class="card" id="sceneCard">
    <div class="scenehead"><h2>Agents</h2><span class="count" id="sceneCount"></span>
      <span class="hint">Drag to turn. Click an agent to open it.</span></div>
    <canvas id="scene" tabindex="0" role="img" aria-label="Agents around the harness"></canvas>
    <div class="legend" aria-label="Legend">
      <span><svg width="14" height="14"><circle cx="7" cy="7" r="5" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>read tool</span>
      <span><svg width="14" height="14"><path d="M7 1.5 12.5 7 7 12.5 1.5 7Z" fill="none" stroke="#f18a59" stroke-width="1.5"/></svg>write tool</span>
      <span><svg width="14" height="14"><path d="M7 1 12.2 4v6L7 13 1.8 10V4Z" fill="none" stroke="#dc3c3d" stroke-width="2"/></svg>irreversible tool</span>
      <span><svg width="14" height="14"><circle cx="7" cy="7" r="4" fill="none" stroke="#257de0" stroke-width="1.5" stroke-dasharray="2 2"/></svg>about to run</span>
      <span><svg width="14" height="14"><circle cx="7" cy="7" r="4.5" fill="#257de0"/></svg>running</span>
      <span><svg width="14" height="14"><path d="M4 2v10M10 2v10" stroke="#f18a59" stroke-width="2"/></svg>waiting for approval</span>
    </div>
  </div>
  <div class="rail" id="topRail"></div>
  </div>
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
const WHERE = { step: "Check during the run", final: "Check of the answer", after: "Check after the work" };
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
              agent: "agent", model: "", queue: [], env: "", asks: [], evals: [], fallbacks: [] };
  runs.set(id, r); order.push(id);
  return r;
}
function row(r, e, kind, text, detail, mono, chip) {
  r.rows.push({ kind, text, detail: detail || "", mono: !!mono, chip: chip || "",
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
      r.agent = e.agent || r.agent; r.env = e.env || r.env;
      if (e.tools) { r.tools = e.tools; for (const x of e.tools) r.risks[x.name] = x.risk; }
      if (e.event === "run_resumed") {
        r.steps = e.steps || r.steps;
        row(r, e, "info", "Resumed from a checkpoint",
            e.in_flight ? "A step was in flight when the run stopped. It is finished first." : "");
      } else row(r, e, "info", "Task received", r.task);
      at(r, "model", "Thinking"); break;
    case "model_step":
      r.steps = e.step; r.tokens = e.tokens; r.dollars = e.dollars; r.seconds = e.seconds;
      r.model = e.model || r.model;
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
      r.evals.push({ where: e.where, passed: e.passed, score: e.score, reasons: e.reasons || [] });
      if (e.where === "step" || e.where === "after")
        row(r, e, e.passed ? "good" : "warn", WHERE[e.where] + (e.passed ? ": passed" : ": found a problem"),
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
      row(r, e, "wait", t + (e.undo ? " needs a person's approval" : " cannot be undone, so it needs approval"), e.undo ? "To reverse it: " + e.undo : "", false, "irreversible");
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
  if (r.status === "running") return { kind: "wait", big: "Running", why: "Step " + r.steps + " so far." };
  if (r.status === "ok" && r.unresolved.length)
    return { kind: "warn", big: "Completed with open items", why: "The run finished, but something was not done." };
  if (r.status === "ok" && r.fallbacks.length)
    return { kind: "warn", big: "Completed on a backup", why: "The first model failed, so " + r.fallbacks.join(", ") + " answered." };
  if (r.status === "ok") return { kind: "good", big: "Completed", why: "The model returned an answer and every check passed." };
  return { kind: "bad", big: STOPS[r.stop] || "Stopped", why: r.reason };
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
  a.sent = "Sending";
  const body = { id: a.id, ok };
  if (ok && a.kind === "correction" && a.draft.trim() && a.draft !== a.text) body.text = a.draft;
  fetch("decide" + location.search, { method: "POST", body: JSON.stringify(body),
      headers: { "Content-Type": "application/json", "X-Sarathi-Token": TOKEN } })
    .then((res) => { a.sent = res.ok ? "Sent" : "This question is no longer open"; if (!res.ok) a.open = false; })
    .catch(() => { a.sent = "Could not reach the harness. Try again."; })
    .finally(render);
  render();
}
function askCard(r) {
  const open = r.asks.filter((a) => a.open);
  if (!open.length) return null;
  return h("div", { class: "card needs", role: "region", "aria-label": "Needs your decision" },
    h("h2", {}, "Needs your decision"),
    open.map((a) => h("div", { class: "ask" },
      a.kind === "approval"
        ? [h("div", { class: "what" }, "Run " + a.tool + (a.undo ? "?" : "? It cannot be undone.")),
           h("div", { class: "why mono", tabindex: "0", "aria-label": "Arguments" }, JSON.stringify(a.args, null, 1)),
           h("div", { class: "why" }, "To reverse it: " + (a.undo || "not stated"))]
        : [h("div", { class: "what" }, "Give the agent this correction?"),
           a.reasons.length ? h("div", { class: "why" }, "Why: " + a.reasons.join("; ")) : null,
           h("textarea", { "data-ask": a.id, "aria-label": "Correction text. You can edit it before approving.",
                           oninput: (ev) => { a.draft = ev.target.value; } }, a.draft)],
      a.sent ? h("div", { class: "why", role: "status" }, a.sent)
        : h("div", { class: "acts" },
            a.exact ? h("button", { class: "btn yes", onclick: () => decide(a, true) }, "Approve")
              : h("button", { class: "btn", onclick: loadExact }, "Load the exact values to approve"),
            h("button", { class: "btn", onclick: () => decide(a, false) }, a.kind === "approval" ? "Deny" : "Reject")))));
}
function evalCard(r) {
  if (!r.evals.length) return null;
  return h("div", { class: "card" }, h("h2", {}, "Evaluation"),
    r.evals.slice(-6).map((v) => h("div", { class: "next" }, icon(v.passed ? "good" : "warn"),
      h("div", {}, h("div", { class: "what" }, WHERE[v.where] || "Check", " ",
          h("span", { class: "score" }, (v.passed ? "passed" : "did not pass")
            + (v.score === null || v.score === undefined ? "" : ", score " + Number(v.score).toFixed(2)))),
        v.reasons.length ? h("div", { class: "state" }, v.reasons.join("; ")) : null))));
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

function render() {
  queued = false;
  const typing = document.activeElement && document.activeElement.dataset.ask;   // keep the cursor
  const caret = typing ? document.activeElement.selectionStart : 0;
  const bar = document.getElementById("runs");
  bar.replaceChildren(...order.slice(-12).reverse().map((id) => {
    const r = runs.get(id), o = outcome(r);
    return h("button", { class: "run", "aria-pressed": String(id === selected),
                         title: r.task, onclick: () => { selected = id; follow = id === order[order.length - 1]; stick = true; render(); } },
             r.agent + " \u00b7 " + o.big + ": " + short(r.task || id, 38));
  }));
  const all = order.map((id) => runs.get(id));
  const sum = (f) => all.reduce((n, x) => n + (Number(f(x)) || 0), 0);
  const stat = (big, label) => h("div", {}, h("b", {}, big), h("span", {}, label));
  document.getElementById("totals").replaceChildren(...(all.length ? [
    stat(String(all.length), "runs"),
    stat(String(all.filter((x) => x.status === "running").length), "running now"),
    stat(String(all.filter((x) => x.status === "degraded").length), "stopped early"),
    stat(sum((x) => x.tokens).toLocaleString(), "tokens used"),
    stat(money(sum((x) => x.dollars)), "spent"),
    stat(String(all.filter((x) => x.asks.some((a) => a.open)).length), "waiting for you"),
  ] : []));
  const live = all.filter((x) => x.status === "running").length;
  document.getElementById("topRow").hidden = !all.length;
  const countText = all.length + (all.length === 1 ? " agent: " : " agents: ") + live + " running, " + (all.length - live) + " finished";
  document.getElementById("sceneCount").textContent = countText;
  document.getElementById("scene").setAttribute("aria-label", "Agents around the harness. " + countText + ". The run bar above lists each one.");
  const r = runs.get(selected);
  if (!r) return;
  const o = outcome(r), idx = STAGES.findIndex((s) => s[0] === r.stage);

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

  const story = h("ol", { class: "rows", id: "story", tabindex: "0", "aria-label": "Steps, oldest first" }, r.rows.map((x) =>
    h("li", { class: "row" }, icon(x.kind),
      h("div", {}, h("div", { class: "text" }, x.text, x.chip ? h("span", { class: "chip " + x.chip }, x.chip) : null),
        x.detail ? h("div", { class: "detail" + (x.mono ? " mono" : "") }, x.detail) : null),
      h("span", { class: "t" }, "+" + x.t.toFixed(1) + "s"))));

  const open = r.queue.filter((q) => !FINAL.has(q.state)).length;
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
    r.queue.length && !open && r.status === "running"
      ? h("div", { class: "idle-note", style: "margin-top:8px" }, "This step is finished. The model is deciding the next one.") : null);

  const L = r.limits || {};
  document.getElementById("topRail").replaceChildren(
    askCard(r) || "",
    h("div", { class: "card" }, h("h2", {}, "Outcome of " + r.agent + (r.env ? " (" + r.env + ")" : "")),
      h("div", { class: "outcome" }, icon(o.kind), h("div", {}, h("div", { class: "big" }, o.big),
        o.why ? h("div", { class: "why" }, o.why) : null,
        h("div", { class: "why" }, Number(r.tokens || 0).toLocaleString() + " tokens, " + money(r.dollars)
          + ", " + r.steps + " steps" + (r.model ? ", model " + r.model : "")))),
      r.unresolved.length ? h("div", {}, h("div", { class: "why", style: "margin-top:12px" }, "Not resolved:"),
        h("ul", { class: "plain" }, r.unresolved.map((u) => h("li", {}, u)))) : null),
    next);
  const rail = h("div", { class: "rail" },
    h("div", { class: "card" }, h("h2", {}, "Budget used"),
      meter("Steps", r.steps, L.max_steps, (v) => String(v)),
      meter("Tokens", r.tokens, L.max_tokens, (v) => Number(v).toLocaleString()),
      meter("Cost", r.dollars, L.max_dollars, money),
      meter("Time", r.seconds, L.max_seconds, (v) => Number(v).toFixed(1) + "s")),
    evalCard(r),
    r.tools.length ? h("div", { class: "card" }, h("h2", {}, "Tools and their risk"),
      r.tools.map((x) => h("div", { class: "tool" }, h("code", {}, x.name),
        h("span", { class: "chip " + x.risk }, x.risk)))) : null);

  const table = h("details", {}, h("summary", {}, "All " + r.events.length + " events as a table"),
    h("div", { class: "scroll" }, h("table", {},
      h("thead", {}, h("tr", {}, h("th", {}, "Time"), h("th", {}, "Event"), h("th", {}, "Details"))),
      h("tbody", {}, r.events.map((e) => {
        const rest = Object.assign({}, e); delete rest.ts; delete rest.trace_id; delete rest.event;
        return h("tr", {}, h("td", { class: "num" }, "+" + Math.max(0, (e.ts || r.t0) - r.t0).toFixed(2) + "s"),
                 h("td", {}, h("code", {}, e.event)), h("td", { class: "json" }, JSON.stringify(rest)));
      })))));

  document.getElementById("app").replaceChildren(
    h("div", { class: "card" }, h("p", { class: "task" }, h("b", {}, "Task: "), r.task || "(none)"), pipe),
    h("div", { class: "cols" }, h("div", { class: "card" }, h("h2", {}, "What happened"), story, table), rail));
  story.scrollTop = stick ? story.scrollHeight : storyTop;
  const box = typing && document.querySelector('textarea[data-ask="' + CSS.escape(typing) + '"]');
  if (box) { box.focus(); box.setSelectionRange(caret, caret); }
  drawSoon();
  story.addEventListener("scroll", () => {
    storyTop = story.scrollTop;
    stick = story.scrollHeight - story.scrollTop - story.clientHeight < 40;
  });
}

function onEvent(e) {
  if (!e || !e.trace_id) return;
  const r = runs.get(e.trace_id) || newRun(e.trace_id, e);
  r.events.push(e);
  if (e.ts) {
    lastTs = Math.max(lastTs, e.ts);
    scene.skew = Math.min(scene.skew, Date.now() / 1000 - e.ts);
  }
  reduce(r, e);
  drawSoon();
  if (follow || selected === null) selected = order[order.length - 1];
  if (!queued) { queued = true; requestAnimationFrame(render); }
}


// ---------------------------------------------------------------- scene
// A small hand-drawn 3D view: the harness in the middle, each agent on a ring around it with
// its tools, and each action travelling along the link to its tool. No library is used.
const SEATS = [0, 4, 2, 6, 1, 5, 3, 7];
const scene = { yaw: 0.55, pitch: 0.6, skew: Infinity, drag: null, hits: [], raf: 0, css: {} };
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
const ease = (p) => { p = Math.max(0, Math.min(1, p)); return 1 - Math.pow(1 - p, 3); };
const mix = (a, b, p) => [a[0] + (b[0] - a[0]) * p, a[1] + (b[1] - a[1]) * p, a[2] + (b[2] - a[2]) * p];

function sceneNow() {
  if (window.SARATHI_FREEZE) return lastTs + 0.35;
  return Date.now() / 1000 - (isFinite(scene.skew) ? scene.skew : 0);
}
function palette() {
  const c = getComputedStyle(document.documentElement), get = (n) => c.getPropertyValue(n).trim();
  scene.css = { ink: get("--ink"), ink2: get("--ink-2"), grid: get("--grid"), axis: get("--axis"),
                accent: get("--accent"), hi: get("--accent-hi"), surface: get("--surface"),
                good: get("--good"), warning: get("--warning"), serious: get("--serious"),
                critical: get("--critical") };
}
function drawSoon() { if (!scene.raf) scene.raf = requestAnimationFrame(drawScene); }

function drawScene() {
  scene.raf = 0;
  const canvas = document.getElementById("scene");
  const shown = order.slice(-8).map((id) => runs.get(id));
  if (!canvas || !shown.length || !canvas.clientWidth) return;
  const dpr = window.devicePixelRatio || 1, w = canvas.clientWidth, hgt = canvas.clientHeight;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(hgt * dpr)) {
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(hgt * dpr);
  }
  const ctx = canvas.getContext("2d"), C = scene.css, now = sceneNow();
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, hgt);
  ctx.lineJoin = "round"; ctx.lineCap = "round";

  const cy = Math.cos(scene.yaw), sy = Math.sin(scene.yaw), cp = Math.cos(scene.pitch), sp = Math.sin(scene.pitch);
  const unit = Math.min(w / 8.4, hgt / 5.7);
  const wide = Math.max(1, Math.min(1.9, (w / hgt) / 2));     // use a wide card's width
  const P = (p) => {
    const x = p[0] * cy - p[2] * sy, z = p[0] * sy + p[2] * cy;
    const y = p[1] * cp - z * sp, depth = p[1] * sp + z * cp, k = 12 / (12 + depth);
    return { x: w / 2 + x * k * unit * wide, y: hgt * 0.5 - y * k * unit, k: k * unit, z: depth };
  };
  const ring = (radius, y) => {
    ctx.beginPath();
    for (let i = 0; i <= 48; i++) {
      const a = (i / 48) * Math.PI * 2, q = P([Math.cos(a) * radius, y, Math.sin(a) * radius]);
      if (i) ctx.lineTo(q.x, q.y); else ctx.moveTo(q.x, q.y);
    }
  };
  const labels = [];
  const label = (text, x, y, color, bold) => labels.push([text, x, y, color, bold]);
  const write = (text, x, y, color, bold) => {
    ctx.font = (bold ? "600 " : "") + "12px system-ui, -apple-system, 'Segoe UI', sans-serif";
    ctx.textAlign = "center"; ctx.textBaseline = "top";
    ctx.lineWidth = 3; ctx.strokeStyle = C.surface; ctx.strokeText(text, x, y);
    ctx.fillStyle = color; ctx.fillText(text, x, y);
  };
  const shape = (risk, x, y, r) => {             // the tool's risk is its shape, not only its color
    ctx.beginPath();
    if (risk === "write") { ctx.moveTo(x, y - r); ctx.lineTo(x + r, y); ctx.lineTo(x, y + r); ctx.lineTo(x - r, y); ctx.closePath(); }
    else if (risk === "irreversible") {
      for (let i = 0; i < 6; i++) { const a = Math.PI / 2 + i * Math.PI / 3; ctx[i ? "lineTo" : "moveTo"](x + Math.cos(a) * r, y - Math.sin(a) * r); }
      ctx.closePath();
    } else ctx.arc(x, y, r * 0.9, 0, Math.PI * 2);
  };

  // floor: the orbit the agents sit on
  ctx.lineWidth = 1; ctx.strokeStyle = C.grid; ring(2.7, 0); ctx.stroke();

  const draws = [];
  scene.hits = [];
  const CORE = [0, 0, 0];
  shown.forEach((r, i) => {
    // seats are taken in an order that keeps agents apart: opposite first, then between
    const slot = SEATS[order.indexOf(r.id) % 8] * (Math.PI * 2 / 8) - Math.PI / 2;
    const home = [Math.cos(slot) * 2.7, 0, Math.sin(slot) * 2.7];
    const born = ease((now - r.t0) / 0.9), pos = mix(CORE, home, born);
    const a = P(pos), running = r.status === "running", sel = r.id === selected;
    const radius = Math.max(9, 0.36 * a.k * born);

    // spin-up: a ring leaves the harness as the agent appears
    const age = now - r.t0;
    if (age >= 0 && age < 1.3) draws.push({ z: 99, f: () => {
      ctx.globalAlpha = 1 - age / 1.3; ctx.strokeStyle = C.accent; ctx.lineWidth = 2;
      ring(0.5 + age * 1.6, 0); ctx.stroke(); ctx.globalAlpha = 1;
    } });

    // the tether back to the harness
    const core = P(CORE);
    draws.push({ z: 98, f: () => {
      const far = Math.hypot(a.x - core.x, a.y - core.y) || 1, stop = Math.max(0, 1 - radius / far);
      ctx.strokeStyle = C.grid; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(core.x, core.y);
      ctx.lineTo(core.x + (a.x - core.x) * stop, core.y + (a.y - core.y) * stop); ctx.stroke();
    } });

    // tools around the agent
    const n = Math.max(r.tools.length, 1), spots = {};
    r.tools.forEach((tool, k) => {
      const b = slot + (k - (n - 1) / 2) * Math.min(0.55, 1.9 / n);
      const at3 = mix(CORE, [home[0] + Math.cos(b) * 1.38, 0, home[2] + Math.sin(b) * 1.38], born);
      const q = P(at3); spots[tool.name] = q;
      const mine = r.queue.filter((x) => (x.alias || x.tool) === tool.name && !FINAL.has(x.state));
      const busy = mine.some((x) => x.state === "running");
      const size = Math.max(5, 0.115 * q.k * born);
      const gap = Math.hypot(q.x - a.x, q.y - a.y) || 1, edge = Math.min(0.9, radius / gap);
      const from = { x: a.x + (q.x - a.x) * edge, y: a.y + (q.y - a.y) * edge };
      q.from = from;
      draws.push({ z: q.z, f: () => {
        ctx.strokeStyle = C.grid; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(from.x, from.y); ctx.lineTo(q.x, q.y); ctx.stroke();
        if (busy) { ctx.beginPath(); ctx.arc(q.x, q.y, size * 2.1, 0, Math.PI * 2); ctx.fillStyle = C.accent; ctx.globalAlpha = 0.22; ctx.fill(); ctx.globalAlpha = 1; }
        shape(tool.risk, q.x, q.y, size);
        ctx.fillStyle = busy ? C.accent : C.surface; ctx.fill();
        ctx.lineWidth = tool.risk === "irreversible" ? 2.5 : 1.5;
        ctx.strokeStyle = tool.risk === "irreversible" ? C.critical : tool.risk === "write" ? C.serious : C.axis; ctx.stroke();
        if (born > 0.9 && mine.length) label(tool.name, q.x, q.y + size + 4, busy ? C.ink : C.ink2, busy);
      } });
      scene.hits.push({ x: q.x, y: q.y, r: size + 6, title: tool.name, body: tool.risk + " tool of " + r.agent });
    });

    // actions: one mark per call the model has asked for
    r.queue.forEach((q, j) => {
      const target = spots[q.alias || q.tool] || spots[q.tool];
      if (!target) return;
      const o = target.from || a;
      const since = now - q.t, along = (p) => ({ x: o.x + (target.x - o.x) * p, y: o.y + (target.y - o.y) * p });
      let p = 0.2, fill = C.surface, stroke = C.accent, glyph = "", dash = true, fade = 1, size = 4.5;
      if (q.state === "queued") p = 0.2 + j * 0.05;
      else if (q.state === "approval") { p = 0.5; fill = C.serious; stroke = C.serious; glyph = "?"; dash = false; size = 6.5; }
      else if (q.state === "approved") { p = 0.5 + 0.08 * ease(since / 0.3); fill = C.accent; dash = false; }
      else if (q.state === "running") { p = 0.5 + 0.5 * ease(since / 0.5); fill = C.accent; dash = false; size = 5.5; }
      else if (q.state === "done") { p = 1 - ease(since / 0.6); fill = C.good; stroke = C.good; glyph = "\u2713"; dash = false; fade = running ? Math.max(0, 1 - (since - 0.6) / 1.2) : 0; }
      else { p = 0.5 - 0.28 * ease(since / 0.5); fill = C.critical; stroke = C.critical; glyph = "\u2715"; dash = false; size = 6.5; }
      if (fade <= 0) return;
      const at2 = along(p);
      draws.push({ z: -90, f: () => {
        ctx.globalAlpha = fade;
        ctx.strokeStyle = C.accent; ctx.lineWidth = dash ? 1.25 : 2; ctx.setLineDash(dash ? [3, 4] : []);
        ctx.beginPath(); ctx.moveTo(o.x, o.y); ctx.lineTo(target.x, target.y); ctx.stroke(); ctx.setLineDash([]);
        if (q.state === "approval") {              // a gate across the link, closed
          const dx = target.x - o.x, dy = target.y - o.y, len = Math.hypot(dx, dy) || 1, nx = -dy / len * 9, ny = dx / len * 9;
          const g = along(0.6), pulse = REDUCED || window.SARATHI_FREEZE ? 1 : 0.55 + 0.45 * Math.abs(Math.sin(now * 3));
          ctx.globalAlpha = pulse; ctx.strokeStyle = C.serious; ctx.lineWidth = 3;
          for (const off of [-3, 3]) {
            ctx.beginPath(); ctx.moveTo(g.x + nx + dx / len * off, g.y + ny + dy / len * off);
            ctx.lineTo(g.x - nx + dx / len * off, g.y - ny + dy / len * off); ctx.stroke();
          }
          ctx.globalAlpha = fade;
        }
        ctx.beginPath(); ctx.arc(at2.x, at2.y, size, 0, Math.PI * 2);
        ctx.fillStyle = fill; ctx.fill(); ctx.lineWidth = 1.5; ctx.strokeStyle = stroke;
        if (dash) ctx.setLineDash([2, 2]);
        ctx.stroke(); ctx.setLineDash([]);
        if (glyph) {
          ctx.font = "700 9px system-ui, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
          ctx.fillStyle = fill === C.serious ? "#0b0b0b" : "#ffffff"; ctx.fillText(glyph, at2.x, at2.y + 0.5);
        }
        ctx.globalAlpha = 1;
      } });
    });

    // the agent itself
    const o = outcome(r);
    draws.push({ z: a.z - 0.01, f: () => {
      if (sel) { ctx.beginPath(); ctx.arc(a.x, a.y, radius + 5, 0, Math.PI * 2); ctx.strokeStyle = C.accent; ctx.lineWidth = 2; ctx.stroke(); }
      if (running && !REDUCED && !window.SARATHI_FREEZE) {
        const beat = (now * 0.9) % 1;
        ctx.beginPath(); ctx.arc(a.x, a.y, radius + 4 + beat * 12, 0, Math.PI * 2);
        ctx.strokeStyle = C.accent; ctx.globalAlpha = 0.5 * (1 - beat); ctx.lineWidth = 2; ctx.stroke(); ctx.globalAlpha = 1;
      }
      const grad = ctx.createRadialGradient(a.x - radius * 0.35, a.y - radius * 0.4, radius * 0.15, a.x, a.y, radius);
      grad.addColorStop(0, C.hi); grad.addColorStop(1, C.accent);
      ctx.globalAlpha = running ? 1 : 0.6;
      ctx.beginPath(); ctx.arc(a.x, a.y, radius, 0, Math.PI * 2); ctx.fillStyle = grad; ctx.fill();
      ctx.globalAlpha = 1;
      if (!running) {                               // how it ended: a badge with a glyph
        const color = o.kind === "good" ? C.good : o.kind === "warn" ? C.warning : C.critical;
        const bx = a.x + radius * 0.72, by = a.y - radius * 0.72;
        ctx.beginPath(); ctx.arc(bx, by, 8, 0, Math.PI * 2); ctx.fillStyle = color; ctx.fill();
        ctx.lineWidth = 2; ctx.strokeStyle = C.surface; ctx.stroke();
        ctx.font = "700 10px system-ui, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillStyle = o.kind === "warn" ? "#0b0b0b" : "#ffffff"; ctx.fillText(GLYPH[o.kind], bx, by + 0.5);
      }
      if (born > 0.6) {
        label(r.agent, a.x, a.y + radius + 6, C.ink, sel);
        if (sel) label(short(r.task, 34), a.x, a.y + radius + 21, C.ink2, false);
      }
    } });
    scene.hits.push({ x: a.x, y: a.y, r: radius + 4, id: r.id, title: r.agent + ": " + o.big, body: short(r.task, 80) });
  });

  // the harness
  const core = P(CORE);
  draws.push({ z: 0, f: () => {
    ctx.strokeStyle = C.accent; ctx.lineWidth = 2; ring(0.42, 0); ctx.stroke();
    ctx.lineWidth = 1.25; ring(0.24, 0); ctx.stroke();
    ctx.beginPath(); ctx.arc(core.x, core.y, 3, 0, Math.PI * 2); ctx.fillStyle = C.accent; ctx.fill();
    label("Harness", core.x, core.y + 0.34 * core.k, C.ink2, false);
  } });

  draws.sort((m, k) => k.z - m.z).forEach((d) => d.f());
  labels.forEach((l) => write(...l));

  const moving = shown.some((r) => r.status === "running" || now - (r.tEnd || 0) < 2.5);
  if (!window.SARATHI_FREEZE && !scene.drag && (moving || !REDUCED)) {
    if (!REDUCED) scene.yaw += 0.0016;
    if (moving || !REDUCED) drawSoon();
  }
}

(function wireScene() {
  const canvas = document.getElementById("scene"), tip = document.getElementById("tip");
  palette();
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { palette(); drawSoon(); });
  window.addEventListener("resize", drawSoon);
  const hit = (ev) => {
    const box = canvas.getBoundingClientRect(), x = ev.clientX - box.left, y = ev.clientY - box.top;
    return scene.hits.slice().reverse().find((s) => Math.hypot(s.x - x, s.y - y) <= s.r);
  };
  canvas.addEventListener("pointerdown", (ev) => { scene.drag = { x: ev.clientX, yaw: scene.yaw, moved: false }; canvas.setPointerCapture(ev.pointerId); });
  canvas.addEventListener("pointermove", (ev) => {
    if (scene.drag) {
      const dx = ev.clientX - scene.drag.x;
      if (Math.abs(dx) > 3) scene.drag.moved = true;
      scene.yaw = scene.drag.yaw + dx * 0.008; tip.hidden = true; drawSoon(); return;
    }
    const s = hit(ev);
    if (!s) { tip.hidden = true; return; }
    tip.replaceChildren(h("b", {}, s.title), h("span", {}, s.body));
    tip.hidden = false;
    tip.style.left = Math.min(ev.clientX + 14, window.innerWidth - 320) + "px";
    tip.style.top = ev.clientY + 14 + "px";
  });
  canvas.addEventListener("pointerup", (ev) => {
    const was = scene.drag; scene.drag = null;
    if (was && !was.moved) { const s = hit(ev); if (s && s.id) { selected = s.id; follow = s.id === order[order.length - 1]; stick = true; render(); } }
    drawSoon();
  });
  canvas.addEventListener("pointerleave", () => { tip.hidden = true; });
  canvas.addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowLeft") { scene.yaw -= 0.15; drawSoon(); }
    if (ev.key === "ArrowRight") { scene.yaw += 0.15; drawSoon(); }
  });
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
        if (res.ok) { task.value = ""; follow = true; }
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
