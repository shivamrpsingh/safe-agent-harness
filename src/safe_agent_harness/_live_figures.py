"""The base: a picture of the live view, served as `/figures.js`.

It draws one task and everyone at work on it, from the runs the page already holds. The script
runs in the page's scope after `/scene.js` and adds itself to that card; the wheel of the scene
is the other picture. The markup and the texts that explain a figure are fixed; event text is
only ever written as text or drawn on the canvas.
"""

FIGURES = r"""
"use strict";
document.head.append(h("style", {}, `#figBox { display: none; }
.figs #figBox { display: block; } .figs #scene, .figs .hint, .figs #zoomOut, .figs #zoomIn, .figs #viewReset, .figs .legendbox, .figs:not(.picked) #trace, .figs:not(.picked) #traceRow { display: none; }
.figs .scenesplit { grid-template-columns: minmax(0, 1fr); } .figs .scenesplit #trace { border-left: 0; border-top: 1px solid var(--hairline); margin-top: 8px; padding: 10px 0 0; } .figs .scenesplit #traceFlow { flex-direction: row; }
#figNames { display: inline-flex; gap: 4px; } #figNames .btn { padding: 4px 12px; font-size: 13px; } #figNames .btn[aria-pressed="true"] { background: var(--accent); border-color: var(--accent); color: var(--surface); font-weight: 600; }
#figBox { --f-surface: #fff; --f-ink: #17202c; --f-soft: #5a6675; --f-line: #d9e0e9; --f-accent: #1f6feb; --f-good: #15803d; --f-bad: #c62828; --f-wait: #ffb300; --f-honey: #f2a516; --f-honey2: #ffd268; --f-ground: #e9eef5; --f-wall: #c7d2e0; }
@media (prefers-color-scheme: dark) { #figBox { --f-surface: #171d26; --f-ink: #eaf0f7; --f-soft: #9aa7b7; --f-line: #2c3644; --f-accent: #6aa5ff; --f-good: #2f9e5b; --f-bad: #e0564c; --f-honey: #e79a12; --f-honey2: #ffc95a; --f-ground: #202936; --f-wall: #33404f; } }
#figTop { display: flex; flex-wrap: wrap; gap: 8px 16px; align-items: flex-start; margin: 10px 0 8px; } #figTop > div:first-child { flex: 1 1 420px; min-width: 0; } #figWho { color: var(--ink-2); font-size: 13px; } #figTask { font-size: 17px; line-height: 1.35; font-weight: 600; max-width: 80ch; overflow-wrap: anywhere; }
#figTools { display: flex; flex-wrap: wrap; gap: 6px; } #figTools select { font: inherit; font-size: 13px; color: var(--ink); background: var(--surface); border: 1px solid var(--axis); border-radius: 6px; padding: 4px 8px; max-width: 280px; }
#figSteps { list-style: none; display: flex; flex-wrap: wrap; gap: 6px 20px; margin: 8px 0 0; padding: 0; font-size: 14px; } #figSteps li { color: var(--ink-2); padding-bottom: 3px; border-bottom: 3px solid var(--grid); } #figSteps .now { color: var(--ink); font-weight: 600; border-color: var(--accent); } #figSteps .did { color: var(--ink); border-color: var(--good); }
#figWants { background: #ffb300; color: #241a02; font-weight: 600; border-radius: 8px; padding: 8px 12px; margin: 8px 0; }
#figScroll { overflow-x: auto; border-radius: 10px; } #fig { display: block; width: 100%; min-width: 820px; height: auto; aspect-ratio: 2; } #fig.over { cursor: pointer; }
#figSay { font-size: 16px; margin: 10px 0 8px; min-height: 1.5em; overflow-wrap: anywhere; } #figParts { display: flex; flex-wrap: wrap; gap: 6px; font-size: 13px; align-items: center; } #figParts button { font: inherit; color: var(--ink); background: none; border: 1px solid var(--hairline); border-radius: 14px; padding: 3px 11px; cursor: pointer; text-align: left; } #figParts button:hover { border-color: var(--accent); }
#figParts i { font-style: normal; font-weight: 700; margin-right: 6px; color: var(--accent); } #figParts i.good { color: var(--good-text); } #figParts i.bad { color: var(--critical); } #figParts .wait { background: var(--f-wait); color: #241a02; } #figParts .wait i { color: inherit; } #figParts .over { color: var(--ink-2); } #figParts small { color: var(--ink-2); margin-left: 7px; } #figParts .wait small { color: inherit; }
#proof { width: min(620px, calc(100vw - 24px)); max-height: calc(100vh - 32px); padding: 0; border: 0; border-radius: 14px; background: var(--surface); color: var(--ink); box-shadow: 0 24px 70px rgb(0 0 0 / .35); overflow-wrap: anywhere; } #proof::backdrop { background: rgb(10 16 26 / .55); }
#proof header { padding: 20px 24px; color: #fff; background: #52606f; } #proof .good { background: #15803d; } #proof .warn { background: #ffb300; color: #241a02; } #proof .bad { background: #c62828; } #proof header b { display: block; font-size: 25px; line-height: 1.15; } #proof header span { display: block; margin-top: 6px; font-size: 14px; }
#proof section { padding: 14px 24px 0; } #proof h3 { margin: 0 0 6px; font-size: 14px; } #proof ul { list-style: none; margin: 0; padding: 0; font-size: 14px; } #proof li { display: grid; grid-template-columns: 24px minmax(0, 1fr); padding: 4px 0; line-height: 1.4; } #proof li i { font-style: normal; font-weight: 700; } #proof .passed i { color: var(--good-text); } #proof .failed i { color: var(--critical); } #proof li small { color: var(--ink-2); font-size: 13px; }
#proof footer { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; padding: 18px 24px 22px; } #proof footer p { flex: 1 1 100%; margin: 0; font-size: 13px; color: var(--ink-2); } #proof textarea { width: 100%; height: 160px; font-size: 13px; }
#figBox details { margin: 10px 0 2px; font-size: 13px; color: var(--ink-2); max-width: 100ch; } #figBox summary { cursor: pointer; }`));
{
  const card = document.getElementById("sceneCard"), split = card.querySelector(".scenesplit"), title = card.querySelector(".scenehead h2");
  const names1 = h("span", { id: "figNames", role: "group", "aria-label": "How to picture the work" });
  const btn = (id, text) => h("button", { class: "btn", id, type: "button" }, text);
  const top = h("div", { id: "figBox" },
    h("div", { id: "figTop" }, h("div", {}, h("span", { id: "figWho" }), h("div", { id: "figTask" }), h("ol", { id: "figSteps", "aria-label": "How far the task has got" })),
      h("div", { id: "figTools" }, h("select", { id: "figPick", "aria-label": "Which task to show" }), btn("figProof", "Proof card"), btn("figReplay", "Replay this task"), btn("figSound", "Sound off"))),
    h("div", { id: "figScroll" }, h("canvas", { id: "fig", role: "img", "aria-label": "Agents at work on the task. The sentence and the buttons under the picture say the same in words." })),
    h("p", { id: "figSay" }), h("div", { id: "figParts", role: "group", "aria-label": "The agents on this task. Choose one to see its steps." }),
    h("details", {}, h("summary", {}, "How to read the picture"), h("p", { id: "figKey" })));
  card.append(h("dialog", { id: "proof", "aria-labelledby": "proofVerdict" }));
  if (title) title.after(names1); if (split) split.before(h("div", { id: "figWants", role: "status", hidden: "" }), top);
}
(() => {
// One task and everyone who works on it, folded from the page's own events. The base draws this and nothing else.
const LOOK = /^(Read|Grep|Glob|LS|NotebookRead)$|^(read|get|list|search|find|open|look|view|show|grep)(_|$)/, CHANGE = /^(Edit|Write|MultiEdit|NotebookEdit)$|^(edit|write|patch|apply|create|update|save)(_|$)/;
const WEB = /^(WebFetch|WebSearch)$|claude-in-chrome|browser|^(fetch|web|http)(_|$)/, TEAM = /^(Agent|Task|SendMessage|SubagentHandback)$|^(ask|delegate|hand_?off|transfer)_/, ASKS = /^(AskUserQuestion|ExitPlanMode|ask_(user|human|person))$/;
const CHECK = /(^|[^a-z])(tests?|pytest|lint|typecheck|build|verify)([^a-z]|$)/i;
const cut = (s, n) => (s = String(s || "").trim()).length > n ? s.slice(0, n - 1).trimEnd() + "\u2026" : s;
const fileOf = (p) => { const x = String(p).split("/").filter(Boolean); return { folder: x.length > 1 ? x[x.length - 2] : "top folder", name: x[x.length - 1] || "file" }; };
const hostOf = (u) => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return "web"; } };

function newWorld(files) {
  const w = { agents: new Map(), files: new Map(), runs: [], sites: new Map(), task: "", said: "", answer: "", over: false, wants: 0, seen: { asked: 0, look: 0, change: 0, check: 0, answer: 0 }, now: "asked", n: 0, step: 0, fx: [] };
  for (const f of files || []) addFile(w, f);
  return w;
}
function addFile(w, path) {
  const { folder, name } = fileOf(path), key = folder + "/" + name;
  if (!w.files.has(key)) w.files.set(key, { key, folder, name, read: 0, changed: 0, checked: false, since: 0 });
  return w.files.get(key);
}
// Folds one event. `at` is the picture's own clock, in seconds.
function fold(w, e, at) {
  const a = w.agents.get(e.trace_id), was = w.over;
  // Something the picture plays once, from the moment it happened.
  const fx = (kind, who, to) => { w.fx.push({ kind, who, to, at }); if (w.fx.length > 40) w.fx.shift(); };
  if (e.event === "run_start") {
    if (a) return;
    const lead = !w.agents.size;
    if (lead) { w.task = e.task; w.seen.asked = 1; w.now = "asked"; w.said = "The task has arrived."; }
    w.agents.set(e.trace_id, { id: e.trace_id, name: cut(e.agent || "agent", 28), lead, parent: e.parent, task: e.task, model: "", context: 0, tokens: 0, kind: "think", target: "", doing: lead ? "reading the task" : "reading its part",
      at, start: at, steps: 0, open: [], touched: new Map(), over: false, ok: true, i: w.n++ });
    if (!lead) fx("give", e.parent, e.trace_id);
    if (!lead) w.said = nameOf(w.agents.get(e.parent)) + " handed \u201c" + e.agent + "\u201d to a new agent.";
    return;
  }
  if (!a) return;
  w.step++;
  const wrote = (f) => { f.changed++; f.checked = false; f.since = w.step; a.touched.set(f.key, "changed"); };
  // A check that passed speaks for the files as they were when it began; one that failed takes every tick away.
  const checked = (ok, from) => { for (const f of w.files.values()) if (!ok) f.checked = false; else if (f.changed && f.since < from) f.checked = true; };
  // While a permission prompt is open nothing else the agent does hides it.
  const go = (kind, target, doing) => { if (a.asked && kind !== "wait" && kind !== "done") return; a.kind = kind; a.target = target; a.doing = doing; a.at = at; };
  const tell = () => { w.said = nameOf(a) + " is " + a.doing + (/[.\u2026]$/.test(a.doing) ? "" : "."); };
  if (e.event === "model_step") { a.model = e.model || a.model; a.context = e.context || a.context; a.tokens = e.tokens || a.tokens; a.steps++; if (a.kind !== "think" && !a.open.length) go("think", a.target, "thinking"); }
  else if (e.event === "run_resumed") { a.over = w.over = a.asked = false; go("think", "", "back at work"); }
  else if (e.event === "approval_requested" || e.event === "decision_requested") { a.held = e.tool || "a decision"; a.asked = !!e.permission; { const x = e.args || {}, on = x.description || x.command || x.file_path || x.url || ""; go("wait", "", (e.permission ? "waiting for permission: " : "waiting for you: ") + cut(on || a.held, 30)); } tell(); }
  else if (/^(approval_(granted|denied)|decision_made)$/.test(e.event)) { a.held = ""; a.asked = false; if (a.kind === "wait") go("think", "", e.event === "approval_denied" ? "told no" : "thinking"); }
  else if (e.event === "verification_passed" || e.event === "verification_failed") {
    const ok = e.event === "verification_passed"; w.runs.push({ id: ++w.n, what: "Check of the answer", check: true, state: ok ? "ok" : "bad", at, end: at, by: a.id }); w.now = "check"; w.seen.check++; fx(ok ? "pass" : "fail", a.id);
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
      if (path && /\.\w+$/.test(path)) { const f = addFile(w, path); f.read++; wait(f); if (!a.touched.has(f.key)) a.touched.set(f.key, "read"); go("look", f.key, "reading " + f.name); fx("book", a.id, f.key); }
      else { wait(null); go("look", "", x.pattern || x.query ? "searching for " + cut(x.pattern || x.query, 26) : "looking with " + cut(t, 26)); }
      w.now = "look"; w.seen.look++;
    } else {
      const what = x.description || String(x.command || "").replace(/^\s*cd\s+\S+\s*(&&|;)\s*/, "") || t.replace(/_/g, " ").replace(/([a-z])([A-Z])/g, "$1 $2"), told = "check" in e, check = told ? e.check : CHECK.test(t), r = { id: ++w.n, what: cut(what, 60), check, told, from: w.step, state: "run", at, by: a.id };
      w.runs.push(r); wait(r); go("run", "run" + r.id, "running: " + cut(what, 40)); if (check) { w.now = "check"; w.seen.check++; }
    }
    tell();
  } else if (e.event === "tool_result" || e.event === "tool_failed") {
    // Several calls can be open: the one with the answer's id, or where there are no ids the oldest of that tool.
    // A check that says it failed has failed, however its command ended. A call its surroundings broke has neither passed nor failed.
    const i = a.open.findIndex((x) => e.call_id && x.id ? x.id === e.call_id : !e.tool || x.tool === e.tool), broke = e.status === "environment_failure", o = i < 0 ? null : a.open.splice(i, 1)[0].on, ok = e.event === "tool_result" && (!e.status || e.status === "ok") && e.check !== "failed", part = ok && e.note;      // passed, and says less than it seems
    a.ok = ok; if (!ok && !broke) fx("oops", a.id);
    for (const name of e.files || []) { wrote(addFile(w, name)); w.seen.change++; }
    if (o && o.state) {
      const unsure = broke || (o.check && e.event === "tool_failed") || (ok && o.check && o.told && e.check !== "passed");      // a check that ended and did not say how it went is not one that passed
      o.state = unsure ? "left" : part ? "part" : ok ? "ok" : "bad"; o.end = at; o.broke = broke || e.event === "tool_failed"; if (o.check) fx({ ok: "pass", bad: "fail" }[o.state] || o.state, a.id); w.said = nameOf(a) + (unsure ? " ran, with no result shown: " : ok ? " finished: " : " got a failure from: ") + o.what + (part ? ", but " + e.note : "") + ".";
      if (o.check && !unsure && !part) checked(ok, o.from);
    } else if (o && ok && CHANGE.test(e.tool)) { wrote(o); w.said = nameOf(a) + " changed " + o.name + "."; }
    if (a.held === e.tool && !a.asked) a.held = "";
    if (a.kind === "wait" && !a.held && !a.open.some((x) => ASKS.test(x.tool))) go("think", "", "thinking");
  } else if (e.event === "run_end") {
    a.over = true; for (const x of a.open) if (x.on && x.on.state === "run") x.on.state = "left"; a.open = []; a.ok = e.status === "ok"; go("done", "", a.ok ? "finished" : "stopped");
    w.said = a.lead ? (a.ok ? "The task is finished." : "The task stopped before it was done.") : nameOf(a) + (a.ok ? " finished its part." : " stopped before it was done.");
    if (a.lead) w.answer = e.answer || ""; else fx("back", a.id, a.parent);
  }
  const lead = w.agents.values().next().value, helpers = [...w.agents.values()].filter((x) => !x.lead && !x.over).length;
  w.over = lead.over && !helpers; w.helpers = helpers; w.wants = [...w.agents.values()].filter((x) => x.kind === "wait" && !x.over).length;
  if (w.over) { w.now = "answer"; w.seen.answer = 1; } else if (lead.over) lead.doing = "waiting for " + helpers + (helpers === 1 ? " helper" : " helpers");
  if (w.over && !was && lead.ok && lampOf(w) !== "bad") fx("party", lead.id);
}
// The lamp over the scanner, as far as the page can tell: green when every check passed the last time it ran and every changed file has
// been through one since. The proof card is asked before it is shown green.
function lampOf(w) {
  const checks = w.runs.filter((r) => r.check), passed = checks.some((r) => r.state === "ok"), last = new Map();
  for (const r of checks) if (!(r.broke && passed)) last.set(r.what, r.state);      // one that broke was replaced by one that worked
  const s = [...last.values()], waiting = [...w.files.values()].some((f) => f.changed && !f.checked);
  return s.includes("run") ? "run" : s.includes("bad") ? "bad" : s.includes("part") ? "part" : s.includes("left") ? "left" : s.length && !waiting ? "ok" : "off";
}
const nameOf = (a) => a ? a.name : "Someone";
// Who is in the picture: the lead, those at work, then those who finished last. Eight, plus the lead.
const cast = (w) => [...w.agents.values()].sort((p, q) => q.lead - p.lead || p.over - q.over || q.at - p.at).slice(0, 9).sort((p, q) => p.i - q.i);


// ---------------------------------------------------------------- drawing help
const W = 1200, H = 600;
let g, T = 0, world = newWorld(), col = {}, names = [], taken = [];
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
// Words on as many lines as they need, two at most.
function lines(s, wide) {
  const out = [""]; for (const word of s.split(/\s+/)) { const next = (out[out.length - 1] + " " + word).trim(); if (g.measureText(next).width <= wide || !out[out.length - 1]) out[out.length - 1] = next; else out.push(word); }
  if (out.length > 2) out.splice(1, out.length, out.slice(1).join(" "));
  return out.map((l) => { while (l.length > 4 && g.measureText(l).width > wide) l = l.replace(/.\u2026?$/, "").trimEnd() + "\u2026"; return l; });
}
// Two lists in the empty corners, for the figures that do not name files and commands themselves.
function boards(w, paper, ink, soft) {
  const list = (title, rows, x) => {
    if (!rows.length) return;
    const h = 28 + rows.length * 19, y = H - h - 10; g.globalAlpha = .9; box(x, y, 232, h, 9, paper, col.wall, 1); g.globalAlpha = 1; text(title, x + 12, y + 15, 12.5, soft, true, "left"); taken.push([x, y, 232, h]);
    rows.forEach(([s, state], i) => { const ry = y + 34 + i * 19, c = { ok: col.good, bad: col.bad, run: col.honey, left: col.wall, plain: col.honey, part: col.wait }[state]; ball(x + 18, ry, 6, c); if (state === "ok") tick(x + 18, ry, 6, "#fff"); if (state === "part") tick(x + 18, ry, 6, "#241a02"); if (state === "bad") cross(x + 18, ry, 6, "#fff"); if (state === "left") text("?", x + 18, ry, 10, ink, true); text(cut(s, 30), x + 31, ry, 12.5, ink, false, "left"); });
  };
  list("Files changed", [...w.files.values()].filter((f) => f.changed).slice(-5).map((f) => [f.name, f.checked ? "ok" : "plain"]), 10);
  list("Commands", w.runs.slice(-5).map((r) => [r.what, r.state]), W - 242);
}
// Names are written last, the lead and those at work first. A name never covers an agent or another name. One that has to stand
// further off gets a line to its agent.
const tag = (a, places, body) => { names.push({ a, places }); taken.push(body); };
const FAR = [[0, -96], [130, -62], [-130, -62], [150, 34], [-150, 34], [0, 74], [190, -112], [-190, -112], [170, 92], [-170, 92]];
function writeNames(ink, soft, paper) {
  const used = taken; taken = [];
  const hits = (list, x, y, w, h) => list.some((u) => x < u[0] + u[2] && x + w > u[0] && y < u[1] + u[3] && y + h > u[1]);
  for (const { a, places } of names.sort((p, q) => p.a.over - q.a.over || q.a.lead - p.a.lead || p.a.i - q.a.i)) {
    const two = a.over && !(a.lead && world.helpers) ? "" : a.doing; g.font = "600 14px system-ui, sans-serif"; const w1 = g.measureText(a.name).width; g.font = "12.5px system-ui, sans-serif";
    const long = since(a), ls = two ? lines(two, 168) : []; if (two && long) ls[ls.length - 1] += long;
    const w = Math.max(w1, ...ls.map((l) => g.measureText(l).width)) + 14, h = 21 + ls.length * 15, ax = a.pos.x, ay = a.pos.y;
    const spots = [...places.map((p) => [p[0], p[1], 0]), ...(a.over && !a.lead ? [] : FAR).map(([dx, dy]) => [ax + dx, ay + dy, 1])].map(([px, py, far]) => [clamp(px - w / 2, 4, W - w - 4), clamp(py, 4, H - h - 4), far]).filter(([x, y]) => !hits(used, x, y, w, h));
    const spot = spots[0]; if (!spot) continue;
    const [x, y, far] = spot; used.push([x, y, w, h]);
    if (far) { g.beginPath(); g.moveTo(ax, ay); g.lineTo(clamp(ax, x + 8, x + w - 8), clamp(ay, y, y + h)); g.strokeStyle = soft; g.lineWidth = 1.2; g.globalAlpha = .7; g.stroke(); }
    g.globalAlpha = a.over ? .72 : .94; box(x, y, w, h, 7, paper, a.kind === "wait" && !a.over ? col.wait : null, 2); g.globalAlpha = a.over && !a.lead ? .75 : 1;
    text(a.name, x + w / 2, y + 11, 14, ink, true); ls.forEach((l, i) => text(l, x + w / 2, y + 27 + i * 15, 12.5, soft)); g.globalAlpha = 1;
  }
  names = [];
}
// Someone who moves: goes to `to` along `via` when the key changes, and says how far it has got.
function mover(store, a, key, to, via, speed) {
  let m = store.get(a.id);
  if (!m) store.set(a.id, m = { x: to.x, y: to.y, key, path: null, dir: 1 });
  if (m.key !== key) { m.key = key; const pts = [{ x: m.x, y: m.y }, ...(via || []), to]; let len = 0; for (let i = 1; i < pts.length; i++) len += Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y);
    m.path = still || len < 2 ? null : { pts, len, t0: T, dur: clamp(len / (speed || 330), .35, 2.6) }; if (!m.path) { m.x = to.x; m.y = to.y; } }
  if (still) m.path = null;
  if (m.path) {
    const u = clamp((T - m.path.t0) / m.path.dur, 0, 1); let d = ease(u) * m.path.len; const pts = m.path.pts; pts[pts.length - 1] = to;
    for (let i = 1; i < pts.length; i++) { const l = Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y); if (d <= l || i === pts.length - 1) { const k = l ? Math.min(1, d / l) : 1; const nx = mix(pts[i - 1].x, pts[i].x, k); if (Math.abs(nx - m.x) > .15) m.dir = nx > m.x ? 1 : -1; m.x = nx; m.y = mix(pts[i - 1].y, pts[i].y, k); break; } d -= l; }
    m.u = u; if (u >= 1) m.path = null;
  } else { m.x = to.x; m.y = to.y; m.u = 1; }
  return m;
}

// A base with a room for each kind of work. Where an agent stands is what it is doing, and nothing moves that did not happen: a
// paper flies when work is handed over, a changed file rides through the scanner when a check runs.
const BASE = (() => {
  const U = 54, LONG = 10.3, DEEP = 7.3, GAP = .45, BELT = .42, BOX = .36, OX = 516, OY = 86;
  const iso = (x, y, z) => ({ x: OX + (x - y) * U, y: OY + (x + y) * U * .47 - (z || 0) * U });
  // column, row, name, colour
  const ROOMS = { desk: [0, 0, "Planning", "#7c5cff"], look: [1, 0, "Library: reading files", "#3b82f6"], web: [2, 0, "Radio: the web", "#0f9d8a"], done: [0, 1, "Lounge: finished", "#6b7a8c"], change: [1, 1, "Workshop: changing files", "#e08a13"], run: [2, 1, "Lab: running commands", "#d6457f"] };
  const SPOTS = [[.4, .6], [.9, .66], [.12, .84], [.82, .98], [.46, .97], [.66, .62], [.1, .6], [.3, .74], [.62, .8]], SEATS = [.18, .39, .6, .81, .24, .46, .68, .88, .1];      // four on the sofa, the others in front of it
  const at = new Map(), glow = {}, share = { c: [1, 1, 1], r: [1, 1] }, R = {};
  let last = 0, count = {};
  const path = (pts) => { g.beginPath(); for (const p of pts) { const s = iso(...p); g.lineTo(s.x, s.y); } g.closePath(); };
  const quad = (x, y, w, d, z, fill, line) => { path([[x, y, z], [x + w, y, z], [x + w, y + d, z], [x, y + d, z]]); if (fill) { g.fillStyle = fill; g.fill(); } if (line) { g.strokeStyle = line; g.lineWidth = 1.5; g.stroke(); } };
  const shades = new Map(), shade = (c, k) => { const key = c + k; if (!shades.has(key)) { const n = parseInt(c.slice(1), 16), f = (v) => Math.round(clamp(k < 0 ? v * (1 + k) : v + (255 - v) * k, 0, 255)); shades.set(key, `rgb(${f(n >> 16)},${f(n >> 8 & 255)},${f(n & 255)})`); } return shades.get(key); };
  function block(x, y, w, d, h, c, z = 0) {
    const f = (pts, k) => { path(pts); g.fillStyle = shade(c, k); g.fill(); };
    f([[x, y + d, z], [x + w, y + d, z], [x + w, y + d, z + h], [x, y + d, z + h]], -.14); f([[x + w, y, z], [x + w, y + d, z], [x + w, y + d, z + h], [x + w, y, z + h]], -.3); f([[x, y, z + h], [x + w, y, z + h], [x + w, y + d, z + h], [x, y + d, z + h]], .22);
  }
  // Rooms with several agents in them grow, and the others make way.
  function layout(dt) {
    const need = (k) => 1 + .24 * Math.min(4, Math.max(0, (count[k] || 0) - 1)), k = still ? 1 : 1 - Math.exp(-dt * 1.6); let moving = false;
    const grow = (now, want) => now.forEach((v, i) => { if (Math.abs(want[i] - v) > .004) { now[i] = v + (want[i] - v) * k; moving = true; } else now[i] = want[i]; });
    const names = Object.keys(ROOMS), most = (axis, i) => Math.max(...names.filter((n) => ROOMS[n][axis] === i).map(need));
    grow(share.c, [0, 1, 2].map((i) => most(0, i))); grow(share.r, [0, 1].map((i) => most(1, i)));
    const cut2 = (list, all) => { const sum = list.reduce((p, q) => p + q), free = all - GAP * (list.length - 1); let from = 0; return list.map((v) => { const size = v / sum * free, x = from; from += size + GAP; return [x, size]; }); };
    const cs = cut2(share.c, LONG), rs = cut2(share.r, DEEP);
    for (const n of names) { const [x, w] = cs[ROOMS[n][0]], [y, d] = rs[ROOMS[n][1]]; R[n] = { x, y, w, d }; }
    return moving;
  }
  // The way out of a room to the corridor between the two rows.
  const door = (room, x, y) => { const r = R[room], hall = R.done.y - GAP / 2, side = (room === "run" ? R.run.x : R.look.x) - GAP / 2; return ROOMS[room][1] ? [iso(side, y), iso(side, hall)] : [iso(clamp(x, r.x, r.x + r.w), hall)]; };
  const arc = (a, b, u, high) => ({ x: mix(a.x, b.x, u), y: mix(a.y, b.y, u) - Math.sin(u * Math.PI) * high });
  const sheet = (x, y, turn, c) => { g.save(); g.translate(x, y); g.rotate(turn); box(-8, -10, 16, 20, 2, "#fff", c, 1.6); g.fillStyle = c; for (const ly of [-5, -1, 3]) g.fillRect(-5, ly, ly > 2 ? 6 : 10, 1.8); g.restore(); };
  const book = (x, y, c, flip) => { g.save(); g.translate(x, y); g.fillStyle = c; g.fillRect(-11, -7, 22, 14); g.fillStyle = "#fff"; g.fillRect(-9.5, -6, 9, 11.5); g.fillRect(.5, -6, 9, 11.5); g.fillStyle = "#c9d4e2"; for (const ly of [-3, 0, 3]) { g.fillRect(-8, ly, 6, 1.2); g.fillRect(2, ly, 6, 1.2); } if (flip !== null) { const k = Math.cos(flip * Math.PI); g.fillStyle = "#eef3f9"; g.beginPath(); g.moveTo(0, -6); g.lineTo(9 * k, -8); g.lineTo(9 * k, 3.5); g.lineTo(0, 5.5); g.fill(); } g.restore(); };
  const COVERS = ["#3b82f6", "#e0559a", "#f2a516", "#0f9d8a"], cover = (key) => COVERS[String(key).length % 4];
  const arm = (x, y, hx, hy) => { g.beginPath(); g.moveTo(x, y); g.lineTo(hx, hy); g.stroke(); };

  // One agent. The hands work while a call is open, and for a moment after a short one so that it can be seen.
  function person(a, m, t, party) {
    const s = a.lead ? 1.5 : 1.3, walk = m.u < 1 && !still, over = a.over && !a.lead, seat = over && !walk, live = !still && !a.over, busy = live && !walk && (a.open.length > 0 || T - a.at < 1.4), h = a.model ? modelHue(a.model) : "#8895a5", go = walk ? Math.sin(t * 13 + a.i) : 0;
    const rise = still || a.lead ? 1 : clamp((T - a.start) / .8, 0, 1), jump = party ? Math.abs(Math.sin(t * 7 + a.i)) * 11 : 0, sad = T - (a.oops || -9) < .7 && !still ? Math.sin(t * 40) * 2.2 : 0;
    if (rise < 1) { g.globalAlpha = .55 * (1 - rise); g.fillStyle = h; g.beginPath(); g.moveTo(m.x - 17, m.y); g.lineTo(m.x - 26, m.y - 150); g.lineTo(m.x + 26, m.y - 150); g.lineTo(m.x + 17, m.y); g.fill(); g.globalAlpha = 1; }
    g.save(); g.translate(m.x + sad, m.y); g.globalAlpha = .2 * rise; g.beginPath(); g.ellipse(0, 0, 14 * s, 5.5 * s, 0, 0, 7); g.fillStyle = "#000"; g.fill();
    g.scale(s * m.dir, s * (.4 + .6 * ease(rise))); g.globalAlpha = (over ? .85 : 1) * rise;
    if (seat) { box(-9, -5, 7, 5, 2.5, "#3a4657"); box(3, -5, 7, 5, 2.5, "#3a4657"); } else { box(-7 + go * 4, -9 - Math.max(0, go) * 3, 5.5, 9, 2.5, "#3a4657"); box(2 - go * 4, -9 - Math.max(0, -go) * 3, 5.5, 9, 2.5, "#3a4657"); }
    const y = (seat ? 5 : 0) - jump + (walk ? -Math.abs(go) * 2.4 : live ? Math.sin(t * 2.4 + a.i) * .7 : 0), beat = busy ? Math.sin(t * 9 + a.i) : 0, kind = walk ? "walk" : a.over ? "" : a.kind;
    g.lineCap = "round"; g.lineWidth = 4.6; g.strokeStyle = shade(h.length === 7 ? h : "#8895a5", -.22);
    if (kind === "look" || kind === "web") arm(-8, -21 + y, 0, -15 + y); else if (jump) arm(-8, -22 + y, -15, -33 + y); else arm(-8, -21 + y, -13 + go * 3, -12 + y);
    box(-10.5, -28 + y, 21, 21, 8, h); box(-4, -20 + y, 8, 6, 2, "rgba(255,255,255,.35)");
    g.strokeStyle = shade(h.length === 7 ? h : "#8895a5", -.08); let top = null;
    if (kind === "change") { const k = -1.5 + Math.abs(beat) * 1.25, hx = 9 + Math.cos(k) * 12, hy = -20 + y + Math.sin(k) * 12; arm(8, -21 + y, hx, hy); g.save(); g.translate(hx, hy); g.rotate(k + 1.3); g.lineWidth = 2.6; g.strokeStyle = "#8a6237"; arm(0, 0, 0, -13); box(-6, -18, 12, 7, 2, "#5b6b80"); g.restore(); if (busy && Math.abs(beat) > .86) for (let i = 0; i < 4; i++) ball(27 + i * 4 - (i % 2) * 5, -13 + y - i * 3 + (i % 2) * 7, 1.9, "#ffc13d"); }
    else if (kind === "look") { arm(8, -21 + y, 12, -15 + y); top = () => book(6, -17 + y, cover(a.target), busy ? (t * 1.5 + a.i * .3) % 1 : null); }
    else if (kind === "run") { arm(8, -21 + y, 16, -16 + y + beat * 2); top = () => { box(8, -20 + y, 18, 13, 2.5, "#1d2a3a", "#8fa0b5", 1.3); g.fillStyle = "#6ee7a8"; for (let i = 0; i < 3; i++) g.fillRect(11, -17 + y + i * 3.4, 4 + ((busy ? Math.floor(t * 6) : 0) + i * 3 + a.i) % 4 * 2.5, 1.6); }; }
    else if (kind === "web") { arm(8, -21 + y, 9, -34 + y); top = () => { g.strokeStyle = "#1d2a3a"; g.lineWidth = 2.6; g.beginPath(); g.arc(0, -40 + y, 12.5, Math.PI * 1.02, -.06); g.stroke(); box(-15, -42 + y, 5, 10, 2.5, "#1d2a3a"); box(10, -42 + y, 5, 10, 2.5, "#1d2a3a"); }; }
    else if (kind === "wait") arm(8, -22 + y, 15 + Math.sin(t * 7) * (still ? 0 : 3.5), -40 + y);
    else if (kind === "team") { arm(8, -21 + y, 15, -20 + y); top = () => sheet(19, -24 + y + beat, .12, h); }
    else if (jump) arm(8, -22 + y, 15, -33 + y);
    else arm(8, -21 + y, 14 - go * 3, -13 + y);
    const look = walk || !live ? 0 : Math.sin(t * .7 + a.i * 2) * 1.8, blink = live && (t * .3 + a.i * .37) % 1 < .025;
    box(-11.5, -48 + y, 23, 19, 7.5, "#eef3f9", "#3a4657", 1.4); box(-6 + look * .5, -43 + y, 15, 9, 4.5, "#1d2a3a");
    if (blink || seat) { g.fillStyle = "#7fe3ff"; g.fillRect(-2.6 + look, -39 + y, 4, 1.4); g.fillRect(3.4 + look, -39 + y, 4, 1.4); } else { ball(-.6 + look, -38.5 + y, 1.9, "#7fe3ff"); ball(5.4 + look, -38.5 + y, 1.9, "#7fe3ff"); }
    g.strokeStyle = "#3a4657"; g.lineWidth = 1.6; arm(0, -48 + y, 0, -54 + y); ball(0, -56 + y, 3, a.over ? (a.ok ? col.good : col.bad) : h);
    if (a.lead) { box(-14, -51 + y, 28, 5, 2.5, col.honey); box(-8.5, -57 + y, 17, 7.5, 3.5, col.honey); }
    if (top) top();
    if (walk && a.touched.size) { const c = [...a.touched.values()].pop() === "changed"; if (c) box(9, -27 + y, 12, 11, 2, col.honey2, "#a3701a", 1.2); else { g.fillStyle = cover(a.target); g.fillRect(9, -26 + y, 5, 12); } }
    g.restore();
    if (kind === "think" && live) for (let i = 0; i < 3; i++) { g.globalAlpha = .35 + .6 * Math.max(0, Math.sin(t * 4 - i * .9)); ball(m.x + 20 * s + i * 8, m.y - 47 * s - i * 3, 2.6 + i * .7, h); } g.globalAlpha = 1;
  }

  return {
    key: "<b>How to read it.</b> Each figure is an agent, in the colour of its model; the one with the helmet leads. The room it stands in is what it is doing, and a room with several agents in it grows. A paper that flies from one agent to another is work being handed over, or a report coming back. Each box in the workshop is a changed file. When a check runs, the boxes ride through the scanner: they reach the shelf behind it only if the check passed, and return to the bench if it failed or if the file is changed again. The big lamp on the scanner is green only when the proof card is: checks passed, and every changed file has been through one. The small lamps are the latest commands. Point at a box to see which file it is.",
    rooms: R,
    reset() { at.clear(); last = 0; count = {}; },
    // Answers whether something is still on its way, so that the page knows to draw the next frame at once.
    draw(w, t, lamp) {
      const dt = last ? clamp(T - last, 0, .25) : 9; last = T;
      const all = cast(w), files = [...w.files.values()], read = files.filter((f) => f.read), changed = files.filter((f) => f.changed), runs = w.runs.slice(-6), scan = w.runs.some((r) => r.check && r.state === "run");
      const tint = (c) => shade(c, col.dark ? -.72 : .84), fx = still ? [] : w.fx.filter((e) => T - e.at < 3 && T >= e.at), since2 = (kind) => { const e = fx.filter((x) => x.kind === kind).pop(); return e ? T - e.at : 99; };
      for (const e of fx) if (e.kind === "oops" && w.agents.has(e.who)) w.agents.get(e.who).oops = e.at;
      // who is where: an agent keeps its place while it stays in a room
      const taken2 = {}; count = {}; for (const a of w.agents.values()) if (!all.includes(a)) { a.room = ""; a.pos = null; at.delete(a.id); }      // out of the picture: its place is free
      for (const a of all) { const room = a.over && !a.lead ? "done" : ROOMS[a.kind] && a.kind !== "done" ? a.kind : "desk"; if (a.room !== room) { a.room = room; a.spot = -1; } count[room] = (count[room] || 0) + 1; if (a.spot >= 0) (taken2[room] = taken2[room] || new Set()).add(a.spot); }
      for (const a of all) if (a.spot < 0) { const used = taken2[a.room] = taken2[a.room] || new Set(); let i = 0; while (used.has(i)) i++; a.spot = i; used.add(i); }
      let moving = layout(dt) || fx.length > 0;

      // ---- the building
      quad(-.35, -.35, LONG + .7, DEEP + .7, -.12, col.wall); quad(-.35, -.35, LONG + .7, DEEP + .7, 0, col.ground);
      const wall = col.dark ? ["#2c3848", "#26313f", "#465468"] : ["#f3f6fb", "#e6ecf4", "#cfd9e6"];
      const face = (pts, c) => { path(pts); g.fillStyle = c; g.fill(); }, A = -.35, B = LONG + .35, C = DEEP + .35, TOP = 1.28;
      face([[A, A, 0], [B, A, 0], [B, A, TOP], [A, A, TOP]], wall[0]); face([[A, A, 0], [A, C, 0], [A, C, TOP], [A, A, TOP]], wall[1]); g.strokeStyle = wall[2]; g.lineWidth = 5; g.lineJoin = "round"; { const p = [iso(A, C, TOP), iso(A, A, TOP), iso(B, A, TOP)]; g.beginPath(); p.forEach((q) => g.lineTo(q.x, q.y)); g.stroke(); }
      const side = (x, y, w2, z, h2, c) => face([[x, y, z], [x + w2, y, z], [x + w2, y, z + h2], [x, y, z + h2]], c);
      const signs = [], busy = new Set(all.filter((a) => !a.over).map((a) => a.room));
      for (const [k, [, row, name, c]] of Object.entries(ROOMS)) {
        const r = R[k], on = busy.has(k) ? 1 : 0, v = glow[k] = still || dt > 5 ? on : (glow[k] || 0) + (on - (glow[k] || 0)) * (1 - Math.exp(-dt * 5));
        quad(r.x, r.y, r.w, r.d, .01, tint(c)); if (v > .02) { g.globalAlpha = v * .2; quad(r.x, r.y, r.w, r.d, .01, c); g.globalAlpha = 1; } quad(r.x, r.y, r.w, r.d, .01, null, on ? c : col.wall);
        const p = row ? iso(r.x + r.w / 2, r.y + r.d + .2) : iso(r.x + r.w * (k === "web" ? .36 : .55), -.23, 1.02); signs.push([name, p.x, p.y, c, on]);
      }
      const { desk, look, web, done, change, run } = R;
      // Planning: a table, and a note on the wall for every agent on the task, with a tick when it is finished
      block(desk.x + .9, desk.y + .5, desk.w - 1.5, .5, .42, "#b28a5e");
      [...w.agents.values()].slice(-12).forEach((a, i) => { const y0 = desk.y + 1.35 + (i % 6) * .4, z = i > 5 ? .3 : .72; path([[-.22, y0, z], [-.22, y0 + .32, z], [-.22, y0 + .32, z + .32], [-.22, y0, z + .32]]); g.fillStyle = a.model ? modelHue(a.model) : "#8895a5"; g.fill(); if (a.over) { const p = iso(-.22, y0 + .16, z + .16); (a.ok ? tick : cross)(p.x, p.y, 7, "#fff"); } });
      // Library: a book for every file that was read
      block(look.x + .15, look.y + .08, look.w - .3, .34, 1.0, "#b08d64"); for (const z of [.07, .54]) side(look.x + .22, look.y + .42, look.w - .44, z, .4, "#6f5538"); const row = Math.max(5, Math.floor((look.w - .5) / .2));
      read.slice(-row * 2).forEach((f, i) => { side(look.x + .26 + (i % row) * .2, look.y + .42, .15, i < row ? .54 : .07, .3 + f.name.length % 3 * .03, cover(f.key)); });
      // Radio
      const dish = iso(web.x + web.w - .75, web.y + .5, 1.2), hear = busy.has("web") && !still; block(web.x + web.w - 1, web.y + .25, .5, .5, .5, "#8795a8");
      g.strokeStyle = col.soft; g.lineWidth = 4; arm(dish.x, dish.y + 42, dish.x, dish.y); g.save(); g.translate(dish.x, dish.y); g.rotate(-.5 + (hear ? Math.sin(t * 1.4) * .32 : .1)); g.beginPath(); g.ellipse(0, 0, 27, 11, 0, 0, 7); g.fillStyle = "#dfe8f3"; g.fill(); g.strokeStyle = "#7d8da1"; g.lineWidth = 2; g.stroke(); arm(0, 0, 4, -15); ball(4, -16, 3, ROOMS.web[3]); g.restore();
      if (hear) for (let i = 0; i < 3; i++) { const u = 1 - (t * .7 + i / 3) % 1; g.globalAlpha = 1 - u; g.beginPath(); g.arc(dish.x + 6, dish.y - 12, 12 + u * 42, -2.2, -.7); g.strokeStyle = ROOMS.web[3]; g.lineWidth = 3; g.stroke(); g.globalAlpha = 1; }
      // Lounge
      block(done.x + .3, done.y + .3, done.w - .6, .25, .75, "#7d8da1"); block(done.x + .3, done.y + .55, done.w - .6, .45, .3, "#93a2b5");

      // ---- the workshop, the belt and the scanner: one line that a changed file travels along
      const by0 = change.y + .5, benchX = change.x + .2, benchW = change.w - .4, scanX = run.x + .5, shelfX = run.x + 1.15, shelfW = run.w - 1.35, bed = .38;
      block(run.x + .15, run.y + .06, run.w - .3, .16, 1.3, "#8a99ad"); side(run.x + .24, run.y + .22, run.w - .48, .92, .3, "#26313f");
      runs.forEach((r, i) => { const p = iso(run.x + 1.05 + i * Math.min(.36, (run.w - 1.4) / 5), run.y + .22, 1.07), c = { ok: col.good, bad: col.bad, left: "#aab6c5", part: col.wait }[r.state] || col.honey, pop = still || !r.end ? 1 : 1 + Math.max(0, .5 - (T - r.end)) * 1.6; if (r.state === "run" && !still) { g.globalAlpha = .3 + .3 * Math.sin(t * 7); ball(p.x, p.y, 13, c); g.globalAlpha = 1; } ball(p.x, p.y, 7.5 * pop, c); if (r.state === "ok") tick(p.x, p.y, 7, "#fff"); if (r.state === "part") tick(p.x, p.y, 7, "#241a02"); if (r.state === "bad") cross(p.x, p.y, 7, "#fff"); if (r.state === "left") text("?", p.x, p.y + .5, 11, "#17202c", true); });
      block(benchX, by0, benchW, BELT, bed, "#b28a5e"); block(benchX + benchW, by0, shelfX - benchX - benchW, BELT, bed, "#46546a");
      const run2 = scan && !still ? t * .9 % .3 : 0; g.strokeStyle = "#8a9ab0"; g.lineWidth = 2; for (let x = benchX + benchW + run2; x < shelfX - .02; x += .3) { const p = iso(x, by0 + .04, bed), q = iso(x, by0 + BELT - .04, bed); arm(p.x, p.y, q.x, q.y); }
      block(shelfX, by0, shelfW, BELT, bed, "#4c8f6a");
      // where each box belongs now; it goes there at its own pace
      const ready = changed.filter((f) => f.checked).slice(-12), open = changed.filter((f) => !f.checked).sort((p, q) => p.since - q.since).slice(-12), fit = (wide) => Math.max(2, Math.floor((wide - .06) / .44)), n1 = fit(benchW), n2 = fit(shelfW), dest = new Map();
      open.forEach((f, i) => dest.set(f, scan ? [scanX - BOX / 2 - (open.length - 1 - i) * Math.min(.44, (scanX - BOX / 2 - benchX) / open.length), bed] : [benchX + .06 + (i % n1) * .44, bed + Math.floor(i / n1) * .33]));
      ready.forEach((f, i) => dest.set(f, [shelfX + .06 + (i % n2) * .44, bed + Math.floor(i / n2) * .33]));
      for (const f of changed) { const d = dest.get(f); if (!d) { f.at = null; continue; }
        if (!f.at || still || dt > 5) { f.at = { x: d[0], z: d[1], born: still || dt > 5 ? -9 : T }; continue; }
        const dx = d[0] - f.at.x, dz = d[1] - f.at.z, step = Math.sign(dx) * Math.min(Math.abs(dx), clamp(Math.abs(dx) * 3.4, .25, 2.6) * dt); f.at.x += step; f.at.z += dz * (1 - Math.exp(-dt * 7)); if (Math.abs(dx) > .01 || Math.abs(dz) > .01 || T - f.at.born < .5) moving = true; }
      const boxes = [...dest.keys()].sort((p, q) => p.at.z - q.at.z || p.at.x - q.at.x), shake = since2("fail") < .6 ? Math.sin(t * 45) * .03 : 0, glare = { ok: col.good, bad: col.bad, part: col.wait, run: col.honey, left: "#aab6c5", off: "#8996a6" }[lamp];
      block(scanX - .28, by0 - .12, .56, .1, .85, "#dfe7f1", bed);
      for (const f of boxes) { const k = clamp((T - f.at.born) / .35, .05, 1), size = f.checked ? "#58b27c" : "#f2a516", x = f.at.x + (f.checked ? 0 : shake); block(x, by0 + .04, BOX, .32, .29 * k, size, f.at.z); const p = iso(x + BOX / 2, by0 + .36, f.at.z + .15); f.spot = p; taken.push([p.x - 12, p.y - 14, 30, 26]); if (f.checked) tick(p.x, p.y, 8, "#fff"); }
      if (scan) { const u = still ? .5 : (Math.sin(t * 5) + 1) / 2, x = scanX - .24 + u * .48; g.globalAlpha = .5; path([[x, by0 - .02, bed], [x, by0 + BELT + .02, bed], [x, by0 + BELT + .02, bed + .85], [x, by0 - .02, bed + .85]]); g.fillStyle = col.honey2; g.fill(); g.globalAlpha = 1; }
      block(scanX - .28, by0 + BELT + .02, .56, .1, .85, "#eef3f9", bed); block(scanX - .28, by0 - .12, .56, BELT + .24, .16, "#eef3f9", bed + .85);
      { const p = iso(scanX, by0 + BELT / 2, bed + 1.18), flash = Math.min(since2("pass"), since2("fail"), since2("part")), k = flash < 1.4 ? 1 - flash / 1.4 : lamp === "run" && !still ? .35 + .25 * Math.sin(t * 7) : lamp === "off" ? 0 : .3; if (k > 0) { g.globalAlpha = k * .55; ball(p.x, p.y, 17 + k * 26, glare); g.globalAlpha = 1; } ball(p.x, p.y, 11, glare, "#fff", 2.2); if (lamp === "ok") tick(p.x, p.y, 11, "#fff"); if (lamp === "bad") cross(p.x, p.y, 11, "#fff"); if (lamp === "part") tick(p.x, p.y, 11, "#241a02"); if (lamp === "left") text("?", p.x, p.y + .5, 14, "#17202c", true); taken.push([p.x - 22, p.y - 14, 44, 76]); }

      // ---- the agents
      for (const a of all) {
        const r = R[a.room], rest = a.room === "done", sofa = rest && a.spot % 9 < 4, [sx, sy] = rest ? [SEATS[a.spot % 9], 0] : SPOTS[a.spot % 9], wx = r.x + sx * r.w, wy = r.y + (rest ? sofa ? .86 : 1.75 : .35 + sy * (r.d - .5)), to = iso(wx, wy, sofa ? .3 : 0), had = at.get(a.id), key = a.room + a.spot;
        if (!still && !a.lead && T - a.start < .8) { const d = iso(desk.x + desk.w * .82, desk.y + desk.d * .8); at.set(a.id, { ...d, key: "", dir: 1, u: 1 }); a.pos = at.get(a.id); moving = true; }      // a new agent arrives on the pad in Planning
        else { const from = had && had.room || "desk", same = had && had.room === a.room, m = a.pos = mover(at, a, key, to, !had || same ? [] : [...(had.path || !had.room ? [] : door(from, had.wx, had.wy)), ...door(a.room, wx, wy).reverse()], 250); m.room = a.room; m.wx = wx; m.wy = wy; }
        const m = a.pos, s = a.lead ? 1.5 : 1.3; tag(a, [[m.x, m.y - 60 * s - (a.over && !a.lead ? 20 : 38)], [m.x + 108, m.y - 60], [m.x - 108, m.y - 60], [m.x, m.y + 6], [m.x + 120, m.y - 18]], [m.x - 14 * s, m.y - 58 * s, 28 * s, 60 * s]);
      }
      const joy = since2("party") < 2.6;
      for (const a of [...all].sort((p, q2) => p.pos.y - q2.pos.y)) { person(a, a.pos, t, joy); if (a.kind === "wait" && !a.over) bang(a.pos.x + 30, a.pos.y - 70 + (still ? 0 : -Math.abs(Math.sin(t * 3.5)) * 6), t); }

      // ---- what has just happened
      for (const e of fx) {
        const age = T - e.at, who = w.agents.get(e.who), other = w.agents.get(e.to), a = who && who.pos, b = other && other.pos;
        if ((e.kind === "give" || e.kind === "back") && a && b && age < 1.3) { const u = ease(clamp(age / 1.2, 0, 1)), p = arc({ x: a.x, y: a.y - 42 }, { x: b.x, y: b.y - 42 }, u, 70), c = modelHue((e.kind === "give" ? other : who).model); for (let i = 1; i < 5; i++) { const q = arc({ x: a.x, y: a.y - 42 }, { x: b.x, y: b.y - 42 }, Math.max(0, u - i * .05), 70); g.globalAlpha = .4 - i * .08; ball(q.x, q.y, 6 - i, c); } g.globalAlpha = 1; sheet(p.x, p.y, Math.sin(u * 6) * .35, c); }
        if (e.kind === "book" && a && who.kind === "look" && age < .7) { const i = Math.max(0, read.slice(-row * 2).findIndex((f) => f.key === e.to)), u = ease(age / .7), p = arc(iso(look.x + .33 + (i % row) * .2, look.y + .4, i < row ? .7 : .2), { x: a.x + 6, y: a.y - 18 }, u, 34); g.save(); g.translate(p.x, p.y); g.rotate(u * 5); g.fillStyle = cover(e.to); g.fillRect(-5, -8, 10, 16); g.fillStyle = "#fff"; g.fillRect(3, -7, 1.6, 14); g.restore(); }
        if (e.kind === "oops" && a && age < 1) { g.globalAlpha = 1 - age; for (let i = 0; i < 5; i++) ball(a.x - 14 + i * 7, a.y - 84 - age * 24 - (i % 2) * 7, 5 + age * 5, "#9aa7b7"); g.globalAlpha = 1; }
        if (e.kind === "party" && age < 2.8) for (let i = 0; i < 70; i++) { const r = (n) => { const v = Math.sin(i * 12.9898 + n * 78.233) * 43758.5453; return v - Math.floor(v); }, x = W * (.12 + .76 * r(1)) + Math.sin(age * 3 + i) * 14, y = -30 - r(2) * 160 + age * (190 + r(3) * 150); g.save(); g.translate(x, y); g.rotate(age * (2 + r(4) * 5)); g.globalAlpha = clamp((2.8 - age) * 1.6, 0, 1); g.fillStyle = MODELS[i % MODELS.length]; g.fillRect(-4, -2.5, 8, 5); g.restore(); }
      }
      for (const [s, x, y, c, on] of signs) { g.font = "600 13px system-ui, sans-serif"; const wd = g.measureText(s).width + 20; box(x - wd / 2, y - 12, wd, 24, 12, on ? c : col.surface, c, 1.5); text(s, x, y, 13, on ? "#fff" : col.soft, true); taken.push([x - wd / 2, y - 12, wd, 24]); }
      boards(w, col.surface, col.ink, col.soft); writeNames(col.ink, col.soft, col.surface);
      return moving;
    }
  };
})();
// ---------------------------------------------------------------- the page around the picture
const FIGS = { base: BASE }, STEPS = [["asked", "Asked"], ["look", "Finding out"], ["change", "Changing"], ["check", "Checking"], ["answer", "Finished"]];
const by = (id) => document.getElementById(id), cv = by("fig"), RANGE = 70;
let fig = "", still = REDUCED, playing = null, held = "", root = "", told = new Map(), raf = 0, timer = 0, hover = null, wanted = 0, ended = "", sound = saved("sarathi.sound") === "on", audio = null;
const colours = () => { const s = getComputedStyle(by("figBox")); for (const k of ["surface", "ink", "soft", "line", "accent", "good", "bad", "wait", "honey", "honey2", "ground", "wall"]) col[k] = s.getPropertyValue("--f-" + k).trim(); col.dark = matchMedia("(prefers-color-scheme: dark)").matches; };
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
  const line = (r) => { const p = r.events.filter((e) => e.event === "approval_requested").pop(), x = (p && p.args) || {}, on = x.description || x.command || x.file_path || x.url || (p && p.tool);
    return p && p.permission && waits(r) ? r.agent + " asked for your permission: " + cut(on, 80) : r.agent + " is waiting for your answer"; };
  const text2 = [...new Set(who.filter((r) => !r.asks.some((x) => x.open)).map(line))].slice(-4).map((s) => s + ".").join(" ") + "", box2 = by("figWants");
  const told2 = text2 && text2 + " Answer where it runs."; box2.hidden = !text2; if (box2.textContent !== told2) box2.textContent = told2;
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
  words(); const lamp = lampNow(), told = "Proof card" + { ok: ": passed", bad: ": failed", part: ": look closer", left: ": no result", run: ": checking", off: "" }[lamp]; if (by("figProof").textContent !== told) by("figProof").textContent = told;
  const wide = cv.clientWidth, roll = by("figScroll"); if (wide && !roll.dataset.set) { roll.dataset.set = 1; roll.scrollLeft = (wide - roll.clientWidth) / 2; }      // a narrow screen starts at the middle
 if (!wide || !world.agents.size) return;
  const k = Math.min(2, window.devicePixelRatio || 1) * wide / W, w = Math.round(W * k), hh = Math.round(H * k); if (cv.width !== w || cv.height !== hh) { cv.width = w; cv.height = hh; }
  g = cv.getContext("2d"); g.setTransform(k, 0, 0, k, 0, 0); g.clearRect(0, 0, W, H);
  const moving = FIGS[fig].draw(world, T, lamp);
  // Every frame while someone moves or something has just happened; slower while a call is only open; not at all when nobody works.
  if (still || away()) return;
  const all = [...world.agents.values()], busy = moving || all.some((a) => (a.pos && a.pos.path) || T - a.at < 1.6), work = all.some((a) => !a.over && T - a.at < 1800);
  if (busy) soon(); else if ((work || playing) && !timer) timer = setTimeout(() => { timer = 0; soon(); }, 55);
}
function soon() { if (!raf) raf = requestAnimationFrame(draw); }
function show(name) {
  fig = FIGS[name] ? name : ""; saved("sarathi.figure", name); by("sceneCard").classList.toggle("figs", !!fig); by("sceneCard").classList.remove("picked"); scene.figure = fig ? soon : null; playing = null;
  for (const b of by("figNames").children) b.setAttribute("aria-pressed", String(b.dataset.f === (fig || "wheel")));
  if (fig) { by("figKey").innerHTML = FIGS[fig].key + " A grey <b>?</b> is a check that ended without saying whether it passed. An amber tick is a pass of only part of the tests, or one after the tests themselves were changed. An amber <b>!</b> is an agent waiting for you."; reset(root); soon(); } 
  drawSoon();
}
colours(); matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { colours(); soon(); });
by("figNames").replaceChildren(...[["base", "Base"], ["wheel", "Wheel"]].map(([f, t]) => h("button", { class: "btn", type: "button", "data-f": f, "aria-pressed": "false", onclick: () => show(f) }, t)));
by("figPick").addEventListener("change", () => { if (playing) stopPlay(); held = by("figPick").value; if (!held) { map.run = ""; render(); } soon(); });
by("figReplay").hidden = REDUCED;                           // a replay is motion
by("figReplay").addEventListener("click", () => playing ? stopPlay() : play());
// The proof card is counted on the server, so the page, the terminal and a pull request all say the same.
const STATES = { passed: "\u2713", failed: "\u2717", part: "!", stale: "!", unknown: "?" };
async function cardOf(id) {
  const more = new URLSearchParams(location.search); more.set("run", id);
  try { const r = await fetch("proof.json?" + more); return r.ok ? await r.json() : null; } catch { return null; /* the view was stopped */ }
}
// The card decides the lamp once a check has ended: it knows more than the page, such as a test that was deleted. It is asked again when a
// command has ended or a file has changed, every two seconds at most, and an answer that is no longer the newest is not shown for long. A
// replay that is still under way has only the page's own count, because the card knows the whole task.
let card = { key: "", level: "" }, fetching = false, askedAt = -9, retry = 0, moved = { key: "", at: -9 };
function lampNow() {
  const s = lampOf(world), files = [...world.files.values()]; if (s === "run" || s === "off" || (playing && playing.i < playing.list.length)) return s;
  const key = [root, world.runs.filter((r) => r.state !== "run").length, files.reduce((n, f) => n + f.changed, 0)].join();
  if (moved.key !== key) { if (moved.key.split(",")[0] !== root) card.level = ""; moved = { key, at: T }; }
  if (card.key !== key && !fetching) {
    if (T - askedAt >= 2) { fetching = true; askedAt = T; cardOf(root).then((c) => { card = { key, level: c ? c.level : "gone" }; fetching = false; soon(); }); }
    else if (!retry) retry = setTimeout(() => { retry = 0; soon(); }, 2000 - (T - askedAt) * 1000);
  }
  const level = card.key === key || (card.key.split(",")[0] === root && T - moved.at < .4) ? card.level : "";
  if (level === "good") return files.some((f) => f.changed && !f.checked) ? "off" : "ok";
  return level === "bad" ? "bad" : s === "ok" || (level === "warn" && s === "bad") ? (level === "warn" || level === "none" ? "part" : "left") : s;
}
async function prove() {
  if (!playing) sync();                       // a tab that was in the background has drawn nothing yet
  const box = by("proof"), c = await cardOf(root);
  const list = (title, rows) => rows.length ? h("section", {}, h("h3", {}, title), h("ul", {}, ...rows.map(([mark, words, small, cls]) => h("li", { class: cls || "" }, h("i", { "aria-hidden": "true" }, mark), h("span", {}, words, small ? h("small", {}, " " + small) : ""))))) : "";
  const close = h("button", { class: "btn", type: "button", onclick: () => box.close() }, "Close");
  if (!c) box.replaceChildren(h("header", {}, h("b", { id: "proofVerdict" }, "No proof card"), h("span", {}, "The start of this task is no longer held, or the live view was stopped.")), h("footer", {}, close));
  else {
    const copy = h("button", { class: "btn", type: "button", onclick: async () => { try { await navigator.clipboard.writeText(c.markdown); copy.textContent = "Copied"; } catch { const t = h("textarea", { readonly: "", "aria-label": "The card as text" }); t.value = c.markdown; copy.replaceWith(t); t.select(); } } }, "Copy for a pull request");
    box.replaceChildren(h("header", { class: c.level }, h("b", { id: "proofVerdict" }, c.verdict), h("span", {}, "Asked: " + c.asked)),
      list("Checks", c.checks.length ? c.checks.map((r) => [STATES[r.state], r.name, r.says + (r.runs > 1 ? ", ran " + r.runs + " times" : ""), r.state]) : [["?", "None was seen", "", ""]]),
      list("Still open", c.open.map((x) => ["!", x])), list("Files changed: " + c.files.length, c.files.slice(0, 12).map((f) => ["\u2022", f]).concat(c.files.length > 12 ? [["", "and " + (c.files.length - 12) + " more"]] : [])),
      list("Sent out or deleted", c.sent.slice(0, 8).map((x) => ["\u2022", x])),
      h("footer", {}, h("p", {}, c.agents + (c.agents === 1 ? " agent, " : " agents, ") + (c.minutes ? c.minutes + (c.minutes === 1 ? " minute. " : " minutes. ") : "under a minute. ") + "This says which checks were seen to pass, not that the code is right."), copy, close));
  }
  if (!box.open) box.showModal();
}
by("figProof").addEventListener("click", prove);
const soundShow = () => { by("figSound").textContent = sound ? "Sound on" : "Sound off"; by("figSound").setAttribute("aria-pressed", String(sound)); };
by("figSound").addEventListener("click", () => { sound = !sound; saved("sarathi.sound", sound ? "on" : "off"); if (sound) { audio = audio || new AudioContext(); audio.resume(); ping(true); } soundShow(); });
addEventListener("pointerdown", () => { if (sound && !audio) audio = new AudioContext(); }, { once: true });      // a browser gives sound only after a press
soundShow();
const under = (ev) => { const b = cv.getBoundingClientRect(), x = (ev.clientX - b.left) * W / b.width, y = (ev.clientY - b.top) * W / b.width; return cast(world).filter((a) => a.pos && Math.hypot(a.pos.x - x, a.pos.y - (fig === "base" ? 26 : 0) - y) < 34).sort((p, q) => Math.hypot(p.pos.x - x, p.pos.y - y) - Math.hypot(q.pos.x - x, q.pos.y - y))[0] || null; };
const boxAt = (ev) => { const b = cv.getBoundingClientRect(), x = (ev.clientX - b.left) * W / b.width, y = (ev.clientY - b.top) * W / b.width; return [...world.files.values()].filter((f) => f.changed && f.at && f.spot && Math.hypot(f.spot.x - x, f.spot.y - y) < 15).pop() || null; };
cv.addEventListener("pointermove", (ev) => {
  const a = hover = under(ev), f = a ? null : boxAt(ev), tip = by("tip"); cv.classList.toggle("over", !!a); tip.hidden = !a && !f; if (tip.hidden) return;
  if (f) tip.replaceChildren(h("b", {}, f.name), h("span", {}, "in " + f.folder), h("i", {}, "changed " + f.changed + (f.changed === 1 ? " time, " : " times, ") + (f.checked ? "and a check has passed since" : "not checked since")));
  else tip.replaceChildren(h("b", {}, a.name + (a.over ? (a.ok ? ": finished" : ": stopped") : ": " + a.doing)), h("span", {}, cut(a.task, 160)), h("i", {}, [a.model, a.steps + " turns", a.context ? a.context.toLocaleString() + " tokens in context" : ""].filter(Boolean).join(", ")));
  tip.style.left = Math.min(ev.clientX + 14, window.innerWidth - 340) + "px"; tip.style.top = ev.clientY + 14 + "px";
});
cv.addEventListener("pointerleave", () => { hover = null; by("tip").hidden = true; });
cv.addEventListener("click", (ev) => { const a = under(ev); if (a) choose(a.id); else by("sceneCard").classList.remove("picked"); });
show(saved("sarathi.figure") === "wheel" ? "wheel" : "base");
window.FIGURES = { fold, newWorld, lampOf, lampNow, lines, rooms: BASE.rooms, show, play, get world() { return world; }, get playing() { return playing; }, draw };      // for the tests
})();
"""
