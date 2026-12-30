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
    ball(f.x, f.y, 9.5, col.honey2, col.honey); text(short(f.host, 17), f.x, f.y + 66, 12.5, col.soft);
  }
  function jar(j, t) {
    const w = 38, h = 44, x = j.x - w / 2, y = j.y - h / 2, full = j.state === "run" ? (calm ? .5 : .5 + .34 * Math.sin(t * 2.4)) : 1, c = j.state === "bad" ? col.bad : j.state === "left" ? col.wall : col.honey;
    box(x, y, w, h, 8, col.cell, col.wall, 2); g.save(); g.beginPath(); g.roundRect(x + 2, y + 2, w - 4, h - 4, 6); g.clip(); g.globalAlpha = j.state === "run" ? .75 : .9; g.fillStyle = c; g.fillRect(x, y + h - h * full, w, h * full);
    if (j.state === "run" && !calm) for (let i = 0; i < 3; i++) ball(x + 10 + i * 9, y + h - ((t * 22 + i * 14) % (h * full + 1)), 2.4, "#fff"); g.restore(); g.globalAlpha = 1; box(x + 3, y - 7, w - 6, 8, 3, col.wall);
    if (j.state === "ok") tick(j.x, j.y + 2, 11, "#fff"); if (j.state === "bad") cross(j.x, j.y + 2, 11, "#fff");
    const words = j.what.split(" "); let a = ""; while (words.length && (a + words[0]).length < 15) a += words.shift() + " "; text(short(a || j.what, 15), j.x, j.y + 36, 11.5, col.soft); if (words.length && a) text(short(words.join(" "), 15), j.x, j.y + 50, 11.5, col.soft);
  }
  function bee(a, m, t) {
    const s = a.lead ? 1.6 : a.over && m.u >= 1 ? .62 : 1.25, fly = m.u < 1, work = !fly && !a.over && a.kind !== "think", y = m.y + (calm || a.over ? 0 : Math.sin(t * (fly ? 9 : 3) + a.i) * (fly ? 3 : 2)), h = modelHue(a.model);
    g.save(); g.globalAlpha = .16; g.beginPath(); g.ellipse(m.x, m.y + 21 * s, 13 * s, 3.5 * s, 0, 0, 7); g.fillStyle = col.ink; g.fill(); g.globalAlpha = a.over && !a.lead ? .72 : 1;
    g.translate(m.x, y); g.scale(m.dir * s, s); g.rotate(fly ? -.16 : work && !calm ? Math.sin(t * 13) * .07 + .2 : 0);
    const flap = a.over || calm ? .85 : .5 + .5 * Math.abs(Math.sin(t * (fly ? 34 : 20) + a.i));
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
      for (const h2 of c.heads) { text(short(h2.name, 14), h2.x, h2.y, 13, col.ink, true); taken.push([h2.x - 40, h2.y - 10, 80, 20]); }
      for (const { x, y, r, f } of c.cells.values()) {
        hex(x, y, r - 2); g.fillStyle = col.cell; g.fill(); g.save(); g.clip(); if (f.read) { g.globalAlpha = .28; g.fillStyle = col.honey2; g.fill(); g.globalAlpha = 1; }
        if (f.level > .01) { const top = y + r - f.level * 2 * r + (calm ? 0 : Math.sin(t * 2 + x) * 2 * (1 - f.level) * 3); g.fillStyle = col.honey2; g.fillRect(x - r, top, 2 * r, 2 * r); g.fillStyle = col.honey; g.fillRect(x - r, top + 6, 2 * r, 2 * r); } g.restore();
        const b = working.get(f.key); hex(x, y, r - 2); g.strokeStyle = b ? modelHue(b.model) : f.level > .5 ? col.honey : col.wall; g.lineWidth = b ? 4 : 2; g.stroke();
        g.font = '600 12px system-ui, sans-serif'; const fit = clamp((1.72 * r) / g.measureText(short(f.name, 15)).width, .8, 1); text(short(f.name, 15), x, y + (f.checked ? 7 : 14), 12 * fit, f.level > .5 ? "#2a1c04" : f.read ? col.ink : col.soft, !!f.read || !!f.changed); if (f.checked) { ball(x, y + 27, 9, col.good); tick(x, y + 27, 9, "#fff"); }
      }
      // what the cells and jars mean
      const lx = 1000; box(lx - 24, 16, 212, 158, 10, col.surface, col.line); [["Read", .28, 0], ["Changed", 1, 0], ["Changed, check passed", 1, 1]].forEach(([s2, o, ok], i) => { const y = 38 + i * 28; hex(lx, y, 12); g.fillStyle = col.cell; g.fill(); g.globalAlpha = o; g.fillStyle = o < 1 ? col.honey2 : col.honey; g.fill(); g.globalAlpha = 1; g.strokeStyle = o < 1 ? col.wall : col.honey; g.lineWidth = 1.5; g.stroke(); if (ok) { ball(lx, y, 6.5, col.good); tick(lx, y, 6.5, "#fff"); } text(s2, lx + 22, y, 13, col.ink, false, "left"); });
      [["Command passed", col.honey, tick], ["Command failed", col.bad, cross]].forEach(([s2, c2, f], i) => { const y = 122 + i * 28; box(lx - 8, y - 10, 16, 20, 4, c2); f(lx, y, 7, "#fff"); text(s2, lx + 22, y, 13, col.ink, false, "left"); });
      // the nest: where the lead sits, helpers start and the finished rest
      g.save(); g.translate(NEST.x, NEST.y); for (let i = 0; i < 5; i++) { const rw = [56, 78, 86, 78, 56][i]; box(-rw, -70 + i * 27, rw * 2, 30, 15, i % 2 ? col.honey : col.honey2, null); } g.beginPath(); g.ellipse(0, 24, 25, 21, 0, 0, 7); g.fillStyle = "#4a3110"; g.fill(); g.restore(); text("Nest", NEST.x, NEST.y - 84, 13, col.soft, true);
      for (const f of fl) flower(f, t, working.has(f.host)); for (const j of js) jar(j, t);
      const rest = all.filter((a) => a.over && !a.lead), share = new Map();
      for (const a of all) {
        let to, key = a.kind + a.target; const cell = c.cells.get(a.target), site = fl.find((f) => f.host === a.target), j = js.find((x) => "run" + x.id === a.target);
        const side = (p, dy) => { const n = share.get(a.target) || 0; share.set(a.target, n + 1); return { x: p.x + (n % 2 ? 1 : -1) * 13 * Math.min(n + 1, 2) , y: p.y - dy - Math.floor(n / 2) * 24 }; };
        if (a.over && !a.lead) { const i = rest.indexOf(a); to = { x: 40, y: 318 + i * 24 }; key = "rest"; }
        else if (cell) { to = side(cell, 16); key = cell.f.key; } else if (site) { to = side(site, 26); key = site.host; } else if (j) { to = side(j, 48); key = "j" + j.id; }
        else { to = a.lead ? { x: NEST.x, y: NEST.y + 4 } : { x: NEST.x + 100, y: NEST.y - 40 + (a.i % 4) * 30 }; key = "nest"; }
        const from = at.get(a.id); if (!from && !a.lead) at.set(a.id, { x: NEST.x, y: NEST.y + 24, key: "", dir: 1 }); if (from && from.key !== key) a.carry = from.key.startsWith("j") ? "" : /nest|^$/.test(from.key) ? "" : a.touched.get(from.key) === "changed" ? "" : col.honey2;
        const p = at.get(a.id) || to, mid = { x: (p.x + to.x) / 2, y: Math.min(p.y, to.y) - 26 }, m = mover(at, a, key, to, [mid], 360);
        if (m.path && !calm) { g.setLineDash([2, 7]); g.lineCap = "round"; g.strokeStyle = modelHue(a.model); g.lineWidth = 2; g.globalAlpha = .55; g.beginPath(); m.path.pts.forEach((p2) => g.lineTo(p2.x, p2.y)); g.stroke(); g.setLineDash([]); g.globalAlpha = 1; }
        a.pos = m; const s = a.lead ? 1.6 : 1.25; if (!a.over || a.lead) tag(a, [[m.x, m.y - 30 * s - 32], [m.x + 90, m.y - 22], [m.x - 90, m.y - 22], [m.x, m.y + 24 * s], [m.x + 115, m.y + 12]]);
      }
      for (const a of all) bee(a, a.pos, t); writeNames(col.ink, col.soft, col.surface);
      for (const a of [...rest, ...all.filter((x) => x.lead && x.over)]) { const m = a.pos, x = a.lead ? m.x + 34 : m.x + 26; if (!m.path) { ball(x, m.y, a.lead ? 10 : 7, a.ok ? col.good : col.bad); (a.ok ? tick : cross)(x, m.y, a.lead ? 10 : 7, "#fff"); if (!a.lead) text(short(a.name, 26), x + 13, m.y, 12.5, col.ink, false, "left"); } }
    }
  };
})();
