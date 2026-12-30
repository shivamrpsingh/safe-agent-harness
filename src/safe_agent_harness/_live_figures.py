"""The figures of the live view: a beehive, a base and a universe, served as `/figures.js`.

They draw one task and everyone at work on it, from the runs the page already holds. The script
runs in the page's scope after `/scene.js` and adds itself to that card; the wheel of the scene
is the fourth picture. The markup and the texts that explain a figure are fixed; event text is
only ever written as text or drawn on the canvas.
"""

FIGURES = r"""
"use strict";
document.head.append(h("style", {}, `#figBox { display: none; }
.figs #figBox { display: block; } .figs #scene, .figs .hint, .figs #zoomOut, .figs #zoomIn, .figs #viewReset, .figs .legendbox, .figs:not(.picked) #trace, .figs:not(.picked) #traceRow { display: none; }
.figs .scenesplit { grid-template-columns: minmax(0, 1fr); } .figs .scenesplit #trace { border-left: 0; border-top: 1px solid var(--hairline); margin-top: 8px; padding: 10px 0 0; } .figs .scenesplit #traceFlow { flex-direction: row; }
#figNames { display: inline-flex; gap: 4px; } #figNames .btn { padding: 4px 12px; font-size: 13px; } #figNames .btn[aria-pressed="true"] { background: var(--accent); border-color: var(--accent); color: var(--surface); font-weight: 600; }
#figBox { --f-surface: #fff; --f-ink: #17202c; --f-soft: #5a6675; --f-line: #d9e0e9; --f-accent: #1f6feb; --f-good: #15803d; --f-bad: #c62828; --f-wait: #ffb300; --f-honey: #f2a516; --f-honey2: #ffd268; --f-ground: #e9eef5; --f-wall: #c7d2e0; --f-cell: #fff; --f-sky: #dcecfb; --f-meadow: #dcebd6; }
@media (prefers-color-scheme: dark) { #figBox { --f-surface: #171d26; --f-ink: #eaf0f7; --f-soft: #9aa7b7; --f-line: #2c3644; --f-accent: #6aa5ff; --f-good: #2f9e5b; --f-bad: #e0564c; --f-honey: #e79a12; --f-honey2: #ffc95a; --f-ground: #202936; --f-wall: #33404f; --f-cell: #1b232e; --f-sky: #16233a; --f-meadow: #1d3027; } }
#figTop { display: flex; flex-wrap: wrap; gap: 8px 16px; align-items: flex-start; margin: 10px 0 8px; } #figTop > div:first-child { flex: 1 1 420px; min-width: 0; } #figWho { color: var(--ink-2); font-size: 13px; } #figTask { font-size: 17px; line-height: 1.35; font-weight: 600; max-width: 80ch; overflow-wrap: anywhere; }
#figTools { display: flex; flex-wrap: wrap; gap: 6px; } #figTools select { font: inherit; font-size: 13px; color: var(--ink); background: var(--surface); border: 1px solid var(--axis); border-radius: 6px; padding: 4px 8px; max-width: 280px; }
#figSteps { list-style: none; display: flex; flex-wrap: wrap; gap: 6px 20px; margin: 8px 0 0; padding: 0; font-size: 14px; } #figSteps li { color: var(--ink-2); padding-bottom: 3px; border-bottom: 3px solid var(--grid); } #figSteps .now { color: var(--ink); font-weight: 600; border-color: var(--accent); } #figSteps .did { color: var(--ink); border-color: var(--good); }
#figWants { background: #ffb300; color: #241a02; font-weight: 600; border-radius: 8px; padding: 8px 12px; margin: 8px 0; }
#figScroll { overflow-x: auto; border-radius: 10px; } #fig { display: block; width: 100%; min-width: 820px; height: auto; aspect-ratio: 2; } #fig.over { cursor: pointer; }
#figSay { font-size: 16px; margin: 10px 0 8px; min-height: 1.5em; overflow-wrap: anywhere; } #figParts { display: flex; flex-wrap: wrap; gap: 6px; font-size: 13px; align-items: center; } #figParts button { font: inherit; color: var(--ink); background: none; border: 1px solid var(--hairline); border-radius: 14px; padding: 3px 11px; cursor: pointer; text-align: left; } #figParts button:hover { border-color: var(--accent); }
#figParts i { font-style: normal; font-weight: 700; margin-right: 6px; color: var(--accent); } #figParts i.good { color: var(--good-text); } #figParts i.bad { color: var(--critical); } #figParts .wait { background: var(--f-wait); color: #241a02; } #figParts .wait i { color: inherit; } #figParts .over { color: var(--ink-2); } #figParts small { color: var(--ink-2); margin-left: 7px; } #figParts .wait small { color: inherit; }
#figBox details { margin: 10px 0 2px; font-size: 13px; color: var(--ink-2); max-width: 100ch; } #figBox summary { cursor: pointer; }`));
{
  const card = document.getElementById("sceneCard"), split = card.querySelector(".scenesplit"), title = card.querySelector(".scenehead h2");
  const names1 = h("span", { id: "figNames", role: "group", "aria-label": "How to picture the work" });
  const btn = (id, text) => h("button", { class: "btn", id, type: "button" }, text);
  const top = h("div", { id: "figBox" },
    h("div", { id: "figTop" }, h("div", {}, h("span", { id: "figWho" }), h("div", { id: "figTask" }), h("ol", { id: "figSteps", "aria-label": "How far the task has got" })),
      h("div", { id: "figTools" }, h("select", { id: "figPick", "aria-label": "Which task to show" }), btn("figReplay", "Replay this task"), btn("figSound", "Sound off"))),
    h("div", { id: "figScroll" }, h("canvas", { id: "fig", role: "img", "aria-label": "Agents at work on the task. The sentence and the buttons under the picture say the same in words." })),
    h("p", { id: "figSay" }), h("div", { id: "figParts", role: "group", "aria-label": "The agents on this task. Choose one to see its steps." }),
    h("details", {}, h("summary", {}, "How to read the picture"), h("p", { id: "figKey" })));
  if (title) title.after(names1); if (split) split.before(h("div", { id: "figWants", role: "status", hidden: "" }), top);
}
(() => {
// One task and everyone who works on it, folded from the page's own events. The three figures draw this and nothing else.
const LOOK = /^(Read|Grep|Glob|LS|NotebookRead)$|^(read|get|list|search|find|open|look|view|show|grep)(_|$)/, CHANGE = /^(Edit|Write|MultiEdit|NotebookEdit)$|^(edit|write|patch|apply|create|update|save)(_|$)/;
const WEB = /^(WebFetch|WebSearch)$|claude-in-chrome|browser|^(fetch|web|http)(_|$)/, TEAM = /^(Agent|Task|SendMessage|SubagentHandback)$|^(ask|delegate|hand_?off|transfer)_/, ASKS = /^(AskUserQuestion|ExitPlanMode|ask_(user|human|person))$/;
const CHECK = /(^|[^a-z])(tests?|pytest|lint|typecheck|build|verify)([^a-z]|$)/i;
const cut = (s, n) => (s = String(s || "").trim()).length > n ? s.slice(0, n - 1).trimEnd() + "\u2026" : s;
const fileOf = (p) => { const x = String(p).split("/").filter(Boolean); return { folder: x.length > 1 ? x[x.length - 2] : "top folder", name: x[x.length - 1] || "file" }; };
const hostOf = (u) => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return "web"; } };

function newWorld(files) {
  const w = { agents: new Map(), files: new Map(), runs: [], sites: new Map(), task: "", said: "", answer: "", over: false, wants: 0, seen: { asked: 0, look: 0, change: 0, check: 0, answer: 0 }, now: "asked", n: 0, step: 0 };
  for (const f of files || []) addFile(w, f);
  return w;
}
function addFile(w, path) {
  const { folder, name } = fileOf(path), key = folder + "/" + name;
  if (!w.files.has(key)) w.files.set(key, { key, folder, name, read: 0, changed: 0, checked: false, since: 0, level: 0 });
  return w.files.get(key);
}
// Folds one event. `at` is the picture's own clock, in seconds.
function fold(w, e, at) {
  const a = w.agents.get(e.trace_id);
  if (e.event === "run_start") {
    if (a) return;
    const lead = !w.agents.size;
    if (lead) { w.task = e.task; w.seen.asked = 1; w.now = "asked"; w.said = "The task has arrived."; }
    w.agents.set(e.trace_id, { id: e.trace_id, name: cut(e.agent || "agent", 28), lead, parent: e.parent, task: e.task, model: "", context: 0, tokens: 0, kind: "think", target: "", doing: lead ? "reading the task" : "reading its part",
      at, start: at, steps: 0, open: [], touched: new Map(), over: false, ok: true, i: w.n++ });
    if (!lead) w.said = nameOf(w.agents.get(e.parent)) + " handed \u201c" + e.agent + "\u201d to a new agent.";
    return;
  }
  if (!a) return;
  w.step++;
  const wrote = (f) => { f.changed++; f.checked = false; f.since = w.step; a.touched.set(f.key, "changed"); };
  // A check that passed speaks for the files as they were when it began; one that failed takes every tick away.
  const checked = (ok, from) => { for (const f of w.files.values()) if (!ok) f.checked = false; else if (f.changed && f.since < from) f.checked = true; };
  const go = (kind, target, doing) => { a.kind = kind; a.target = target; a.doing = doing; a.at = at; };
  const tell = () => { w.said = nameOf(a) + " is " + a.doing + (/[.\u2026]$/.test(a.doing) ? "" : "."); };
  if (e.event === "model_step") { a.model = e.model || a.model; a.context = e.context || a.context; a.tokens = e.tokens || a.tokens; a.steps++; if (a.kind !== "think" && !a.open.length) go("think", a.target, "thinking"); }
  else if (e.event === "run_resumed") { a.over = w.over = false; go("think", "", "back at work"); }
  else if (e.event === "approval_requested" || e.event === "decision_requested") { a.held = e.tool || "a decision"; go("wait", "", "waiting for you: " + cut(a.held, 24)); tell(); }
  else if (/^(approval_(granted|denied)|decision_made)$/.test(e.event)) { a.held = ""; if (a.kind === "wait") go("think", "", e.event === "approval_denied" ? "told no" : "thinking"); }
  else if (e.event === "verification_passed" || e.event === "verification_failed") {
    const ok = e.event === "verification_passed"; w.runs.push({ id: ++w.n, what: "Check of the answer", check: true, state: ok ? "ok" : "bad", at, by: a.id }); w.now = "check"; w.seen.check++;
    checked(ok, w.step);
    w.said = "The check of the answer " + (ok ? "passed." : "failed.");
  }
  else if (e.event === "tool_call") {
    const x = e.args || {}, t = String(e.tool), path = x.file_path || x.notebook_path || x.path || x.file, wait = (on) => a.open.push({ tool: t, on, at, id: e.call_id });
    if (ASKS.test(t)) { wait(null); go("wait", "", t === "ExitPlanMode" ? "waiting for you: approve the plan" : "asking you a question"); }
    else if (TEAM.test(t)) { wait(null); go("team", "", t === "SubagentHandback" ? "reporting back" : t === "SendMessage" ? "messaging an agent" : "handing out work"); }
    else if (WEB.test(t)) { const host = x.url ? hostOf(x.url) : /search/i.test(t) ? "web search" : "browser", s = w.sites.get(host) || { host, n: 0 }; s.n++; w.sites.delete(host); w.sites.set(host, s); wait(null); go("web", host, x.query ? "searching the web for " + cut(x.query, 24) : "reading " + host); w.now = "look"; w.seen.look++; }
    else if (CHANGE.test(t) && path) { const f = addFile(w, path); wait(f); go("change", f.key, "changing " + f.name); w.now = "change"; w.seen.change++; }
    else if (LOOK.test(t) || (e.risk === "read" && !CHECK.test(t))) {
      if (path && /\.\w+$/.test(path)) { const f = addFile(w, path); f.read++; wait(f); if (!a.touched.has(f.key)) a.touched.set(f.key, "read"); go("look", f.key, "reading " + f.name); }
      else { wait(null); go("look", "", x.pattern || x.query ? "searching for " + cut(x.pattern || x.query, 26) : "looking with " + cut(t, 26)); }
      w.now = "look"; w.seen.look++;
    } else {
      const what = x.description || x.command || t.replace(/_/g, " ").replace(/([a-z])([A-Z])/g, "$1 $2"), told = "check" in e, check = told ? e.check : CHECK.test(t), r = { id: ++w.n, what: cut(what, 60), check, told, from: w.step, state: "run", at, by: a.id };
      w.runs.push(r); wait(r); go("run", "run" + r.id, "running: " + cut(what, 40)); if (check) { w.now = "check"; w.seen.check++; }
    }
    tell();
  } else if (e.event === "tool_result" || e.event === "tool_failed") {
    // Several calls can be open: the one with the answer's id, or where there are no ids the oldest of that tool.
    // A check that says it failed has failed, however its command ended. A call its surroundings broke has neither passed nor failed.
    const i = a.open.findIndex((x) => e.call_id && x.id ? x.id === e.call_id : !e.tool || x.tool === e.tool), broke = e.status === "environment_failure", o = i < 0 ? null : a.open.splice(i, 1)[0].on, ok = e.event === "tool_result" && (!e.status || e.status === "ok") && e.check !== "failed";
    a.ok = ok;
    for (const name of e.files || []) { wrote(addFile(w, name)); w.seen.change++; }
    if (o && o.state) {
      const unsure = broke || (ok && o.check && o.told && e.check !== "passed");      // a check that ended and did not say how it went is not one that passed
      o.state = unsure ? "left" : ok ? "ok" : "bad"; w.said = nameOf(a) + (unsure ? " ran, with no result shown: " : ok ? " finished: " : " got a failure from: ") + o.what + ".";
      if (o.check && !unsure) checked(ok, o.from);
    } else if (o && ok && CHANGE.test(e.tool)) { wrote(o); w.said = nameOf(a) + " changed " + o.name + "."; }
    if (a.held === e.tool) a.held = "";
    if (a.kind === "wait" && !a.held && !a.open.some((x) => ASKS.test(x.tool))) go("think", "", "thinking");
  } else if (e.event === "run_end") {
    a.over = true; for (const x of a.open) if (x.on.state === "run") x.on.state = "left"; a.open = []; a.ok = e.status === "ok"; go("done", "", a.ok ? "finished" : "stopped");
    w.said = a.lead ? (a.ok ? "The task is finished." : "The task stopped before it was done.") : nameOf(a) + (a.ok ? " finished its part." : " stopped before it was done.");
    if (a.lead) w.answer = e.answer || "";
  }
  const lead = w.agents.values().next().value, helpers = [...w.agents.values()].filter((x) => !x.lead && !x.over).length;
  w.over = lead.over && !helpers; w.helpers = helpers; w.wants = [...w.agents.values()].filter((x) => x.kind === "wait" && !x.over).length;
  if (w.over) { w.now = "answer"; w.seen.answer = 1; } else if (lead.over) lead.doing = "waiting for " + helpers + (helpers === 1 ? " helper" : " helpers");
}
const nameOf = (a) => a ? a.name : "Someone";
// Who is in the picture: the lead, those at work, then those who finished last. Eight, plus the lead.
const cast = (w) => [...w.agents.values()].sort((p, q) => q.lead - p.lead || p.over - q.over || q.at - p.at).slice(0, 9).sort((p, q) => p.i - q.i);


// ---------------------------------------------------------------- drawing help
const W = 1200, H = 600, SHORT = { think: "thinking" };
let g, T = 0, world = newWorld(), col = {}, names = [], taken = [], quiet = [];
const MODELS = ["#7c5cff", "#0f9d8a", "#e0559a", "#3b82f6", "#b26a1f"], hue = new Map();
const modelHue = (m) => { if (!m) return col.soft; if (!hue.has(m)) hue.set(m, MODELS[hue.size % MODELS.length]); return hue.get(m); };
const ease = (u) => u < .5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2, clamp = (x, a, b) => Math.max(a, Math.min(b, x)), mix = (a, b, u) => a + (b - a) * u;
const ball = (x, y, r, fill, line, lw) => { g.beginPath(); g.arc(x, y, Math.max(0, r), 0, 7); if (fill) { g.fillStyle = fill; g.fill(); } if (line) { g.strokeStyle = line; g.lineWidth = lw || 1.5; g.stroke(); } };
const box = (x, y, w, h, r, fill, line, lw) => { g.beginPath(); g.roundRect(x, y, w, h, r); if (fill) { g.fillStyle = fill; g.fill(); } if (line) { g.strokeStyle = line; g.lineWidth = lw || 1.5; g.stroke(); } };
const text = (s, x, y, size, color, bold, align) => { g.font = (bold ? "600 " : "") + size + "px system-ui, sans-serif"; g.textAlign = align || "center"; g.textBaseline = "middle"; g.fillStyle = color; g.fillText(s, x, y); };
const tick = (x, y, r, color) => { g.beginPath(); g.moveTo(x - r * .5, y); g.lineTo(x - r * .1, y + r * .4); g.lineTo(x + r * .55, y - r * .4); g.strokeStyle = color; g.lineWidth = Math.max(1.6, r * .24); g.lineCap = g.lineJoin = "round"; g.stroke(); };
const cross = (x, y, r, color) => { g.beginPath(); g.moveTo(x - r * .4, y - r * .4); g.lineTo(x + r * .4, y + r * .4); g.moveTo(x + r * .4, y - r * .4); g.lineTo(x - r * .4, y + r * .4); g.strokeStyle = color; g.lineWidth = Math.max(1.6, r * .24); g.lineCap = "round"; g.stroke(); };
// A call that has been open for long says for how long: it may be slow, or its own window may be asking you something.
const since = (a) => { const o = a.open[a.open.length - 1], s = o && playing === null ? T - o.at : 0; return s < 20 ? "" : ", " + (s < 90 ? Math.round(s) + " s" : Math.round(s / 60) + " min"); };
const bang = (x, y, t) => { const r = still ? 12 : 12 + Math.sin(t * 5) * 1.5; ball(x, y, r, col.wait, "#fff", 2); text("!", x, y + .5, 15, "#241a02", true); };
// Two lists in the empty corners, for the figures that do not name files and commands themselves.
function boards(w, paper, ink, soft) {
  const list = (title, rows, x) => {
    if (!rows.length) return;
    const h = 28 + rows.length * 19, y = H - h - 10; g.globalAlpha = .9; box(x, y, 232, h, 9, paper, col.wall, 1); g.globalAlpha = 1; text(title, x + 12, y + 15, 12.5, soft, true, "left"); taken.push([x, y, 232, h]);
    rows.forEach(([s, state], i) => { const ry = y + 34 + i * 19, c = { ok: col.good, bad: col.bad, run: col.honey, left: col.wall, plain: col.honey }[state]; ball(x + 18, ry, 6, c); if (state === "ok") tick(x + 18, ry, 6, "#fff"); if (state === "bad") cross(x + 18, ry, 6, "#fff"); if (state === "left") text("?", x + 18, ry, 10, ink, true); text(cut(s, 30), x + 31, ry, 12.5, ink, false, "left"); });
  };
  list("Files changed", [...w.files.values()].filter((f) => f.changed).slice(-5).map((f) => [f.name, f.checked ? "ok" : "plain"]), 10);
  list("Commands", w.runs.slice(-5).map((r) => [r.what, r.state]), W - 242);
}
// Names are written last, the lead and those at work first. A name never covers an agent or another name, and covers what is in
// `quiet` (a file's own name) only when nothing else is free. One that has to stand further off gets a line to its agent.
const tag = (a, places, body) => { names.push({ a, places }); taken.push(body); };
const FAR = [[0, -96], [130, -62], [-130, -62], [150, 34], [-150, 34], [0, 74], [190, -112], [-190, -112], [170, 92], [-170, 92]];
function writeNames(ink, soft, paper) {
  const used = taken, hush = quiet; taken = []; quiet = [];
  const hits = (list, x, y, w, h) => list.some((u) => x < u[0] + u[2] && x + w > u[0] && y < u[1] + u[3] && y + h > u[1]);
  for (const { a, places } of names.sort((p, q) => p.a.over - q.a.over || q.a.lead - p.a.lead || p.a.i - q.a.i)) {
    const two = a.over && !(a.lead && world.helpers) ? "" : cut(a.doing + since(a), 40); g.font = "600 14px system-ui, sans-serif"; const w1 = g.measureText(a.name).width; g.font = "12.5px system-ui, sans-serif";
    const w = Math.max(w1, two ? g.measureText(two).width : 0) + 14, h = two ? 36 : 21, ax = a.pos.x, ay = a.pos.y;
    const spots = [...places.map((p) => [p[0], p[1], 0]), ...(a.over && !a.lead ? [] : FAR).map(([dx, dy]) => [ax + dx, ay + dy, 1])].map(([px, py, far]) => [clamp(px - w / 2, 4, W - w - 4), clamp(py, 4, H - h - 4), far]).filter(([x, y]) => !hits(used, x, y, w, h));
    const spot = spots.find(([x, y]) => !hits(hush, x, y, w, h)) || spots[0]; if (!spot) continue;
    const [x, y, far] = spot; used.push([x, y, w, h]);
    if (far) { g.beginPath(); g.moveTo(ax, ay); g.lineTo(clamp(ax, x + 8, x + w - 8), clamp(ay, y, y + h)); g.strokeStyle = soft; g.lineWidth = 1.2; g.globalAlpha = .7; g.stroke(); }
    g.globalAlpha = a.over ? .72 : .94; box(x, y, w, h, 7, paper, a.kind === "wait" && !a.over ? col.wait : null, 2); g.globalAlpha = a.over && !a.lead ? .75 : 1;
    text(a.name, x + w / 2, y + 11, 14, ink, true); if (two) text(two, x + w / 2, y + 27, 12.5, soft); g.globalAlpha = 1;
  }
  names = [];
}
// Someone who moves: goes to `to` along `via` when the key changes, and says how far it has got.
function mover(store, a, key, to, via, speed) {
  let m = store.get(a.id);
  if (!m) store.set(a.id, m = { x: to.x, y: to.y, key, path: null, dir: 1 });
  if (m.key !== key) { m.key = key; const pts = [{ x: m.x, y: m.y }, ...(via || []), to]; let len = 0; for (let i = 1; i < pts.length; i++) len += Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y);
    m.path = still || len < 2 ? null : { pts, len, t0: T, dur: clamp(len / (speed || 330), .35, 1.9) }; if (!m.path) { m.x = to.x; m.y = to.y; } }
  if (m.path) {
    const u = clamp((T - m.path.t0) / m.path.dur, 0, 1); let d = ease(u) * m.path.len; const pts = m.path.pts; pts[pts.length - 1] = to;
    for (let i = 1; i < pts.length; i++) { const l = Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y); if (d <= l || i === pts.length - 1) { const k = l ? Math.min(1, d / l) : 1; const nx = mix(pts[i - 1].x, pts[i].x, k); if (Math.abs(nx - m.x) > .15) m.dir = nx > m.x ? 1 : -1; m.x = nx; m.y = mix(pts[i - 1].y, pts[i].y, k); break; } d -= l; }
    m.u = u; if (u >= 1) m.path = null;
  } else { m.x = to.x; m.y = to.y; m.u = 1; }
  return m;
}

// The codebase is the comb: a cell is a file. A bee is an agent. Honey is a change, a wax cap is a change that was checked.
const HIVE = (() => {
  const R = 52, S3 = Math.sqrt(3), at = new Map(), rows = 4;
  const hex = (x, y, r) => { g.beginPath(); for (let i = 0; i < 6; i++) g.lineTo(x + r * Math.cos(i * Math.PI / 3), y + r * Math.sin(i * Math.PI / 3)); g.closePath(); };
  const NEST = { x: 118, y: 190 };
  function comb(w) {                        // folders side by side, files down the columns
    const folders = new Map(); for (const f of w.files.values()) { if (!folders.has(f.folder)) folders.set(f.folder, []); folders.get(f.folder).push(f); }
    let list = [...folders].slice(-8), q0 = 0; const cells = new Map(), heads = [], cols = list.reduce((n, [, f]) => n + Math.ceil(Math.min(f.length, 12) / rows), 0);
    const k = Math.min(1, 7.6 / Math.max(cols, 1)), r = R * k, x0 = 575 - (cols - 1) * r * .75, y0 = 92;
    let gap = -(list.length - 1) * 11;                    // a little air between folders
    const put = (c, i) => ({ x: x0 + gap + c * r * 1.5, y: y0 + (i + (c % 2) / 2) * r * S3, r });
    for (const [name, files] of list) { const show = files.slice(-12), n = Math.ceil(show.length / rows), a = put(q0, 0), b = put(q0 + n - 1, 0); heads.push({ name, x: (a.x + b.x) / 2, y: y0 - r - 9 + (n === 1 ? (q0 % 2) * r * S3 / 2 : 0) });
      show.forEach((f, i) => { const c = q0 + Math.floor(i / rows), s = put(c, i % rows); cells.set(f.key, { ...s, f }); }); q0 += n; gap += 22; }
    return { cells, heads };
  }
  const flowers = (w) => [...w.sites.values()].slice(-4).map((s, i, l) => ({ ...s, x: 1010 + (i % 2) * 118, y: 318 + Math.floor(i / 2) * 118 - (l.length < 3 ? -60 : 0) }));
  const jars = (w) => w.runs.slice(-6).map((r, i, l) => ({ ...r, x: 330 + i * 104 + (6 - l.length) * 0, y: 520 }));
  function flower(f, t, busy) {
    g.strokeStyle = col.good; g.lineWidth = 3; g.beginPath(); g.moveTo(f.x, f.y + 8); g.quadraticCurveTo(f.x + 6, f.y + 32, f.x, f.y + 54); g.stroke();
    const sway = busy ? Math.sin(t * 5) * .12 : 0, c = ["#e86fa8", "#8f7bff", "#f0774b", "#39a7d6"][[...f.host].reduce((n, x) => n + x.charCodeAt(0), 0) % 4];
    for (let i = 0; i < 7; i++) { const a = i * Math.PI * 2 / 7 + sway; g.save(); g.translate(f.x + Math.cos(a) * 15, f.y + Math.sin(a) * 15); g.rotate(a); g.beginPath(); g.ellipse(0, 0, 12, 7.5, 0, 0, 7); g.fillStyle = c; g.globalAlpha = .9; g.fill(); g.restore(); }
    ball(f.x, f.y, 9.5, col.honey2, col.honey); text(cut(f.host, 17), f.x, f.y + 66, 12.5, col.soft);
  }
  function jar(j, t) {
    const w = 38, h = 44, x = j.x - w / 2, y = j.y - h / 2, full = j.state === "run" ? (still ? .5 : .5 + .34 * Math.sin(t * 2.4)) : 1, c = j.state === "bad" ? col.bad : j.state === "left" ? col.wall : col.honey;
    box(x, y, w, h, 8, col.cell, col.wall, 2); g.save(); g.beginPath(); g.roundRect(x + 2, y + 2, w - 4, h - 4, 6); g.clip(); g.globalAlpha = j.state === "run" ? .75 : .9; g.fillStyle = c; g.fillRect(x, y + h - h * full, w, h * full);
    if (j.state === "run" && !still) for (let i = 0; i < 3; i++) ball(x + 10 + i * 9, y + h - ((t * 22 + i * 14) % (h * full + 1)), 2.4, "#fff"); g.restore(); g.globalAlpha = 1; box(x + 3, y - 7, w - 6, 8, 3, col.wall);
    if (j.state === "ok") tick(j.x, j.y + 2, 11, "#fff"); if (j.state === "bad") cross(j.x, j.y + 2, 11, "#fff"); if (j.state === "left") text("?", j.x, j.y + 3, 20, col.ink, true);
    const words = j.what.split(" "); let a = ""; while (words.length && (a + words[0]).length < 15) a += words.shift() + " "; text(cut(a || j.what, 15), j.x, j.y + 36, 11.5, col.soft); if (words.length && a) text(cut(words.join(" "), 15), j.x, j.y + 50, 11.5, col.soft);
  }
  function bee(a, m, t) {
    const s = a.lead ? 1.6 : a.over && m.u >= 1 ? .62 : 1.25, fly = m.u < 1, work = !fly && !a.over && a.kind !== "think", y = m.y + (still || a.over ? 0 : Math.sin(t * (fly ? 9 : 3) + a.i) * (fly ? 3 : 2)), h = modelHue(a.model);
    g.save(); g.globalAlpha = .16; g.beginPath(); g.ellipse(m.x, m.y + 21 * s, 13 * s, 3.5 * s, 0, 0, 7); g.fillStyle = col.ink; g.fill(); g.globalAlpha = a.over && !a.lead ? .72 : 1;
    g.translate(m.x, y); g.scale(m.dir * s, s); g.rotate(fly ? -.16 : work && !still ? Math.sin(t * 13) * .07 + .2 : 0);
    const flap = a.over || still ? .85 : .5 + .5 * Math.abs(Math.sin(t * (fly ? 34 : 20) + a.i));
    for (const [x, r] of [[-5, -.5], [3, .1]]) { g.save(); g.translate(x, -9); g.rotate(r); g.beginPath(); g.ellipse(0, -9 * flap, 6.5, 12 * flap, 0, 0, 7); g.fillStyle = "rgba(190,220,255,.72)"; g.fill(); g.strokeStyle = "rgba(90,130,180,.65)"; g.lineWidth = 1; g.stroke(); g.restore(); }
    g.beginPath(); g.moveTo(-15, 0); g.lineTo(-22, 1); g.lineTo(-15, 4); g.fillStyle = "#2a2118"; g.fill();
    g.beginPath(); g.ellipse(-2, 1, 15, 10.5, 0, 0, 7); g.fillStyle = "#ffc437"; g.fill(); g.save(); g.clip(); g.fillStyle = "#2a2118"; g.fillRect(-11, -12, 4.5, 26); g.fillRect(-2.5, -12, 4.5, 26); g.restore(); g.strokeStyle = "#2a2118"; g.lineWidth = 1.2; g.beginPath(); g.ellipse(-2, 1, 15, 10.5, 0, 0, 7); g.stroke();
    ball(13, -1, 8, "#ffc437", "#2a2118", 1.2); box(5.5, 4.4, 9, 5, 2.5, h); ball(15.6, -2.4, 2, "#17120c"); ball(16.2, -3, .7, "#fff");
    g.strokeStyle = "#2a2118"; g.lineWidth = 1.3; g.beginPath(); g.moveTo(13, -8); g.quadraticCurveTo(15, -14, 19, -14); g.moveTo(10, -8); g.quadraticCurveTo(10, -14, 14, -16); g.stroke();
    if (a.lead) { g.beginPath(); g.moveTo(6, -8); g.lineTo(5, -17); g.lineTo(9, -12.5); g.lineTo(12, -18); g.lineTo(15, -12.5); g.lineTo(19, -17); g.lineTo(18, -8); g.closePath(); g.fillStyle = col.honey2; g.fill(); g.strokeStyle = col.honey; g.stroke(); }
    if (fly && a.carry) ball(2, 15, 5, a.carry, "#fff", 1); g.restore();
  }
  return {
    key: "<b>How to read it.</b> Each bee is an agent; its scarf is the colour of its model and the one with the crown leads. The comb is your codebase: a cell is a file. A pale cell has been read, <b>honey</b> means it was changed, and a <b>tick</b> means a check passed after the change. Jars are commands: a tick passed, red failed. Flowers are places on the web. Bees that have finished rest under the nest.",
    reset() { at.clear(); },
    draw(w, t) {
      const c = comb(w), fl = flowers(w), js = jars(w), all = cast(w), working = new Map(all.filter((a) => !a.over).map((a) => [a.target, a]));
      const sky = g.createLinearGradient(0, 0, 0, 470); sky.addColorStop(0, col.sky); sky.addColorStop(1, col.surface); g.fillStyle = sky; g.fillRect(0, 0, W, H);
      g.fillStyle = col.meadow; g.beginPath(); g.moveTo(0, H); g.lineTo(0, 470); g.bezierCurveTo(260, 438, 520, 476, 760, 456); g.bezierCurveTo(930, 440, 1060, 470, W, 448); g.lineTo(W, H); g.fill();
      if (fl.length) text("The web", 1066, fl[0].y - 48, 13, col.soft, true); if (js.length) text("Commands", 262, 520, 13, col.soft, true);
      for (const h2 of c.heads) { text(cut(h2.name, 14), h2.x, h2.y, 13, col.ink, true); taken.push([h2.x - 40, h2.y - 10, 80, 20]); }
      for (const { x, y, r, f } of c.cells.values()) {
        hex(x, y, r - 2); g.fillStyle = col.cell; g.fill(); g.save(); g.clip(); if (f.read) { g.globalAlpha = .28; g.fillStyle = col.honey2; g.fill(); g.globalAlpha = 1; }
        if (f.level > .01) { const top = y + r - f.level * 2 * r + (still ? 0 : Math.sin(t * 2 + x) * 2 * (1 - f.level) * 3); g.fillStyle = col.honey2; g.fillRect(x - r, top, 2 * r, 2 * r); g.fillStyle = col.honey; g.fillRect(x - r, top + 6, 2 * r, 2 * r); } g.restore();
        quiet.push([x - r * .8, y + (f.checked ? -2 : 5), r * 1.6, f.checked ? 40 : 18]);
        const b = working.get(f.key); hex(x, y, r - 2); g.strokeStyle = b ? modelHue(b.model) : f.level > .5 ? col.honey : col.wall; g.lineWidth = b ? 4 : 2; g.stroke();
        g.font = '600 12px system-ui, sans-serif'; const fit = clamp((1.72 * r) / g.measureText(cut(f.name, 15)).width, .8, 1); text(cut(f.name, 15), x, y + (f.checked ? 7 : 14), 12 * fit, f.level > .5 ? "#2a1c04" : f.read ? col.ink : col.soft, !!f.read || !!f.changed); if (f.checked) { ball(x, y + 27, 9, col.good); tick(x, y + 27, 9, "#fff"); }
      }
      // what the cells and jars mean
      const lx = 1000; box(lx - 24, 16, 212, 186, 10, col.surface, col.line); [["Read", .28, 0], ["Changed", 1, 0], ["Changed, check passed", 1, 1]].forEach(([s2, o, ok], i) => { const y = 38 + i * 28; hex(lx, y, 12); g.fillStyle = col.cell; g.fill(); g.globalAlpha = o; g.fillStyle = o < 1 ? col.honey2 : col.honey; g.fill(); g.globalAlpha = 1; g.strokeStyle = o < 1 ? col.wall : col.honey; g.lineWidth = 1.5; g.stroke(); if (ok) { ball(lx, y, 6.5, col.good); tick(lx, y, 6.5, "#fff"); } text(s2, lx + 22, y, 13, col.ink, false, "left"); });
      [["Command passed", col.honey, tick], ["Command failed", col.bad, cross], ["Result not known", col.wall, (x, y) => text("?", x, y, 14, col.ink, true)]].forEach(([s2, c2, f], i) => { const y = 122 + i * 28; box(lx - 8, y - 10, 16, 20, 4, c2); f(lx, y, 7, "#fff"); text(s2, lx + 22, y, 13, col.ink, false, "left"); });
      // the nest: where the lead sits, helpers start and the finished rest
      g.save(); g.translate(NEST.x, NEST.y); for (let i = 0; i < 5; i++) { const rw = [56, 78, 86, 78, 56][i]; box(-rw, -70 + i * 27, rw * 2, 30, 15, i % 2 ? col.honey : col.honey2, null); } g.beginPath(); g.ellipse(0, 24, 25, 21, 0, 0, 7); g.fillStyle = "#4a3110"; g.fill(); g.restore(); text("Nest", NEST.x, NEST.y - 84, 13, col.soft, true);
      for (const f of fl) flower(f, t, working.has(f.host)); for (const j of js) jar(j, t);
      const rest = all.filter((a) => a.over && !a.lead).slice(-7), share = new Map();
      taken.push([976, 16, 212, 186]); if (rest.length) taken.push([20, 304, 236, rest.length * 24]); for (const j of js) quiet.push([j.x - 46, 494, 92, 82]); for (const f of fl) quiet.push([f.x - 50, f.y - 26, 100, 100]);
      for (const a of all) {
        let to, key = a.kind + a.target; const cell = c.cells.get(a.target), site = fl.find((f) => f.host === a.target), j = js.find((x) => "run" + x.id === a.target);
        const side = (p, dy) => { const n = share.get(a.target) || 0; share.set(a.target, n + 1); return { x: p.x + [0, 46, -46][n % 3], y: p.y - dy - Math.floor(n / 3) * 40 }; };
        if (a.over && !a.lead) { const i = Math.max(0, rest.indexOf(a)); to = { x: 40, y: 318 + i * 24 }; key = "rest"; }
        else if (cell) { to = side(cell, 16); key = cell.f.key; } else if (site) { to = side(site, 26); key = site.host; } else if (j) { to = side(j, 48); key = "j" + j.id; }
        else { to = a.lead ? { x: NEST.x, y: NEST.y + 4 } : { x: NEST.x + 100, y: NEST.y - 40 + (a.i % 4) * 30 }; key = "nest"; }
        const from = at.get(a.id); if (!from && !a.lead) at.set(a.id, { x: NEST.x, y: NEST.y + 24, key: "", dir: 1 }); if (from && from.key !== key) a.carry = from.key.startsWith("j") ? "" : /nest|^$/.test(from.key) ? "" : a.touched.get(from.key) === "changed" ? "" : col.honey2;
        const p = at.get(a.id) || to, mid = { x: (p.x + to.x) / 2, y: Math.min(p.y, to.y) - 26 }, m = mover(at, a, key, to, [mid], 360);
        if (m.path && !still) { g.setLineDash([2, 7]); g.lineCap = "round"; g.strokeStyle = modelHue(a.model); g.lineWidth = 2; g.globalAlpha = .55; g.beginPath(); m.path.pts.forEach((p2) => g.lineTo(p2.x, p2.y)); g.stroke(); g.setLineDash([]); g.globalAlpha = 1; }
        a.pos = m; const s = a.lead ? 1.6 : 1.25; if (!a.over || a.lead) tag(a, [[m.x, m.y - 30 * s - 32], [m.x + 90, m.y - 22], [m.x - 90, m.y - 22], [m.x, m.y + 24 * s], [m.x + 115, m.y + 12]], [m.x - 20 * s, m.y - 19 * s, 40 * s, 32 * s]);
      }
      for (const a of all) bee(a, a.pos, t); for (const a of all) if (a.kind === "wait" && !a.over) bang(a.pos.x + 26, a.pos.y - 24, t); writeNames(col.ink, col.soft, col.surface);
      for (const a of [...rest, ...all.filter((x) => x.lead && x.over)]) { const m = a.pos, x = a.lead ? m.x + 34 : m.x + 26; if (!m.path) { ball(x, m.y, a.lead ? 10 : 7, a.ok ? col.good : col.bad); (a.ok ? tick : cross)(x, m.y, a.lead ? 10 : 7, "#fff"); if (!a.lead) text(cut(a.name, 26), x + 13, m.y, 12.5, col.ink, false, "left"); } }
    }
  };
})();
// A base with a room for each kind of work. Where an agent stands is what it is doing.
const BASE = (() => {
  const at = new Map(), U = 53, iso = (x, y, z) => ({ x: 545 + (x - y) * U, y: 84 + (x + y) * U * .47 - (z || 0) * U });
  const ROOMS = { desk: [0, 2.7, "Planning", "#7c5cff"], look: [3.5, 0, "Library: reading files", "#3b82f6"], web: [7, 0, "Radio: the web", "#0f9d8a"], change: [3.5, 3.6, "Workshop: changing files", "#e08a13"], run: [7, 3.6, "Lab: running commands", "#d6457f"], done: [0, 6.2, "Lounge: finished", "#6b7a8c"] };
  const quad = (x, y, w, d, z, fill, line) => { g.beginPath(); for (const [a, b] of [[0, 0], [w, 0], [w, d], [0, d]]) { const p = iso(x + a, y + b, z); g.lineTo(p.x, p.y); } g.closePath(); g.fillStyle = fill; g.fill(); if (line) { g.strokeStyle = line; g.lineWidth = 1.5; g.stroke(); } };
  const shade = (c, k) => { const n = parseInt(c.slice(1), 16), f = (v) => Math.round(clamp(k < 0 ? v * (1 + k) : v + (255 - v) * k, 0, 255)); return `rgb(${f(n >> 16)},${f(n >> 8 & 255)},${f(n & 255)})`; };
  function block(x, y, w, d, h, c, z = 0) {
    const f = (pts, fill) => { g.beginPath(); for (const p of pts) { const s = iso(...p); g.lineTo(s.x, s.y); } g.closePath(); g.fillStyle = fill; g.fill(); };
    f([[x, y + d, z], [x + w, y + d, z], [x + w, y + d, z + h], [x, y + d, z + h]], shade(c, -.14)); f([[x + w, y, z], [x + w, y + d, z], [x + w, y + d, z + h], [x + w, y, z + h]], shade(c, -.3)); f([[x, y, z + h], [x + w, y, z + h], [x + w, y + d, z + h], [x, y + d, z + h]], shade(c, .22));
  }
  function person(a, m, t) {
    const s = a.lead ? 1.22 : 1, walk = m.u < 1 && !still, busy = !walk && !a.over && a.kind !== "think" && !still, h = a.model ? modelHue(a.model) : "#8895a5", step = walk ? Math.sin(t * 14) * 4 : 0;
    g.save(); g.translate(m.x, m.y); g.scale(s * m.dir, s); g.globalAlpha = .2; g.beginPath(); g.ellipse(0, 0, 13, 5, 0, 0, 7); g.fillStyle = "#000"; g.fill(); g.globalAlpha = a.over && !a.lead ? .75 : 1;
    box(-7 + step * .5, -9, 5, 9, 2.5, "#3a4657"); box(2 - step * .5, -9, 5, 9, 2.5, "#3a4657"); const y = walk ? -Math.abs(step) * .5 : busy ? Math.sin(t * 9) * .8 : 0;
    box(-10, -28 + y, 20, 21, 8, h); g.strokeStyle = h; g.lineWidth = 4.5; g.lineCap = "round"; g.beginPath(); g.moveTo(8, -21 + y); g.lineTo(15, -18 + y + (busy ? Math.sin(t * 16) * 4 : 2)); g.stroke();
    box(-11, -47 + y, 22, 18, 7, "#eef3f9", "#3a4657", 1.4); box(-5, -42 + y, 14, 8, 4, "#1d2a3a"); ball(-.5, -38 + y, 1.7, "#7fe3ff"); ball(5, -38 + y, 1.7, "#7fe3ff"); g.strokeStyle = "#3a4657"; g.lineWidth = 1.6; g.beginPath(); g.moveTo(0, -47 + y); g.lineTo(0, -53 + y); g.stroke(); ball(0, -55 + y, 2.8, a.over ? col.good : h);
    if (a.lead) { box(-13, -50 + y, 26, 5, 2.5, col.honey); box(-8, -56 + y, 16, 7, 3, col.honey); } if (walk && a.touched.size) { box(9, -27 + y, 11, 10, 2, col.honey2, "#a3701a", 1); } g.restore();
  }
  return {
    key: "<b>How to read it.</b> Each figure is an agent, in the colour of its model; the one with the helmet leads. The room it stands in is what it is doing: reading files, looking on the web, changing files, running commands. Books on the library shelves are files that were read, boxes in the workshop are files that were changed (a tick once a check has passed), and lamps in the lab are commands: green passed, red failed.",
    reset() { at.clear(); },
    draw(w, t) {
      const all = cast(w), files = [...w.files.values()], read = files.filter((f) => f.read), changed = files.filter((f) => f.changed).slice(-6), runs = w.runs.slice(-6), busy = new Set(all.filter((a) => !a.over).map((a) => a.kind));
      const tint = (c) => shade(c, col.dark ? -.72 : .84);
      quad(-.7, -.6, 11.2, 9, -.1, col.wall); quad(-.7, -.6, 11.2, 9, 0, col.ground);
      const signs = []; for (const [k, [x, y, name, c]] of Object.entries(ROOMS)) { const on = k === "desk" ? busy.has("think") || busy.has("team") : busy.has(k), d = k === "done" ? 1.7 : 3; quad(x, y, 3, d, .02, tint(c), on ? c : col.wall); const p = iso(x + 1.5, y + (k === 'done' ? d : .1), k === 'done' ? -.25 : 1.42); signs.push([name, p.x, p.y, c, on]); }
      block(3.6, .1, 2.8, .35, 1.0, "#9a7b57"); read.slice(-14).forEach((f, i) => block(3.7 + (i % 7) * .38, .3, .24, .2, .34, ["#3b82f6", "#e0559a", "#f2a516", "#0f9d8a"][f.name.length % 4], .08 + (i > 6 ? 0 : .5)));
      block(7.5, .3, .5, .5, .5, "#8795a8"); { const p = iso(7.75, .55, 1.2), r = busy.has("web") && !still ? t * 1.6 : .4; g.strokeStyle = col.soft; g.lineWidth = 4; g.beginPath(); g.moveTo(p.x, p.y + 42); g.lineTo(p.x, p.y); g.stroke(); g.save(); g.translate(p.x, p.y); g.rotate(-.5 + Math.sin(r) * .3); g.beginPath(); g.ellipse(0, 0, 26, 11, 0, 0, 7); g.fillStyle = "#dfe8f3"; g.fill(); g.strokeStyle = "#7d8da1"; g.lineWidth = 2; g.stroke(); g.restore(); if (busy.has("web") && !still) for (let i = 0; i < 3; i++) { const u = (t * .8 + i / 3) % 1; g.globalAlpha = 1 - u; g.beginPath(); g.arc(p.x + 8, p.y - 12, 12 + u * 40, -2, -.7); g.strokeStyle = ROOMS.web[3]; g.lineWidth = 2.5; g.stroke(); g.globalAlpha = 1; } }
      block(.5, 2.95, 1.5, .5, .5, "#b28a5e"); block(3.75, 3.8, 2.5, .6, .45, "#b28a5e"); block(7.2, 3.7, 2.6, .4, 1.05, "#5b6b80");
      runs.forEach((r, i) => { const p = iso(7.42 + i * .42, 4.1, .72), c = r.state === "ok" ? col.good : r.state === "bad" ? col.bad : r.state === "left" ? col.wall : col.honey; if (r.state === "run" && !still) { g.globalAlpha = .3 + .3 * Math.sin(t * 7); ball(p.x, p.y, 13, c); g.globalAlpha = 1; } ball(p.x, p.y, 7.5, c); if (r.state === "ok") tick(p.x, p.y, 7, "#fff"); if (r.state === "bad") cross(p.x, p.y, 7, "#fff"); });
      changed.forEach((f, i) => { const x = 3.85 + (i % 3) * .82, z = .45 + (i > 2 ? .42 : 0); block(x, 3.9, .6, .42, .36 * f.level + .02, "#f2a516", z); const p = iso(x + .3, 4.32, z + .2); if (f.checked && f.level > .8) { ball(p.x, p.y, 7, col.good); tick(p.x, p.y, 7, "#fff"); } });
      block(.4, 6.35, 1.6, .4, .35, "#7d8da1");
      for (const [s, x, y, c, on] of signs) { g.font = '600 13px system-ui, sans-serif'; const wd = g.measureText(s).width + 20; box(x - wd / 2, y - 12, wd, 24, 12, on ? c : col.surface, c, 1.5); text(s, x, y, 13, on ? '#fff' : col.soft, true); taken.push([x - wd / 2, y - 12, wd, 24]); }
      const n = {}; for (const a of all) { const room = a.over && !a.lead ? "done" : ROOMS[a.kind] && a.kind !== "done" ? a.kind : "desk", i = n[room] = (n[room] ?? -1) + 1, [rx, ry] = ROOMS[room], sx = room === "done" ? [.5, 1.3, 2.1, 2.8, .9, 1.7, 2.5][i % 7] : (ry ? [1.1, 2.4, 2.6, .5, 1.7, 1.6, 1.8] : [2.4, 1.1, 1.8, 2.8, 2.6, 1.7, 1])[i % 7], sy = room === "done" ? .95 + (i > 3 ? .5 : 0) : (ry ? [2.1, 2.5, 1.5, 2.7, 1.9, 2.6, 1.3] : [1.5, 1.4, 2, 1.2, 2.2, 1.3, 2.1])[i % 7];      // clear of the signs of the rooms in front
        const to = iso(rx + sx, ry + sy), key = room + i, had = at.get(a.id); a.room = room; if (!had && !a.lead) { const d = iso(1.5, 4.6); at.set(a.id, { ...d, key: "", dir: 1 }); } const hall = iso(3.2, 3.3), m = mover(at, a, key, to, had && had.key.replace(/\d+$/, "") === room ? [] : [hall], 230); a.pos = m;
        const s = a.lead ? 1.22 : 1; tag(a, [[m.x, m.y - 62 * s - (a.over && !a.lead ? 20 : 34)], [m.x + 92, m.y - 48], [m.x - 92, m.y - 48], [m.x, m.y + 6], [m.x + 110, m.y - 14]], [m.x - 14 * s, m.y - 58 * s, 28 * s, 60 * s]); }
      for (const a of [...all].sort((p, q2) => p.pos.y - q2.pos.y)) { person(a, a.pos, t); if (a.kind === "wait" && !a.over) bang(a.pos.x + 22, a.pos.y - 52, t); } boards(w, col.surface, col.ink, col.soft); writeNames(col.ink, col.soft, col.surface);
          }
  };
})();
// The task is the star. Agents are planets around it, and what they touch are their moons.
const UNIVERSE = (() => {
  const CX = 600, CY = 300, TILT = .46, stars = Array.from({ length: 190 }, (_, i) => { const r = (n) => { const x = Math.sin(i * 127.1 + n * 311.7) * 43758.5; return x - Math.floor(x); }; return [r(1) * 1200, r(2) * 600, .4 + r(3) * 1.3, r(4) * 6]; });
  let comets = [], seen = new Map(), angle = new Map();
  const glow = (x, y, r, c, a) => { const f = g.createRadialGradient(x, y, 0, x, y, r); f.addColorStop(0, c); f.addColorStop(1, "rgba(0,0,0,0)"); g.globalAlpha = a; g.fillStyle = f; g.fillRect(x - r, y - r, 2 * r, 2 * r); g.globalAlpha = 1; };
  return {
    key: "<b>How to read it.</b> The star is your task, and it grows brighter as parts of it are finished. Each planet is an agent in the colour of its model; the ringed one leads. Moons are files: blue were read, gold were changed, green were changed and then passed a check. A comet from the lead hands out a part, and a comet back to the star is a finished one. A planet at work glows; one that has finished goes dim.",
    reset() { comets = []; seen = new Map(); angle = new Map(); },
    draw(w, t) {
      const all = cast(w), others = all.filter((a) => !a.lead), done = [...w.agents.values()].filter((a) => a.over && !a.lead).length, warm = clamp(.35 + done * .1 + (w.over ? .4 : 0), 0, 1.2);
      g.fillStyle = "#070b16"; g.fillRect(0, 0, W, H); glow(250, 120, 420, "#2b2a6b", .45); glow(980, 470, 460, "#0f4a5c", .4); for (const [x, y, r, p] of stars) { g.globalAlpha = still ? .6 : .4 + .4 * Math.sin(t * 1.3 + p); ball(x, y, r, "#dfe9ff"); } g.globalAlpha = 1;
      const place = new Map(), n = others.length; all.forEach((a) => { const i = others.indexOf(a), rx = a.lead ? 165 : 270 + (i % 3) * 105, want = a.lead ? 2.5 : i * Math.PI * 2 / Math.max(n, 4) + .5; let g2 = angle.get(a.id); if (g2 === undefined) g2 = want; g2 += still ? 0 : clamp(want - g2, -.012, .012); angle.set(a.id, g2);
        const th = g2 + (still ? 0 : t * .035); place.set(a.id, { rx, ry: rx * TILT, x: CX + Math.cos(th) * rx, y: CY + Math.sin(th) * rx * TILT, z: Math.sin(th) }); });
      for (const rx of new Set([...place.values()].map((p) => p.rx))) { g.beginPath(); g.ellipse(CX, CY, rx, rx * TILT, 0, 0, 7); g.strokeStyle = "rgba(150,180,240,.2)"; g.lineWidth = 1.2; g.stroke(); }
      const star = () => { glow(CX, CY, 90 + warm * 110, "#ffb43c", .85); const r = 34 + warm * 12 + (still ? 0 : Math.sin(t * 2) * 1.2), f = g.createRadialGradient(CX - 8, CY - 10, 2, CX, CY, r); f.addColorStop(0, "#fffbe6"); f.addColorStop(.55, "#ffd45e"); f.addColorStop(1, "#ff9a2e"); ball(CX, CY, r, f); text("The task", CX, CY + r + 13, 13.5, "#ffe9b8", true); };
      const lead = all.find((a) => a.lead), P = (id) => id === "star" ? { x: CX, y: CY } : place.get(id);
      for (const a of all) { const s = seen.get(a.id); if (!s) { seen.set(a.id, { over: a.over }); if (!a.lead && !still && !a.over) comets.push({ from: a.parent, to: a.id, t0: t, c: "#9cc4ff" }); } else if (a.over && !s.over) { s.over = true; if (!still) comets.push({ from: a.id, to: "star", t0: t, c: a.ok ? "#7df0a8" : "#ff8a80" }); } }
      let sun = false; for (const a of [...all].sort((p, q2) => place.get(p.id).z - place.get(q2.id).z)) {
        const p = place.get(a.id); if (!sun && p.z > 0) { star(); sun = true; } const k = .8 + (p.z + 1) * .16, r = ((a.lead ? 23 : 15) + Math.min(9, a.steps * .8)) * k, h = a.model ? modelHue(a.model) : "#8895a5", busy = !a.over && a.kind !== "think";
        if (!a.over) glow(p.x, p.y, r * (busy ? 2.7 + (still ? 0 : Math.sin(t * 5 + a.i) * .25) : 1.9), h, busy ? .75 : .4); g.globalAlpha = a.over ? .65 : 1;
        const f = g.createRadialGradient(p.x - r * .4, p.y - r * .5, r * .1, p.x, p.y, r); f.addColorStop(0, "#ffffff"); f.addColorStop(.35, h); f.addColorStop(1, "#141a2e"); ball(p.x, p.y, r, f); if (a.lead) { g.beginPath(); g.ellipse(p.x, p.y, r * 1.75, r * .5, -.3, 0, 7); g.strokeStyle = "#ffe0a0"; g.lineWidth = 3; g.stroke(); } g.globalAlpha = 1; if (a.over && !(a.lead && w.helpers)) { ball(p.x + r * .8, p.y + r * .7, 8, a.ok ? col.good : col.bad, "#0e1527", 2); (a.ok ? tick : cross)(p.x + r * .8, p.y + r * .7, 8, "#fff"); }
        const mo = [...a.touched].slice(-6); mo.forEach(([key, how], i) => { const fl = w.files.get(key), th = i * Math.PI * 2 / mo.length + (still ? 0 : t * .8), mx = p.x + Math.cos(th) * (r + 15), my = p.y + Math.sin(th) * (r + 15) * .75, now = !a.over && a.target === key; ball(mx, my, now ? 6.5 : 4.2, how === "changed" ? (fl && fl.checked ? "#5fe08f" : "#ffc24a") : "#7db4ff", now ? "#fff" : null, 2); });
        a.pos = p; if (a.kind === "wait" && !a.over) bang(p.x + r + 8, p.y - r - 4, t); tag(a, [[p.x, p.y + r + (a.touched.size ? 20 : 7)], [p.x, p.y - r - (a.touched.size ? 18 : 6) - (a.over ? 21 : 36)], [p.x + r + 95, p.y - 14], [p.x - r - 95, p.y - 14]], [p.x - r - 3, p.y - r - 3, 2 * r + 6, 2 * r + 6]);
      }
      if (!sun) star();
      comets = comets.filter((c) => t - c.t0 < 1.5 && t >= c.t0); for (const c of comets) { const a = P(c.from), b = P(c.to); if (!a || !b) continue; const u = ease((t - c.t0) / 1.5); for (let i = 0; i < 12; i++) { const v = Math.max(0, u - i * .018), x = mix(a.x, b.x, v), y = mix(a.y, b.y, v) - Math.sin(v * Math.PI) * 60; g.globalAlpha = 1 - i / 12; ball(x, y, 6 - i * .42, c.c); } g.globalAlpha = 1; }
      box(W - 242, 10, 232, 128, 9, "#0e1527", col.wall, 1); taken.push([W - 242, 10, 232, 128]); text("A planet is an agent, a moon a file", W - 230, 27, 12.5, "#b4c2dc", true, "left");
      [["#7db4ff", "Read"], ["#ffc24a", "Changed"], ["#5fe08f", "Changed, check passed"]].forEach(([c, s], i) => { ball(W - 222, 49 + i * 20, 5, c); text(s, W - 208, 49 + i * 20, 12.5, "#f1f5ff", false, "left"); }); g.beginPath(); g.ellipse(W - 222, 115, 10, 4, -.3, 0, 7); g.strokeStyle = "#ffe0a0"; g.lineWidth = 2; g.stroke(); text("Ringed: leads the others", W - 208, 115, 12.5, "#f1f5ff", false, "left");
      boards(w, "#0e1527", "#f1f5ff", "#b4c2dc"); writeNames("#f1f5ff", "#b4c2dc", "#0e1527");
    }
  };
})();

// ---------------------------------------------------------------- the page around the picture
const FIGS = { hive: HIVE, base: BASE, universe: UNIVERSE }, STEPS = [["asked", "Asked"], ["look", "Finding out"], ["change", "Changing"], ["check", "Checking"], ["answer", "Finished"]];
const by = (id) => document.getElementById(id), cv = by("fig"), RANGE = 70;
let fig = "", still = REDUCED, playing = null, held = "", root = "", told = new Map(), raf = 0, timer = 0, hover = null, wanted = 0, ended = "", sound = saved("sarathi.sound") === "on", audio = null;
const colours = () => { const s = getComputedStyle(by("figBox")); for (const k of ["surface", "ink", "soft", "line", "accent", "good", "bad", "wait", "honey", "honey2", "ground", "wall", "cell", "sky", "meadow"]) col[k] = s.getPropertyValue("--f-" + k).trim(); col.dark = matchMedia("(prefers-color-scheme: dark)").matches; };
const rootOf = (id) => { let r = runs.get(id), n = 0; while (r && r.parent && runs.has(r.parent) && n++ < 30) r = runs.get(r.parent); return r ? r.id : ""; };
const familyOf = (id) => order.filter((x) => rootOf(x) === id).map((x) => runs.get(x));
const begun = (r) => r.events[0] && r.events[0].event === "run_start" ? r.events[0] : { event: "run_start", trace_id: r.id, agent: r.agent, task: r.task, parent: r.parent, ts: r.t0 };
function reset(id) { root = id; world = newWorld(); told = new Map(); names = []; taken = []; for (const f of Object.values(FIGS)) f.reset(); by("figBox").keys = {}; }
// What is new in the task's runs, in the order it happened. A run met without its start is given one.
function sync() {
  const id = held && runs.has(held) ? rootOf(held) : rootOf(map.focus);
  if (!id) return;
  if (id !== root) reset(id);
  const fresh = [], wall = sceneNow();
  for (const r of familyOf(root)) {
    const n = told.get(r.id) || 0;
    if (!n) fresh.push(begun(r));
    for (let i = n || (r.events[0] && r.events[0].event === "run_start" ? 1 : 0); i < r.events.length; i++) fresh.push(r.events[i]);
    told.set(r.id, Math.max(r.events.length, 1));
  }
  fresh.sort((p, q) => (p.ts || 0) - (q.ts || 0)).forEach((e) => fold(world, e, e.ts ? T - Math.max(0, wall - e.ts) : T));
}
// A replay plays the whole task from its first event in about a minute; long silences are shortened.
function play() {
  const list = familyOf(root).flatMap((r) => [begun(r), ...r.events.filter((e) => e !== r.events[0] || e.event !== "run_start")]).sort((p, q) => (p.ts || 0) - (q.ts || 0));
  let t = 0, prev = list.length ? list[0].ts || 0 : 0; const at = list.map((e) => { t += Math.min(Math.max(0, (e.ts || prev) - prev), 3); prev = e.ts || prev; return t; }), k = Math.min(1, RANGE / Math.max(t, 1));
  const id = root; reset(id); playing = { list, at: at.map((x) => x * k), i: 0, t: 0, from: T, end: t * k };
  if (flow.paused) by("motionBtn").click();
  soon();
}
function stopPlay() { playing = null; const id = root; reset(id); soon(); }
function ping(high) {                       // two soft notes: up when it is finished, level when someone needs you
  if (!sound || !audio) return;
  [[660, 0], [high ? 880 : 660, .16]].forEach(([f, d]) => { const o = audio.createOscillator(), v = audio.createGain(), t = audio.currentTime + d; o.frequency.value = f; v.gain.setValueAtTime(.0001, t); v.gain.exponentialRampToValueAtTime(.12, t + .02); v.gain.exponentialRampToValueAtTime(.0001, t + .3); o.connect(v).connect(audio.destination); o.start(t); o.stop(t + .32); });
}
// Every task counts here, not only the one shown: who waits for you, and what has just finished.
const asking = (r) => waits(r) || (r.events.slice(-60).filter((e) => (e.event === "tool_call" || e.event === "tool_result" || e.event === "tool_failed") && ASKS.test(e.tool)).pop() || {}).event === "tool_call";
const BASE_TITLE = document.title;
let noticed = -1e9, later = 0;
// Asked for when an event comes in and not when a frame is drawn: a browser draws no frames for a tab that is not in view.
function notice() {
  const now = performance.now(); if (now - noticed < 400) { if (!later) later = setTimeout(() => { later = 0; notice(); }, 400); return; }
  noticed = now;
  const list = order.map((id) => runs.get(id)), who = list.filter((r) => r.status === "running" && asking(r)), last = list.filter((r) => !r.parent && r.tEnd).sort((p, q) => q.tEnd - p.tEnd)[0];
  if (who.length > wanted) ping(false); else if (last && last.id !== ended && sceneNow() - last.tEnd < 20) ping(true);
  wanted = who.length; ended = last ? last.id : "";
  document.title = (who.length ? "(" + who.length + ") Needs you \u00b7 " : "") + BASE_TITLE;
  // what this page itself can answer has its own bar at the top
  const names2 = [...new Set(who.filter((r) => !r.asks.some((x) => x.open)).map((r) => r.agent))], text2 = names2.length ? names2.join(", ") + (names2.length === 1 ? " is" : " are") + " waiting for your answer, where " + (names2.length === 1 ? "it runs." : "they run.") : "", box2 = by("figWants");
  box2.hidden = !text2; if (box2.textContent !== text2) box2.textContent = text2;
}
{ const before = drawSoon; drawSoon = () => { notice(); before(); }; }
function words() {
  const keys = by("figBox").keys, set = (id, s) => { if (keys[id] !== s) { keys[id] = s; by(id).textContent = s; } }, lead = world.agents.values().next().value;
  if (!lead) return;
  const r = runs.get(root), asker = r && r.parent ? "Another agent" : r ? SOURCES[source(r)] || "Your code" : "You";
  set("figWho", asker + " asked" + (r && r.env && r.env !== "local" ? ", on " + r.env : "")); set("figTask", !world.task ? "No task text" : cut(world.task, 199));
  set("figSay", playing ? "Replay. " + world.said : world.over && world.answer ? "Answer: " + cut(String(world.answer).replace(/\*\*|`/g, ""), 260) : world.said);
  const steps = STEPS.map(([k]) => k === world.now ? "now" : world.seen[k] ? "did" : "").join();
  if (keys.steps !== steps) { keys.steps = steps; by("figSteps").replaceChildren(...STEPS.map(([k, t]) => h("li", { class: k === world.now ? "now" : world.seen[k] ? "did" : "", ...(k === world.now ? { "aria-current": "step" } : {}) }, t))); }
  const all = [...world.agents.values()], size = (n) => n < 1000 ? String(n) : Math.round(n / 1000) + "k", parts = all.map((a) => [a.name, a.model, a.over, a.ok, a.kind === "wait", size(a.context)].join()).join("|");
  if (keys.parts !== parts) {
    keys.parts = parts; const using = document.activeElement && document.activeElement.dataset.part;
    by("figParts").replaceChildren(...all.slice(0, 1).concat(all.slice(1).slice(-11)).map((a) => h("button", { type: "button", class: a.kind === "wait" && !a.over ? "wait" : a.over ? "over" : "on", "data-part": a.id, onclick: () => choose(a.id) },
      h("i", { class: a.over ? (a.ok ? "good" : "bad") : "" }, a.over ? (a.ok ? "\u2713" : "!") : a.kind === "wait" ? "!" : "\u2022"), a.name, h("small", {}, [mshort(a.model), a.context ? size(a.context) + " in context" : ""].filter(Boolean).join(", ")))), all.length > 12 ? h("span", {}, "and " + (all.length - 12) + " more") : "");
    if (using) { const b = [...by("figParts").children].find((x) => x.dataset && x.dataset.part === using); if (b) b.focus(); }
  }
  const roots = order.filter((x) => rootOf(x) === x).slice(-25).reverse(), menu = roots.map((x) => x + runs.get(x).agent + runs.get(x).status).join() + held;
  if (keys.menu !== menu && document.activeElement !== by("figPick")) { keys.menu = menu; by("figPick").replaceChildren(h("option", { value: "" }, "Follow the latest work"), ...roots.map((x) => { const q = runs.get(x); return h("option", { value: x }, (q.status === "running" ? "\u25cf " : "") + cut(q.agent, 30) + ": " + cut(q.task || "no task", 48)); })); by("figPick").value = held; }
  set("figReplay", playing ? "Back to live" : "Replay this task");
}
function choose(id) { by("sceneCard").classList.add("picked"); if (scene.pick) scene.pick(id); soon(); }
function draw() {
  raf = 0; if (!fig || by("sceneSlot").hidden) return;
  T = performance.now() / 1000; still = REDUCED || flow.paused;
  if (playing) {
    if (still) stopPlay();
    else { playing.t = T - playing.from; while (playing.i < playing.list.length && playing.at[playing.i] <= playing.t) fold(world, playing.list[playing.i++], T); if (playing.t > playing.end + 8) stopPlay(); }
  }
  if (!playing) sync();
  words();
  const wide = cv.clientWidth, roll = by("figScroll"); if (wide && !roll.dataset.set) { roll.dataset.set = 1; roll.scrollLeft = (wide - roll.clientWidth) / 2; }      // a narrow screen starts at the middle
 if (!wide || !world.agents.size) return;
  const k = Math.min(2, window.devicePixelRatio || 1) * wide / W, w = Math.round(W * k), hh = Math.round(H * k); if (cv.width !== w || cv.height !== hh) { cv.width = w; cv.height = hh; }
  g = cv.getContext("2d"); g.setTransform(k, 0, 0, k, 0, 0); g.clearRect(0, 0, W, H); for (const f of world.files.values()) { const to = f.changed ? 1 : 0; f.level = still ? to : f.level + (to - f.level) * .07; }
  FIGS[fig].draw(world, T);
  // Every frame while someone moves or something has just happened; slower while a call is only open; not at all when nobody works.
  if (still || away()) return;
  const all = [...world.agents.values()], busy = all.some((a) => (a.pos && a.pos.path) || T - a.at < 1.6), work = all.some((a) => !a.over && T - a.at < 1800);
  if (busy) soon(); else if ((work || playing) && !timer) timer = setTimeout(() => { timer = 0; soon(); }, 55);
}
function soon() { if (!raf) raf = requestAnimationFrame(draw); }
function show(name) {
  fig = FIGS[name] ? name : ""; saved("sarathi.figure", name); by("sceneCard").classList.toggle("figs", !!fig); by("sceneCard").classList.remove("picked"); scene.figure = fig ? soon : null; playing = null;
  for (const b of by("figNames").children) b.setAttribute("aria-pressed", String(b.dataset.f === (fig || "wheel")));
  if (fig) { by("figKey").innerHTML = FIGS[fig].key + " A grey <b>?</b> is a check that ended without saying whether it passed. An amber <b>!</b> is an agent waiting for you."; reset(root); soon(); } 
  drawSoon();
}
colours(); matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { colours(); soon(); });
by("figNames").replaceChildren(...[["hive", "Beehive"], ["base", "Base"], ["universe", "Universe"], ["wheel", "Wheel"]].map(([f, t]) => h("button", { class: "btn", type: "button", "data-f": f, "aria-pressed": "false", onclick: () => show(f) }, t)));
by("figPick").addEventListener("change", () => { if (playing) stopPlay(); held = by("figPick").value; if (!held) { map.run = ""; render(); } soon(); });
by("figReplay").hidden = REDUCED;                           // a replay is motion
by("figReplay").addEventListener("click", () => playing ? stopPlay() : play());
const soundShow = () => { by("figSound").textContent = sound ? "Sound on" : "Sound off"; by("figSound").setAttribute("aria-pressed", String(sound)); };
by("figSound").addEventListener("click", () => { sound = !sound; saved("sarathi.sound", sound ? "on" : "off"); if (sound) { audio = audio || new AudioContext(); audio.resume(); ping(true); } soundShow(); });
addEventListener("pointerdown", () => { if (sound && !audio) audio = new AudioContext(); }, { once: true });      // a browser gives sound only after a press
soundShow();
const under = (ev) => { const b = cv.getBoundingClientRect(), x = (ev.clientX - b.left) * W / b.width, y = (ev.clientY - b.top) * W / b.width; return cast(world).filter((a) => a.pos && Math.hypot(a.pos.x - x, a.pos.y - (fig === "base" ? 26 : 0) - y) < 34).sort((p, q) => Math.hypot(p.pos.x - x, p.pos.y - y) - Math.hypot(q.pos.x - x, q.pos.y - y))[0] || null; };
cv.addEventListener("pointermove", (ev) => {
  const a = hover = under(ev), tip = by("tip"); cv.classList.toggle("over", !!a); tip.hidden = !a; if (!a) return;
  tip.replaceChildren(h("b", {}, a.name + (a.over ? (a.ok ? ": finished" : ": stopped") : ": " + a.doing)), h("span", {}, cut(a.task, 160)), h("i", {}, [a.model, a.steps + " turns", a.context ? a.context.toLocaleString() + " tokens in context" : ""].filter(Boolean).join(", ")));
  tip.style.left = Math.min(ev.clientX + 14, window.innerWidth - 340) + "px"; tip.style.top = ev.clientY + 14 + "px";
});
cv.addEventListener("pointerleave", () => { hover = null; by("tip").hidden = true; });
cv.addEventListener("click", (ev) => { const a = under(ev); if (a) choose(a.id); else by("sceneCard").classList.remove("picked"); });
show(saved("sarathi.figure") || "hive");
window.FIGURES = { fold, newWorld, show, play, get world() { return world; }, get playing() { return playing; }, draw };      // for the tests
})();
"""
