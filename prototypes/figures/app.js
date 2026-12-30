const $ = (id) => document.getElementById(id), cv = $("c"), g = cv.getContext("2d"), W = 1200, H = 600;
const FIGS = { hive: HIVE, base: BASE, universe: UNIVERSE }, STEPS = [["asked", "Asked"], ["look", "Finding out"], ["change", "Changing"], ["check", "Checking"], ["answer", "Answered"]];
const q = new URLSearchParams(location.search), calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
let fig = FIGS[q.get("figure")] ? q.get("figure") : "hive", world, clock = 0, next = 0, last = 0, paused = false, live = null, col = {};
const readColours = () => { const s = getComputedStyle(document.documentElement); for (const k of ["bg", "surface", "ink", "soft", "line", "accent", "good", "bad", "honey", "honey2", "ground", "wall", "cell", "sky", "meadow"]) col[k] = s.getPropertyValue("--" + k).trim(); };
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", readColours); readColours();

// ---- shared drawing help
const MODELS = ["#7c5cff", "#0f9d8a", "#e0559a", "#3b82f6", "#b26a1f"], hue = new Map();
const modelHue = (m) => { if (!m) return col.soft; if (!hue.has(m)) hue.set(m, MODELS[hue.size % MODELS.length]); return hue.get(m); };
const ease = (u) => u < .5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2, clamp = (x, a, b) => Math.max(a, Math.min(b, x)), mix = (a, b, u) => a + (b - a) * u;
const ball = (x, y, r, fill, line, lw) => { g.beginPath(); g.arc(x, y, Math.max(0, r), 0, 7); if (fill) { g.fillStyle = fill; g.fill(); } if (line) { g.strokeStyle = line; g.lineWidth = lw || 1.5; g.stroke(); } };
const box = (x, y, w, h, r, fill, line, lw) => { g.beginPath(); g.roundRect(x, y, w, h, r); if (fill) { g.fillStyle = fill; g.fill(); } if (line) { g.strokeStyle = line; g.lineWidth = lw || 1.5; g.stroke(); } };
const text = (s, x, y, size, color, bold, align) => { g.font = (bold ? "600 " : "") + size + "px system-ui, sans-serif"; g.textAlign = align || "center"; g.textBaseline = "middle"; g.fillStyle = color; g.fillText(s, x, y); };
const tick = (x, y, r, color) => { g.beginPath(); g.moveTo(x - r * .5, y); g.lineTo(x - r * .1, y + r * .4); g.lineTo(x + r * .55, y - r * .4); g.strokeStyle = color; g.lineWidth = Math.max(1.6, r * .24); g.lineCap = g.lineJoin = "round"; g.stroke(); };
const cross = (x, y, r, color) => { g.beginPath(); g.moveTo(x - r * .4, y - r * .4); g.lineTo(x + r * .4, y + r * .4); g.moveTo(x + r * .4, y - r * .4); g.lineTo(x - r * .4, y + r * .4); g.strokeStyle = color; g.lineWidth = Math.max(1.6, r * .24); g.lineCap = "round"; g.stroke(); };
// Names are written last, the lead and those at work first, and one that would cover another goes to its next place or is left out.
let names = [], taken = [];
const tag = (a, places, on) => names.push({ a, places, on });
function writeNames(ink, soft, paper) {
  const used = taken; taken = [];
  for (const { a, places } of names.sort((p, q) => p.a.over - q.a.over || q.a.at - p.a.at)) {
    const two = a.over ? "" : short(a.doing, 34); g.font = "600 14px system-ui, sans-serif"; const w1 = g.measureText(a.name).width; g.font = "12.5px system-ui, sans-serif";
    const w = Math.max(w1, two ? g.measureText(two).width : 0) + 14, h = two ? 36 : 21;
    for (const [px, py] of places) {
      const x = clamp(px - w / 2, 4, W - w - 4), y = clamp(py, 4, H - h - 4);
      if (used.some((u) => x < u[0] + u[2] && x + w > u[0] && y < u[1] + u[3] && y + h > u[1])) continue;
      used.push([x, y, w, h]); g.globalAlpha = a.over ? .72 : .92; box(x, y, w, h, 7, paper); g.globalAlpha = a.over && !a.lead ? .75 : 1;
      text(a.name, x + w / 2, y + 11, 14, ink, true); if (two) text(two, x + w / 2, y + 27, 12.5, soft); g.globalAlpha = 1; break;
    }
  }
  names = [];
}
// Someone who moves: goes to `to` along `via` when the key changes, and says how far it has got.
function mover(store, a, key, to, via, speed) {
  let m = store.get(a.id);
  if (!m) store.set(a.id, m = { x: to.x, y: to.y, key, path: null, dir: 1 });
  if (m.key !== key) { m.key = key; const pts = [{ x: m.x, y: m.y }, ...(via || []), to]; let len = 0; for (let i = 1; i < pts.length; i++) len += Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y);
    m.path = calm || len < 2 ? null : { pts, len, t0: clock, dur: clamp(len / (speed || 330), .35, 1.9) }; if (!m.path) { m.x = to.x; m.y = to.y; } }
  if (m.path) {
    const u = clamp((clock - m.path.t0) / m.path.dur, 0, 1); let d = ease(u) * m.path.len; const pts = m.path.pts; pts[pts.length - 1] = to;
    for (let i = 1; i < pts.length; i++) { const l = Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y); if (d <= l || i === pts.length - 1) { const k = l ? Math.min(1, d / l) : 1; const nx = mix(pts[i - 1].x, pts[i].x, k); if (Math.abs(nx - m.x) > .15) m.dir = nx > m.x ? 1 : -1; m.x = nx; m.y = mix(pts[i - 1].y, pts[i].y, k); break; } d -= l; }
    m.u = u; if (u >= 1) m.path = null;
  } else { m.x = to.x; m.y = to.y; m.u = 1; }
  return m;
}

// ---- the page around the picture
function words() {
  const set = (id, s) => { if ($(id).textContent !== s) $(id).textContent = s; };
  set("task", short(world.task || "Waiting for a task", 220)); set("say", world.over && world.answer ? "Answer: " + short(world.answer, 260) : world.said);
  const j = STEPS.map(([k, t]) => (k === world.now ? "now" : world.seen[k] ? "did" : "") + "|" + t).join(); if (words.j !== j) { words.j = j; $("journey").replaceChildren(...STEPS.map(([k, t]) => { const li = document.createElement("li"); li.className = k === world.now ? "now" : world.seen[k] ? "did" : ""; if (k === world.now) li.setAttribute("aria-current", "step"); li.textContent = t; return li; })); }
  const all = [...world.agents.values()].filter((a) => !a.lead), p = all.map((a) => a.name + a.over + a.ok).join(); if (words.p !== p) { words.p = p; $("parts").replaceChildren(...all.slice(-12).map((a) => { const s = document.createElement("span"), i = document.createElement("i"); s.className = a.over ? "" : "on"; i.textContent = a.over ? (a.ok ? "✓ " : "! ") : ""; s.append(i, a.name + (a.over ? "" : " …")); return s; })); }
}
function begin() { clock = 0; next = 0; words.j = words.p = null; Object.values(FIGS).forEach((f) => f.reset()); if (live) { world = newWorld(); for (const e of live.events) if (live.rootOf(e.trace_id) === live.root) fold(world, e, 0); } else world = newWorld(STORY.files); }
function frame(ts) {
  const dt = Math.min(.1, (ts - last) / 1000 || 0); last = ts;
  if (!paused && !document.hidden) {
    clock += dt;
    if (!live) { while (next < STORY.events.length && STORY.events[next].t <= clock) fold(world, STORY.events[next++], clock); if (clock > STORY.length) begin(); }
    draw();
  }
  requestAnimationFrame(frame);
}
function draw() {
  const k = Math.min(2, devicePixelRatio || 1) * cv.clientWidth / W, w = Math.round(W * k), h = Math.round(H * k); if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
  g.setTransform(k, 0, 0, k, 0, 0); g.clearRect(0, 0, W, H); for (const f of world.files.values()) f.level += ((f.changed ? 1 : 0) - f.level) * (calm ? 1 : .05);
  FIGS[fig].draw(world, clock); words();
}
const choose = (f) => { fig = f; FIGS[f].reset(); for (const b of $("figs").children) b.setAttribute("aria-pressed", b.dataset.f === f); $("key").innerHTML = FIGS[f].key; if (world) draw(); };
for (const [k, t] of [["hive", "Beehive"], ["base", "Base"], ["universe", "Universe"]]) { const b = document.createElement("button"); b.textContent = t; b.dataset.f = k; b.onclick = () => choose(k); $("figs").append(b, " "); }
$("pause").onclick = () => { paused = !paused; $("pause").setAttribute("aria-pressed", paused); }; $("again").onclick = begin;

// ---- your own agents, when serve.py stands between this page and the live view
function menu() {
  const roots = live0 ? [...live0.runs.values()].filter((r) => !r.parent || !live0.runs.has(r.parent)).slice(-20).reverse() : [], now = $("src").value || "story";
  $("src").replaceChildren(new Option("Example: the tax bug", "story"), ...roots.map((r) => new Option(short(r.agent + ": " + r.task, 70), r.trace_id))); $("src").value = roots.some((r) => r.trace_id === now) ? now : "story"; $("src").hidden = !roots.length;
}
let live0 = null;
$("src").onchange = () => { const v = $("src").value; live = v === "story" ? null : Object.assign(live0, { root: v }); $("again").hidden = !!live; begin(); };
if (location.protocol.startsWith("http")) fetch("events", { method: "HEAD" }).then((r) => { if (!r.ok) return;
  live0 = { events: [], runs: new Map(), rootOf(id) { let r = this.runs.get(id), n = 0; while (r && r.parent && this.runs.has(r.parent) && n++ < 20) r = this.runs.get(r.parent); return r && r.trace_id; } };
  let t = 0; new EventSource("events").onmessage = (m) => { let e; try { e = JSON.parse(m.data); } catch { return; } for (const x of Array.isArray(e) ? e : [e]) { live0.events.push(x); if (x.event === "run_start") { live0.runs.set(x.trace_id, x); clearTimeout(t); t = setTimeout(() => { menu(); if (q.get("live") && !live) { const r = [...live0.runs.values()].filter((r) => !r.parent).pop(); $("src").value = q.get("live") === "1" ? r.trace_id : q.get("live"); $("src").onchange(); } }, 300); } if (live && live0.rootOf(x.trace_id) === live.root) fold(world, x, clock); } };
}).catch(() => {});
menu(); begin(); choose(fig);
if (q.get("t")) { const to = +q.get("t"); while (clock < to) { clock += 1 / 30; while (next < STORY.events.length && STORY.events[next].t <= clock) fold(world, STORY.events[next++], clock); draw(); } if (q.get("hold")) paused = true; }
requestAnimationFrame(frame);
