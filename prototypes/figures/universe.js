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
      g.fillStyle = "#070b16"; g.fillRect(0, 0, W, H); glow(250, 120, 420, "#2b2a6b", .45); glow(980, 470, 460, "#0f4a5c", .4); for (const [x, y, r, p] of stars) { g.globalAlpha = calm ? .6 : .4 + .4 * Math.sin(t * 1.3 + p); ball(x, y, r, "#dfe9ff"); } g.globalAlpha = 1;
      const place = new Map(), n = others.length; all.forEach((a) => { const i = others.indexOf(a), rx = a.lead ? 165 : 270 + (i % 3) * 105, want = a.lead ? 2.5 : i * Math.PI * 2 / Math.max(n, 4) + .5; let g2 = angle.get(a.id); if (g2 === undefined) g2 = want; g2 += calm ? 0 : clamp(want - g2, -.012, .012); angle.set(a.id, g2);
        const th = g2 + (calm ? 0 : t * .035); place.set(a.id, { rx, ry: rx * TILT, x: CX + Math.cos(th) * rx, y: CY + Math.sin(th) * rx * TILT, z: Math.sin(th) }); });
      for (const rx of new Set([...place.values()].map((p) => p.rx))) { g.beginPath(); g.ellipse(CX, CY, rx, rx * TILT, 0, 0, 7); g.strokeStyle = "rgba(150,180,240,.2)"; g.lineWidth = 1.2; g.stroke(); }
      const star = () => { glow(CX, CY, 90 + warm * 110, "#ffb43c", .85); const r = 34 + warm * 12 + (calm ? 0 : Math.sin(t * 2) * 1.2), f = g.createRadialGradient(CX - 8, CY - 10, 2, CX, CY, r); f.addColorStop(0, "#fffbe6"); f.addColorStop(.55, "#ffd45e"); f.addColorStop(1, "#ff9a2e"); ball(CX, CY, r, f); text("The task", CX, CY + r + 13, 13.5, "#ffe9b8", true); };
      const lead = all.find((a) => a.lead), P = (id) => id === "star" ? { x: CX, y: CY } : place.get(id);
      for (const a of all) { const s = seen.get(a.id); if (!s) { seen.set(a.id, { over: a.over }); if (!a.lead && !calm && !a.over) comets.push({ from: a.parent, to: a.id, t0: t, c: "#9cc4ff" }); } else if (a.over && !s.over) { s.over = true; if (!calm) comets.push({ from: a.id, to: "star", t0: t, c: a.ok ? "#7df0a8" : "#ff8a80" }); } }
      let sun = false; for (const a of [...all].sort((p, q2) => place.get(p.id).z - place.get(q2.id).z)) {
        const p = place.get(a.id); if (!sun && p.z > 0) { star(); sun = true; } const k = .8 + (p.z + 1) * .16, r = ((a.lead ? 23 : 15) + Math.min(9, a.steps * .8)) * k, h = a.model ? modelHue(a.model) : "#8895a5", busy = !a.over && a.kind !== "think";
        if (!a.over) glow(p.x, p.y, r * (busy ? 2.7 + (calm ? 0 : Math.sin(t * 5 + a.i) * .25) : 1.9), h, busy ? .75 : .4); g.globalAlpha = a.over ? .65 : 1;
        const f = g.createRadialGradient(p.x - r * .4, p.y - r * .5, r * .1, p.x, p.y, r); f.addColorStop(0, "#ffffff"); f.addColorStop(.35, h); f.addColorStop(1, "#141a2e"); ball(p.x, p.y, r, f); if (a.lead) { g.beginPath(); g.ellipse(p.x, p.y, r * 1.75, r * .5, -.3, 0, 7); g.strokeStyle = "#ffe0a0"; g.lineWidth = 3; g.stroke(); } g.globalAlpha = 1;
        const mo = [...a.touched].slice(-6); mo.forEach(([key, how], i) => { const fl = w.files.get(key), th = i * Math.PI * 2 / mo.length + (calm ? 0 : t * .8), mx = p.x + Math.cos(th) * (r + 15), my = p.y + Math.sin(th) * (r + 15) * .75, now = !a.over && a.target === key; ball(mx, my, now ? 6.5 : 4.2, how === "changed" ? (fl && fl.checked ? "#5fe08f" : "#ffc24a") : "#7db4ff", now ? "#fff" : null, 2); });
        tag(a, [[p.x, p.y + r + 20], [p.x, p.y - r - 58], [p.x + r + 95, p.y - 14], [p.x - r - 95, p.y - 14]]);
      }
      if (!sun) star();
      comets = comets.filter((c) => t - c.t0 < 1.5 && t >= c.t0); for (const c of comets) { const a = P(c.from), b = P(c.to); if (!a || !b) continue; const u = ease((t - c.t0) / 1.5); for (let i = 0; i < 12; i++) { const v = Math.max(0, u - i * .018), x = mix(a.x, b.x, v), y = mix(a.y, b.y, v) - Math.sin(v * Math.PI) * 60; g.globalAlpha = 1 - i / 12; ball(x, y, 6 - i * .42, c.c); } g.globalAlpha = 1; }
      writeNames("#f1f5ff", "#b4c2dc", "#0e1527");
    }
  };
})();
