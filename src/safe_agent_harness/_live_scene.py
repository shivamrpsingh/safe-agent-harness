"""The optional 3D scene of the live view, served as `/scene.js` when someone asks for it.

It runs in the page's own scope: it reads the runs the page already holds and replaces the
page's `drawSoon`. The markup below is fixed text; event text never becomes HTML.
"""

SCENE = r"""
"use strict";
document.head.append(h("style", {}, `#sceneCard { padding-bottom: 12px; }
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

@media (max-width: 900px) { #scene { height: 260px; } .scenehead .hint { margin-left: 0; } }
`));
document.getElementById("sceneSlot").innerHTML = `<div class="card" id="sceneCard">
  <div class="scenehead"><h2>The latest runs around the harness</h2>
    <span class="hint">Drag to turn. Click a run to open it.</span></div>
  <canvas id="scene" tabindex="0" role="img" aria-label="The latest eight runs around the harness. Every run is also listed under its agent."></canvas>
  <div class="legend" aria-label="Legend">
    <span><svg width="14" height="14"><circle cx="7" cy="7" r="5" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>read tool</span>
    <span><svg width="14" height="14"><path d="M7 1.5 12.5 7 7 12.5 1.5 7Z" fill="none" stroke="#f18a59" stroke-width="1.5"/></svg>write tool</span>
    <span><svg width="14" height="14"><path d="M7 1 12.2 4v6L7 13 1.8 10V4Z" fill="none" stroke="#dc3c3d" stroke-width="2"/></svg>irreversible tool</span>
    <span><svg width="14" height="14"><circle cx="7" cy="7" r="5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="3 3" opacity="0.5"/></svg>allowed, not used</span>
    <span><svg width="14" height="14"><circle cx="7" cy="7" r="4" fill="none" stroke="#257de0" stroke-width="1.5" stroke-dasharray="2 2"/></svg>about to run</span>
    <span><svg width="14" height="14"><circle cx="7" cy="7" r="4.5" fill="#257de0"/></svg>running</span>
    <span><svg width="14" height="14"><path d="M4 2v10M10 2v10" stroke="#f18a59" stroke-width="2"/></svg>waiting for approval</span>
    <span><svg width="14" height="14"><circle cx="7" cy="7" r="3.5" fill="none" stroke="#257de0" stroke-width="2"/></svg>replay, not live</span>
  </div>
</div>`;
// ---------------------------------------------------------------- scene
// A small hand-drawn 3D view: the harness in the middle, each agent on a ring around it with
// its tools, and each action travelling along the link to its tool. No library is used.
const SEATS = [0, 4, 2, 6, 1, 5, 3, 7];
const scene = { yaw: 0.55, pitch: 0.6, drag: null, hits: [], raf: 0, css: {} };
const ease = (p) => { p = Math.max(0, Math.min(1, p)); return 1 - Math.pow(1 - p, 3); };
const mix = (a, b, p) => [a[0] + (b[0] - a[0]) * p, a[1] + (b[1] - a[1]) * p, a[2] + (b[2] - a[2]) * p];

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
      const used = r.used[tool.name] || mine.length;     // allowed is not the same as used
      const size = Math.max(5, 0.115 * q.k * born);
      const gap = Math.hypot(q.x - a.x, q.y - a.y) || 1, edge = Math.min(0.9, radius / gap);
      const from = { x: a.x + (q.x - a.x) * edge, y: a.y + (q.y - a.y) * edge };
      q.from = from;
      draws.push({ z: q.z, f: () => {
        ctx.globalAlpha = used ? 1 : 0.4;
        ctx.strokeStyle = C.grid; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(from.x, from.y); ctx.lineTo(q.x, q.y); ctx.stroke();
        if (busy) { ctx.beginPath(); ctx.arc(q.x, q.y, size * 2.1, 0, Math.PI * 2); ctx.fillStyle = C.accent; ctx.globalAlpha = 0.22; ctx.fill(); ctx.globalAlpha = 1; }
        if (!used) ctx.setLineDash([3, 3]);
        shape(tool.risk, q.x, q.y, size);
        ctx.fillStyle = busy ? C.accent : C.surface; ctx.fill();
        ctx.lineWidth = used && tool.risk === "irreversible" ? 2.5 : 1.5;
        ctx.strokeStyle = !used ? C.axis : tool.risk === "irreversible" ? C.critical : tool.risk === "write" ? C.serious : C.axis; ctx.stroke();
        ctx.setLineDash([]); ctx.globalAlpha = 1;
        if (born > 0.9 && mine.length) label(tool.name, q.x, q.y + size + 4, busy ? C.ink : C.ink2, busy);
      } });
      scene.hits.push({ x: q.x, y: q.y, r: size + 6, title: tool.name, body: tool.risk + " tool of " + r.agent + (used ? "" : ": allowed, not used") });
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

    // the hop the diagram is playing now, live or replayed: the same dot, on this run's links
    const hop = flow.hop;
    if (hop && hop.run === r.id) {
      const t = Math.min(1, (performance.now() - hop.t0) / hop.dur), p = hop.back ? 1 - ease(t) : ease(t);
      const tool = hop.key.startsWith("loop>t:") && spots[hop.key.slice(7)];
      const ends = tool ? [tool.from || a, tool] : hop.key.startsWith("h>a:") ? [P(CORE), a] : null;
      draws.push({ z: -95, f: () => {
        ctx.lineWidth = 2; ctx.strokeStyle = C.accent; ctx.fillStyle = hop.replay ? C.surface : C.accent;
        ctx.beginPath();
        if (ends) {
          ctx.arc(ends[0].x + (ends[1].x - ends[0].x) * p, ends[0].y + (ends[1].y - ends[0].y) * p, 4.5, 0, Math.PI * 2);
          ctx.fill();
        } else {                                  // a step inside the loop: the agent pulses, dashed in a replay
          ctx.arc(a.x, a.y, radius + 4 + t * 10, 0, Math.PI * 2); ctx.globalAlpha = 0.6 * (1 - t);
          if (hop.replay) ctx.setLineDash([3, 4]);
        }
        ctx.stroke(); ctx.globalAlpha = 1; ctx.setLineDash([]);
      } });
    }

    // the agent itself
    const o = outcome(r);
    draws.push({ z: a.z - 0.01, f: () => {
      if (sel) { ctx.beginPath(); ctx.arc(a.x, a.y, radius + 5, 0, Math.PI * 2); ctx.strokeStyle = C.accent; ctx.lineWidth = 2; ctx.stroke(); }
      if (running && !REDUCED && !flow.paused && !window.SARATHI_FREEZE) {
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

  // It turns at full rate while something is happening. While the last run is replayed it
  // keeps turning at the same speed on far fewer frames, and with motion off it holds still.
  const moving = shown.some((r) => r.status === "running" || now - (r.tEnd || 0) < 2.5);
  const hop = flow.hop && performance.now() - flow.hop.t0 < flow.hop.dur + 80;
  if (!window.SARATHI_FREEZE && !scene.drag && !flow.paused && (moving || hop)) {
    if (!REDUCED) scene.yaw += moving ? 0.0016 : 0.004;
    if (moving) drawSoon();
    else if (!scene.wait) scene.wait = setTimeout(() => { scene.wait = 0; drawSoon(); }, 42);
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
    if (was && !was.moved) { const s = hit(ev); if (s && s.id) openRun(s.id); }
    drawSoon();
  });
  canvas.addEventListener("pointerleave", () => { tip.hidden = true; });
  canvas.addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowLeft") { scene.yaw -= 0.15; drawSoon(); }
    if (ev.key === "ArrowRight") { scene.yaw += 0.15; drawSoon(); }
  });
})();
drawSoon();
"""
