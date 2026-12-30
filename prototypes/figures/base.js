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
    const s = a.lead ? 1.22 : 1, walk = m.u < 1 && !calm, busy = !walk && !a.over && a.kind !== "think" && !calm, h = a.model ? modelHue(a.model) : "#8895a5", step = walk ? Math.sin(t * 14) * 4 : 0;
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
      const dark = matchMedia("(prefers-color-scheme: dark)").matches, tint = (c) => shade(c, dark ? -.72 : .84);
      quad(-.7, -.6, 11.2, 9, -.1, col.wall); quad(-.7, -.6, 11.2, 9, 0, col.ground);
      const signs = []; for (const [k, [x, y, name, c]] of Object.entries(ROOMS)) { const on = k === "desk" ? busy.has("think") || busy.has("team") : busy.has(k), d = k === "done" ? 1.7 : 3; quad(x, y, 3, d, .02, tint(c), on ? c : col.wall); const p = iso(x + 1.5, y + (k === 'done' ? d : .1), k === 'done' ? -.25 : 1.42); signs.push([name, p.x, p.y, c, on]); }
      block(3.6, .1, 2.8, .35, 1.0, "#9a7b57"); read.slice(-14).forEach((f, i) => block(3.7 + (i % 7) * .38, .3, .24, .2, .34, ["#3b82f6", "#e0559a", "#f2a516", "#0f9d8a"][f.name.length % 4], .08 + (i > 6 ? 0 : .5)));
      block(7.5, .3, .5, .5, .5, "#8795a8"); { const p = iso(7.75, .55, 1.2), r = busy.has("web") && !calm ? t * 1.6 : .4; g.strokeStyle = col.soft; g.lineWidth = 4; g.beginPath(); g.moveTo(p.x, p.y + 42); g.lineTo(p.x, p.y); g.stroke(); g.save(); g.translate(p.x, p.y); g.rotate(-.5 + Math.sin(r) * .3); g.beginPath(); g.ellipse(0, 0, 26, 11, 0, 0, 7); g.fillStyle = "#dfe8f3"; g.fill(); g.strokeStyle = "#7d8da1"; g.lineWidth = 2; g.stroke(); g.restore(); if (busy.has("web") && !calm) for (let i = 0; i < 3; i++) { const u = (t * .8 + i / 3) % 1; g.globalAlpha = 1 - u; g.beginPath(); g.arc(p.x + 8, p.y - 12, 12 + u * 40, -2, -.7); g.strokeStyle = ROOMS.web[3]; g.lineWidth = 2.5; g.stroke(); g.globalAlpha = 1; } }
      block(.5, 2.95, 1.5, .5, .5, "#b28a5e"); block(3.75, 3.8, 2.5, .6, .45, "#b28a5e"); block(7.2, 3.7, 2.6, .4, 1.05, "#5b6b80");
      runs.forEach((r, i) => { const p = iso(7.42 + i * .42, 4.1, .72), c = r.state === "ok" ? col.good : r.state === "bad" ? col.bad : r.state === "left" ? col.wall : col.honey; if (r.state === "run" && !calm) { g.globalAlpha = .3 + .3 * Math.sin(t * 7); ball(p.x, p.y, 13, c); g.globalAlpha = 1; } ball(p.x, p.y, 7.5, c); if (r.state === "ok") tick(p.x, p.y, 7, "#fff"); if (r.state === "bad") cross(p.x, p.y, 7, "#fff"); });
      changed.forEach((f, i) => { const x = 3.85 + (i % 3) * .82, z = .45 + (i > 2 ? .42 : 0); block(x, 3.9, .6, .42, .36 * f.level + .02, "#f2a516", z); const p = iso(x + .3, 4.32, z + .2); if (f.checked && f.level > .8) { ball(p.x, p.y, 7, col.good); tick(p.x, p.y, 7, "#fff"); } });
      block(.4, 6.35, 1.6, .4, .35, "#7d8da1");
      for (const [s, x, y, c, on] of signs) { g.font = '600 13px system-ui, sans-serif'; const wd = g.measureText(s).width + 20; box(x - wd / 2, y - 12, wd, 24, 12, on ? c : col.surface, c, 1.5); text(s, x, y, 13, on ? '#fff' : col.soft, true); taken.push([x - wd / 2, y - 12, wd, 24]); }
      const n = {}; for (const a of all) { const room = a.over && !a.lead ? "done" : ROOMS[a.kind] && a.kind !== "done" ? a.kind : "desk", i = n[room] = (n[room] ?? -1) + 1, [rx, ry] = ROOMS[room], sx = room === "done" ? [.5, 1.3, 2.1, 2.8, .9, 1.7, 2.5][i % 7] : [1.1, 2.4, 2.6, .5, 1.7, 1.6, 1.8][i % 7], sy = room === "done" ? .95 + (i > 3 ? .5 : 0) : [2.1, 2.5, 1.5, 2.7, 1.9, 2.6, 1.3][i % 7];
        const to = iso(rx + sx, ry + sy), key = room + i, had = at.get(a.id); a.room = room; if (!had && !a.lead) { const d = iso(1.5, 4.6); at.set(a.id, { ...d, key: "", dir: 1 }); } const hall = iso(3.2, 3.3), m = mover(at, a, key, to, had && had.key.replace(/\d+$/, "") === room ? [] : [hall], 230); a.pos = m;
        const s = a.lead ? 1.22 : 1; if (!a.over || a.lead) tag(a, [[m.x, m.y - 62 * s - 34], [m.x + 92, m.y - 48], [m.x - 92, m.y - 48], [m.x, m.y + 6], [m.x + 110, m.y - 14]]); }
      for (const a of [...all].sort((p, q2) => p.pos.y - q2.pos.y)) person(a, a.pos, t); writeNames(col.ink, col.soft, col.surface);
      const newest = [...changed].slice(-3).map((f) => f.name).join(", "); if (newest) text("Changed: " + newest, 24, 572, 13, col.soft, false, "left"); if (runs.length) text("Last command: " + short(runs[runs.length - 1].what, 40), W - 24, 572, 13, col.soft, false, "right");
    }
  };
})();
