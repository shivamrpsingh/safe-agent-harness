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
  --good-text: #006c10;
}
@media (prefers-color-scheme: dark) {
  :root {
    color-scheme: dark;
    --page: #0b0b0b; --surface: #191919; --ink: #efefef; --ink-2: #9c9c9c;
    --hairline: rgba(255,255,255,0.10); --grid: #303030; --axis: #474747;
    --accent: #338ced; --accent-wash: #14253a; --track: #0e3d7e;
    --good-text: #53c556;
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

@media (max-width: 900px) {
  .pipe { grid-template-columns: repeat(2, 1fr); gap: 12px; }
  .stage::after { display: none; }
  .cols { grid-template-columns: 1fr; }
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
  <div class="runs" id="runs" aria-label="Runs"></div>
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
};
const GLYPH = { good: "\u2713", bad: "\u2715", warn: "!", wait: "\u2026", info: "\u00b7" };
const LABEL = { good: "OK", bad: "Blocked or failed", warn: "Warning", wait: "Waiting", info: "Step" };

const runs = new Map();
let order = [], selected = null, follow = true, queued = false;
let stick = true, storyTop = 0;      // keep the newest step in view unless the reader scrolled up

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "onclick") el.addEventListener("click", v);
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
              status: "running", stop: "", reason: "", unresolved: [], risks: {} };
  runs.set(id, r); order.push(id);
  return r;
}
function row(r, e, kind, text, detail, mono, chip) {
  r.rows.push({ kind, text, detail: detail || "", mono: !!mono, chip: chip || "",
                t: Math.max(0, (e.ts || r.t0) - r.t0) });
}
function at(r, stage, note) { r.stage = stage; r.note = note || ""; }

function reduce(r, e) {
  const t = e.tool || "";
  switch (e.event) {
    case "run_start":
    case "run_resumed":
      r.task = e.task || r.task; r.limits = e; r.status = "running";
      if (e.tools) { r.tools = e.tools; for (const x of e.tools) r.risks[x.name] = x.risk; }
      if (e.event === "run_resumed") {
        r.steps = e.steps || r.steps;
        row(r, e, "info", "Resumed from a checkpoint",
            e.in_flight ? "A step was in flight when the run stopped. It is finished first." : "");
      } else row(r, e, "info", "Task received", r.task);
      at(r, "model", "Thinking"); break;
    case "model_step":
      r.steps = e.step; r.tokens = e.tokens; r.dollars = e.dollars; r.seconds = e.seconds;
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
    case "args_rejected":
      row(r, e, "bad", "Blocked: " + t + " was called with invalid arguments", "The tool did not run.");
      at(r, "gate", "Blocked bad arguments"); break;
    case "idempotency_rejected":
      row(r, e, "bad", e.reason === "missing" ? "Blocked: " + t + " needs an idempotency key"
          : "Blocked: " + t + " already ran with this key", "The tool did not run.");
      at(r, "gate", "Blocked"); break;
    case "approval_requested":
      row(r, e, "wait", t + " cannot be undone, so it needs approval", e.undo ? "Undo: " + e.undo : "", false, "irreversible");
      at(r, "gate", "Waiting for approval"); break;
    case "approval_granted":
      row(r, e, "good", "Approved: " + t); at(r, "gate", "Approved"); break;
    case "approval_denied":
      row(r, e, "bad", "Not approved: " + t, "The tool did not run."); at(r, "gate", "Not approved"); break;
    case "approver_error":
      row(r, e, "bad", "The approver failed, so the answer is no", e.error); break;
    case "tool_submitted":
      row(r, e, "info", "Recorded as submitted before running",
          "Key " + e.key + ". If the run dies now, " + t + " is checked, not sent again."); break;
    case "tool_call":
      row(r, e, "info", "Running " + t, short(e.args || {}, 220), true, e.risk);
      at(r, "tool", "Running " + t); break;
    case "tool_result":
      if (e.status === "environment_failure")
        row(r, e, "warn", "Environment problem in " + t + ", not a real failure", short(e.result || "", 260), true);
      else if (e.status === "failed")
        row(r, e, "bad", t + " reported a failure", short(e.result || "", 260), true);
      else row(r, e, "good", t + " finished" + (e.resource_id ? " (" + e.resource_id + ")" : ""), short(e.result || "", 260), true);
      at(r, "model", "Thinking"); break;
    case "tool_fallback":
      row(r, e, "warn", e.frm + " failed. Using " + e.to + " instead."); break;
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
          "It was not sent again. A person needs to check. Key " + e.key + "."); break;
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
  if (r.status === "ok") return { kind: "good", big: "Completed", why: "The model returned an answer and every check passed." };
  return { kind: "bad", big: STOPS[r.stop] || "Stopped", why: r.reason };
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
  const bar = document.getElementById("runs");
  bar.replaceChildren(...order.slice(-12).reverse().map((id) => {
    const r = runs.get(id), o = outcome(r);
    return h("button", { class: "run", "aria-pressed": String(id === selected),
                         title: r.task, onclick: () => { selected = id; follow = id === order[order.length - 1]; stick = true; render(); } },
             o.big + ": " + short(r.task || id, 44));
  }));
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

  const L = r.limits || {};
  const rail = h("div", { class: "rail" },
    h("div", { class: "card" }, h("h2", {}, "Outcome"),
      h("div", { class: "outcome" }, icon(o.kind), h("div", {}, h("div", { class: "big" }, o.big),
        o.why ? h("div", { class: "why" }, o.why) : null)),
      r.unresolved.length ? h("div", {}, h("div", { class: "why", style: "margin-top:12px" }, "Not resolved:"),
        h("ul", { class: "plain" }, r.unresolved.map((u) => h("li", {}, u)))) : null),
    h("div", { class: "card" }, h("h2", {}, "Budget used"),
      meter("Steps", r.steps, L.max_steps, (v) => String(v)),
      meter("Tokens", r.tokens, L.max_tokens, (v) => Number(v).toLocaleString()),
      meter("Cost", r.dollars, L.max_dollars, money),
      meter("Time", r.seconds, L.max_seconds, (v) => Number(v).toFixed(1) + "s")),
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
  story.addEventListener("scroll", () => {
    storyTop = story.scrollTop;
    stick = story.scrollHeight - story.scrollTop - story.clientHeight < 40;
  });
}

function onEvent(e) {
  if (!e || !e.trace_id) return;
  const r = runs.get(e.trace_id) || newRun(e.trace_id, e);
  r.events.push(e);
  reduce(r, e);
  if (follow || selected === null) selected = order[order.length - 1];
  if (!queued) { queued = true; requestAnimationFrame(render); }
}

let lastId = -1;
function connect() {
  const es = new EventSource("events");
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
