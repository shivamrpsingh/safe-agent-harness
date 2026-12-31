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
.start[hidden] { display: none; }
.start input, .start select { font: inherit; color: var(--ink); background: var(--surface);
  border: 1px solid var(--axis); border-radius: 6px; padding: 6px 10px; }
.start input { flex: 1; min-width: 240px; }
.start input:focus-visible, .start select:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.start .msg { align-self: center; color: var(--ink-2); font-size: 12.5px; }
.score { font-variant-numeric: tabular-nums; color: var(--ink-2); font-size: 12.5px; }

@media (max-width: 900px) {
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
.stack { display: grid; gap: 16px; }
body.lite .pulse { animation: none; }
body.lite .agent, body.lite .bar > i { transition: none; }
@media (prefers-reduced-motion: reduce) { .agent, .bar > i { transition: none; } }
/* the layer diagram: one element for each node, kept and moved, so CSS does the motion */
#mapCard { margin-bottom: 16px; overflow-x: auto; }
#mapCard[hidden] { display: none; }
.maphead { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; }
.maphead .hint { color: var(--ink-2); font-size: 12.5px; }
#map { position: relative; height: 444px; min-width: 920px; }
#map svg { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
#map path { fill: none; stroke: var(--axis); stroke-width: 1.25;
  transition: stroke 0.3s, d 0.45s cubic-bezier(0.2, 0.8, 0.2, 1); }
#map path.used, #map path.flow, #map path.focus { stroke: var(--accent-hi); stroke-width: 1.5; }
#map path.live { stroke: var(--accent); stroke-width: 1.5; stroke-dasharray: 4 5; animation: march 0.9s linear infinite; }
#map path.unused { stroke-dasharray: 3 4; opacity: 0.6; }
#map path.call { stroke: var(--accent); stroke-dasharray: 2 4; }
#mapLinks > path { marker-end: url(#arr); }
#mapLinks > path.unused { marker-end: none; }
#map path.skip { stroke: var(--accent-hi); stroke-dasharray: 1 4; }
#map marker path { fill: var(--accent-hi); stroke: none; }
@keyframes march { to { stroke-dashoffset: -9; } }
.band { position: absolute; left: 0; right: 0; border: 1px solid var(--hairline); border-radius: 10px;
  background: color-mix(in srgb, var(--accent) 3%, var(--surface)); box-shadow: 0 1px 3px rgba(0,0,0,0.05); }
.band.core { background: var(--accent-wash); }
.band > span { position: absolute; left: 12px; top: 8px; width: 88px; font-size: 11px; font-weight: 650;
  letter-spacing: 0.04em; text-transform: uppercase; color: var(--ink-2); }
.band > span small { display: block; text-transform: none; letter-spacing: 0; font-weight: 400; }
.mnode { position: absolute; left: 0; top: 0; width: 108px; min-height: 38px; box-sizing: border-box;
  padding: 4px 8px; font: inherit; font-size: 12.5px; line-height: 1.25; text-align: center; color: var(--ink);
  background: var(--surface); border: 1.5px solid var(--axis); border-radius: 9px; animation: appear 0.35s ease-out;
  transition: transform 0.45s cubic-bezier(0.2, 0.8, 0.2, 1), border-color 0.3s, box-shadow 0.3s, opacity 0.3s; }
button.mnode { cursor: pointer; }
button.mnode:hover { box-shadow: 0 3px 10px rgba(0,0,0,0.14); }
button.mnode:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.mnode b, .mnode small { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mnode b { font-weight: 600; }
.mnode small { color: var(--ink-2); font-size: 11px; }
.mnode small:empty, .mnode em:empty { display: none; }
.mnode em { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-style: normal;
            font-size: 10.5px; color: var(--ink-2); letter-spacing: 0.01em; }
.mnode.off { opacity: 0.32; }
.mnode.model, .mnode.core.reader { width: 132px; border-radius: 8px; }
.mnode.core.reader { font-size: 13px; }
/* a model's colour is a dot beside its name: on its pill, on each agent on it, on its lane. Each holds 3:1 on both themes. */
.m0 { --m: #7c5cd6; } .m1 { --m: #0f8c96; } .m2 { --m: #c2478f; } .m3 { --m: #9a6b2f; } .m4 { --m: #64748b; }
.mnode.hue em::before, .mnode.model.hue b::before, .lmodel.hue::before { content: ""; display: inline-block; width: 7px; height: 7px;
  border-radius: 50%; background: var(--m); margin-right: 5px; }
.mnode.ag b { white-space: normal; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; line-height: 1.2;
              overflow-wrap: anywhere; }
.mnode.ag.good { border-color: color-mix(in srgb, var(--good) 35%, var(--axis)); }   /* done is quieter than at work */
.mnode.ag.focus { background: var(--accent-wash); border-width: 2.5px; }   /* told from an agent that is only at work */
#map path.group { fill: color-mix(in srgb, var(--accent) 4%, transparent); stroke: var(--axis); stroke-dasharray: 3 4; }
#map path.tie { stroke: var(--axis); stroke-width: 1.25; }
#mapLinks > path.group, #mapLinks > path.tie { marker-end: none; }
.mnode.model.picked { border-color: var(--accent); background: var(--accent-wash); }
@keyframes appear { from { opacity: 0; } }
#map .bang { position: absolute; width: 40px; height: 40px; margin: -20px 0 0 -20px; border-radius: 50%;
  border: 2px solid var(--accent); pointer-events: none; }
.mnode.core { width: 168px; font-size: 14px; border-color: var(--accent); box-shadow: 0 2px 10px color-mix(in srgb, var(--accent) 30%, transparent); }
.mnode.guard, .mnode.src { border-radius: 999px; }
.mnode.src, .mnode.more { border-style: dashed; }
.mnode.ag { width: 164px; border-radius: 14px; }
.mnode.good { border-color: var(--good); }
.mnode.bad { border-color: var(--critical); }
.mnode.warn { border-color: var(--warning); }
.mnode.focus, .mnode.active, .mnode.run { border-color: var(--accent); }
.mnode.focus, .mnode.active { box-shadow: 0 0 0 3px var(--accent-wash); }
.mnode.wait { border-color: var(--warning); box-shadow: 0 0 0 3px color-mix(in srgb, var(--warning) 25%, transparent); }
.mnode.run::after, .mnode.active::after, .mnode.wait::after { content: ""; position: absolute; inset: -5px;
  border-radius: inherit; border: 2px solid var(--accent); opacity: 0; pointer-events: none;
  animation: halo 1.4s ease-out infinite; }
.mnode.wait::after { border-color: var(--warning); }
@keyframes halo { 0% { opacity: 0.7; transform: scale(0.95); } 100% { opacity: 0; transform: scale(1.07); } }
.mnode.unused { border-style: dashed; color: var(--ink-2); opacity: 0.75; }
.mnode.write.used { border-color: var(--serious); }
.mnode.irreversible.used { border-color: var(--critical); border-width: 2px; }
.mnode.turnlabel { width: auto; min-height: 0; border: 0; border-radius: 6px; padding: 1px 8px; font-size: 11.5px;
  color: var(--ink-2); background: color-mix(in srgb, var(--accent) 3%, var(--surface)); }
.mdot { position: absolute; left: -4px; top: -4px; z-index: 2; width: 8px; height: 8px; border-radius: 50%;
  box-sizing: border-box; background: var(--accent); opacity: 0; will-change: transform, opacity; pointer-events: none; }
.mdot.replay { background: var(--surface); border: 2px solid var(--accent); }   /* hollow: not happening now */
.flownote { margin-left: auto; display: flex; align-items: center; gap: 8px; color: var(--ink-2); font-size: 12.5px; }
.flownote .btn { padding: 2px 10px; font-size: 12px; }
body.lite #map .mnode, body.lite #map .mnode::after, body.lite #map path { transition: none !important; animation: none !important; }
body.still #map .mnode, body.still #map .mnode::after, body.still #map path, body.still .pulse { animation: none !important; }
@media (prefers-reduced-motion: reduce) {
  #map .mnode, #map .mnode::after, #map path { transition: none !important; animation: none !important; }
}
#askBar { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin-bottom: 12px; padding: 8px 12px;
  background: var(--surface); border: 1px solid var(--warning); border-radius: 10px; box-shadow: 0 0 0 1px var(--warning); }
#askBar[hidden] { display: none; }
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
  <div id="askBar" role="status" hidden></div>
  <div class="card" id="mapCard" hidden>
    <div class="maphead"><h2>Layers of the work</h2><span class="hint" id="mapHint"></span>
      <span class="flownote"><span id="flowNote" aria-live="off"></span>
        <button class="btn" id="motionBtn" type="button">Pause motion</button></span></div>
    <div id="map" role="group" aria-label="Layers of the work, top to bottom: who asks, the harness and its guards, the agents, the loop of the run in focus, and its tools">
      <div class="band" style="top:0;height:56px"><span>1 Who asks<small id="mapStage"></small></span></div>
      <div class="band core" style="top:78px;height:64px"><span><i id="mapHubName" style="font-style:normal">2 Harness</i><small id="mapHubSub">guards every step</small></span></div>
      <div class="band" style="top:164px;height:76px"><span>3 Agents</span></div>
      <div class="band" style="top:258px;height:100px"><span>4 Loop<small id="mapLoopOf">of the run in focus</small></span></div>
      <div class="band" style="top:380px;height:64px"><span>5 Tools<small id="mapToolsSub">used and allowed</small></span></div>
      <svg id="mapLinks" aria-hidden="true"><defs><marker id="arr" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L8 4L0 8Z"/></marker></defs></svg>
      <div class="mlayer" role="group" aria-label="Who asks"></div>
      <div class="mlayer" role="group" aria-label="The harness and its guards"></div>
      <div class="mlayer" role="group" aria-label="Agents"></div>
      <div class="mlayer" role="group" aria-label="The loop of the run in focus"></div>
      <div class="mlayer" role="group" aria-label="Its tools"></div>
    </div>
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
  completed: "Completed", budget: "Stopped: a limit was reached", stalled: "Stopped: no progress",
  rate_limited: "Stopped: rate limit reached", disabled: "Stopped: kill switch is on",
  output_rejected: "Stopped: the answer failed a safety check",
  verification_failed: "Stopped: the answer failed verification",
  error: "Stopped: internal error", interrupted: "Stopped: interrupted by you",
  quiet: "Stopped: the session went quiet",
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
              agent: "agent", model: "", via: "", queue: [], env: "", asks: [], evals: [], fallbacks: [],
              parent: "", user: "", used: Object.create(null), lastUse: Object.create(null), turn: 0 };
  runs.set(id, r); order.push(id);
  return r;
}
function row(r, e, kind, text, detail, mono, chip) {
  r.rows.push({ kind, text, detail: detail || "", mono: !!mono, chip: chip || "", turn: r.turn,
                t: Math.max(0, (e.ts || r.t0) - r.t0),
                ev: e.event || "", tool: e.tool || "", risk: e.risk || "", n: r.events.length });   // which event made it, for the 3D scene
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
      r.user = e.user || r.user; r.via = e.source || r.via;    // via: the coding tool a watched run was read from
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
    case "model_routed":                 // the route moved the run to another model
      row(r, e, e.direction === "up" ? "warn" : "info",
          (e.direction === "up" ? "Scaled up to " : e.direction === "down" ? "Scaled down to " : "Started on ") + e.to,
          e.why || ""); break;
    case "route_error":
      row(r, e, "warn", "The model route failed, so the run kept its model", short(e.error || "", 200)); break;
    case "model_skipped":
      row(r, e, "warn", "Model " + e.model + " is paused after repeated failures", "It will be tried again shortly."); break;
    case "tool_retry": case "model_retry":
      row(r, e, "warn", (e.tool ? t : "Model " + e.model) + " did not answer, asking again", short(e.error || "", 200)); break;
    case "tool_skipped":
      row(r, e, "warn", t + " is paused after repeated failures", "It will be tried again shortly."); break;
    case "env_blocked":
      row(r, e, "bad", "Blocked: " + t + " is not available in " + e.env, "The tool did not run.");
      move(r, e, t, "blocked", "Not available in " + e.env); at(r, "gate", "Blocked"); break;
    case "tool_blocked":
      row(r, e, "bad", "Blocked by a rule: " + t, e.reason);
      move(r, e, t, "blocked", e.reason); at(r, "gate", "Blocked"); break;
    case "after_tool_error":
      row(r, e, "warn", "The result of " + t + " was used as it came", e.error); break;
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
      r.asks.push({ id: e.id, kind: e.kind, tool: e.tool || "", args: e.args || {}, undo: e.undo || "", untrusted: !!e.untrusted,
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
      if (e.permission) row(r, e, "wait", "Asked for your permission: " + t, "Answer it where the agent runs.");
      else row(r, e, "wait", t + (e.undo ? " needs a person's approval" : " cannot be undone, so it needs approval"), e.undo ? "To reverse it: " + e.undo : "", false, "irreversible");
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
      if (!(t in r.risks)) { r.risks[t] = e.risk || "read"; r.tools = [...r.tools, { name: t, risk: r.risks[t] }]; }   // a tool nobody declared
      row(r, e, "info", "Running " + t + about(e.args), short(e.args || {}, 220), true, e.risk);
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
  if (r.stop === "budget" && r.reason)     // say which limit, and where it is set
    return { kind: "bad", big: "Stopped: " + r.reason, why: "The work so far is kept. Its limits are set with budget= where the agent is made, "
             + "for example Harness(models, tools, budget=lambda: Budget(max_steps=30))." };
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
let filter = "all", sceneOn = detail !== "lite", focusTurn = null;     // the scene opens with the page, except at "lite"
const turnOpen = new Map();                // turns the reader opened or closed by hand
follow = who === "developer";

function go(change) {                      // a move between levels, animated where the browser can
  const act = () => { map.pin = ""; map.run = ""; change(); render(); };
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
        modelOf(list) ? h("span", { class: "chip", title: "The model it is on: " + modelOf(list) }, mshort(modelOf(list))) : null,
        s.waiting ? h("span", { class: "chip wait" }, s.waiting + " waiting for you") : null),
      bosses.length ? h("span", { class: "why2" }, "Works for " + bosses.join(", ")) : null,
      h("span", { class: "strip", role: "img", "aria-label": "Its latest " + recent.length + " runs, oldest first: "
          + recent.map((r) => LABEL[verdict(r).kind]).join(", ") },
        recent.map((r) => smallIcon(verdict(r).kind, verdict(r).text + ": " + short(r.task, 60)))),
      h("span", { class: "kv" }, kv(String(s.n), s.n === 1 ? "run" : "runs"), kv(String(s.running), "running now"),
        kv(s.rate === null ? "\u2013" : s.rate + "%", "went well"),
        kv(s.tokens.toLocaleString(), "tokens"), watchedAll(list) ? null : kv(money(s.dollars), "spent"),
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
        ? [h("div", { class: "what" }, "Run " + a.tool + (a.undo ? "?" : "? It cannot be undone.")),
           h("div", { class: "why mono", tabindex: "0", "aria-label": "Arguments" }, JSON.stringify(a.args, null, 1)),
           h("div", { class: "why" }, "To reverse it: " + (a.undo || "not stated")),
           a.untrusted ? h("div", { class: "why" }, "Careful: the agent has read text from outside, which may have asked for this.") : null]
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
  const o = outcome(r), v = verdict(r);
  const L = r.limits || {}, deep = who === "developer" || detail === "full";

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
    h("div", { class: "card" }, h("p", { class: "task", style: "margin:0" }, h("b", {}, "Task: "), r.task || "(none)")),
    h("div", { class: "cols", style: "margin-top:0" },
      h("div", { class: "card" }, h("h2", {}, "What happened, turn by turn"), story, table), rail)), story];
}

// ---------------------------------------------------------------- the layer diagram
// Five layers, top to bottom: who asks, the harness, the agents, the loop of the run in
// focus, its tools. A node is one element, made once and then only moved and restyled, so
// CSS animates every change; the dots that travel along the links come from a pool of ten.
const mapBox = document.getElementById("map"), mapSvg = document.getElementById("mapLinks");
const mapLayers = [...mapBox.querySelectorAll(".mlayer")], mapBands = [...mapBox.querySelectorAll(".band")];
const map = { nodes: new Map(), links: new Map(), d: new Map(), seen: new Set(), dots: [], n: 0,
              pin: "", run: "", focus: null, agent: "", model: "", layer: 0, hue: new Map(), up: {}, alias: {} };
// What a tool call is about, when its arguments say: what it is for, the file, the search, the command.
const about = (a) => {
  const what = a && ["description", "file_path", "path", "pattern", "query", "url", "command"].map((k) => a[k]).find((v) => typeof v === "string" && v);
  return what ? ": " + short(what, 64) : "";
};
const source = (r) => r.user === "live-view" ? "page" : r.user === "eval-user" ? "evals" : r.user === "you" ? "you" : "code";
const SOURCES = { page: "This page", evals: "Eval suite", code: "Your code", you: "You" };
// A model's name as short as it stays clear, and the model an agent is on: that of its latest run that has one.
const mshort = (m) => String(m || "").replace(/^(models\/|[\w.]+\.)?(anthropic\.)?(claude-)?/, "").replace(/(-\d{8})?(-v\d+(:\d+)?)?$/, "");
const modelOf = (list) => (list.slice().reverse().find((r) => r.model) || {}).model || "";
const watchedAll = (list) => list.length > 0 && list.every((r) => r.via);    // read from a coding tool, not run by a harness
// One colour for each model, in the order the models are first met; the name is always written beside it.
const hueOf = (m) => { if (!m) return ""; if (!map.hue.has(m)) map.hue.set(m, map.hue.size % 5); return " hue m" + map.hue.get(m); };

function mnode(key, x, y, cls, label, sub, click, title, tag) {
  let el = map.nodes.get(key);
  if (!el) {
    el = h(click ? "button" : "div", { "data-key": "map:" + key }, h("b"), h("small"), h("em"));
    mapLayers[map.layer].append(el);       // the layer being drawn
    map.nodes.set(key, el);
  }
  el.className = "mnode " + cls;
  el.style.transform = "translate(" + Math.round(x) + "px," + Math.round(y) + "px) translate(-50%,-50%)";
  [label, sub, tag || ""].forEach((text, i) => { if (el.children[i].textContent !== text) el.children[i].textContent = text; });
  el.title = title || label;
  el.onclick = click || null;
  map.seen.add(key);
  return [Math.round(x), Math.round(y)];
}
// The opening, once, when the page first has work to show: the harness bursts and every part
// flies out from it to its place, the nearest first. Under a second; any press or key ends it;
// with motion off the page opens as it ends up.
function openMap(H) {
  map.opened = true;
  if (REDUCED || flow.paused || detail === "lite" || document.hidden || !mapBox.animate) return;
  const from = "translate(" + H[0] + "px," + H[1] + "px) translate(-50%,-50%) scale(0.2)", ease = "cubic-bezier(0.2, 0.8, 0.2, 1)";
  const playing = [mapSvg.animate([{ opacity: 0 }, { opacity: 0, offset: 0.55 }, { opacity: 1 }], { duration: 900 })];
  let i = 0;
  for (const el of map.nodes.values()) {
    const y = +((el.style.transform.match(/,\s*(-?\d+)px\)/) || [])[1] || H[1]);
    playing.push(el.animate([{ transform: from, opacity: 0 }],
      { duration: 460, delay: 60 + Math.abs(y - H[1]) * 0.8 + i++ * 8, easing: ease, fill: "backwards" }));
  }
  for (const delay of [0, 140]) {                 // the burst itself: two rings from the harness
    const ring = h("i", { class: "bang", "aria-hidden": "true" });
    ring.style.left = H[0] + "px"; ring.style.top = H[1] + "px";
    mapBox.append(ring);
    const a = ring.animate([{ transform: "scale(0.3)", opacity: 0.8 }, { transform: "scale(16)", opacity: 0 }],
                           { duration: 800, delay, easing: "ease-out", fill: "both" });
    a.onfinish = () => ring.remove();
    playing.push(a);
  }
  const end = () => { for (const a of playing) if (a.playState !== "finished") a.finish(); };
  addEventListener("pointerdown", end, { once: true, capture: true });
  addEventListener("keydown", end, { once: true, capture: true });
}
function mlink(key, d, cls) {
  let p = map.links.get(key);
  if (!p) { p = document.createElementNS("http://www.w3.org/2000/svg", "path"); mapSvg.append(p); map.links.set(key, p); }
  p.setAttribute("class", cls);
  if (map.d.get(key) !== d) { p.setAttribute("d", d); map.d.set(key, d); }
  map.seen.add("L" + key);
}
// from the bottom of one node to the top of a node in a lower layer; `dip` curves under a layer
// `ha` and `hb` are half the height of the node it leaves and of the node it reaches
const down = (a, b, ha = 20, hb = 20) => "M" + a[0] + " " + (a[1] + ha) + "C" + a[0] + " " + ((a[1] + b[1]) / 2) + ","
                       + b[0] + " " + ((a[1] + b[1]) / 2) + "," + b[0] + " " + (b[1] - hb);
const dip = (a, b, by) => "M" + a[0] + " " + (a[1] + 20) + "C" + a[0] + " " + (a[1] + by) + ","
                          + b[0] + " " + (b[1] + by) + "," + b[0] + " " + (b[1] + 20);

// One dot along one link. The path is sampled into a few points and the dot is moved with
// transform and opacity only, which the browser animates off the main thread: a dot that
// followed the path itself cost about twenty times as much while nothing else happened.
function travel(key, back, dur, replay) {
  let dot = map.dots[map.n % 10];
  if (!dot) { dot = h("i", {}); mapBox.append(dot); map.dots.push(dot); }
  map.n++;
  dot.className = replay ? "mdot replay" : "mdot";
  dot.getAnimations().forEach((a) => a.cancel());
  const path = map.links.get(key), len = path.getTotalLength(), frames = [];
  for (let i = 0; i <= 10; i++) {
    const t = i / 10, eased = t * t * (3 - 2 * t), at = path.getPointAtLength(len * (back ? 1 - eased : eased));
    frames.push({ transform: "translate(" + at.x.toFixed(1) + "px," + at.y.toFixed(1) + "px)", opacity: i === 10 ? 0 : 1 });
  }
  dot.animate(frames, { duration: dur });
}

// ---------------------------------------------------------------- the flow
// Each event is a few hops along the links, and hops are played one after another, so the
// work is seen moving in its real order and direction: down from who asked to the tool,
// and back up with the answer. A run that took ten milliseconds still takes seconds to
// watch. When nothing is working, the run in focus is played again with hollow dots, and
// the note beside the diagram says so. One timer and one dot at a time: nothing is drawn
// frame by frame, and nothing runs while the tab is hidden or motion is paused.
const flow = { events: [], hops: [], timer: 0, hop: null, rested: false, seen: null, live: false,
               paused: saved("sarathi.motion") === "off" };
const motionOff = () => REDUCED || detail === "lite" || flow.paused;
const away = () => document.hidden || !!(flow.seen && !flow.seen.size);

// The links one event moves along, as [key, back]. Only what happened is played: a call
// stopped at the gate turns back there, and a run that was stopped never reaches Answer.
// st remembers, for one run, whether the last turn got as far as the checks.
function hopsOf(r, e, st, mine) {
  const link = map.up[r.agent] || "h>a:" + r.agent, asked = "s>h:" + source(r);
  switch (e.event) {
    case "run_start": case "run_resumed":
      return [...(r.parent || e.event === "run_resumed" ? [] : [[asked]]), [link], ...(mine ? [["a>loop"]] : [])];
    case "model_step": {
      if (!mine) return [[link]];
      const hops = st.checked ? [["loop:back"]] : [];
      st.checked = !(e.tool_calls || []).length;
      return st.checked ? [...hops, ["loop:model>checks"]] : hops;    // an answer goes to the checks
    }
    case "approval_denied": case "args_rejected": case "idempotency_rejected": case "unknown_tool": case "tool_blocked":
      return mine ? [["loop:model>gate"], ["loop:model>gate", true]] : [];
    case "tool_call": return mine ? [["loop:model>gate"], ["loop:gate>tool"], ["loop>t:" + e.tool]] : [];
    case "tool_result": case "tool_failed":
      if (!mine) return [];
      st.checked = true;
      return [["loop>t:" + e.tool, true], ["loop:tool>checks"]];
    case "run_end":
      return [...(mine ? [...(e.status === "ok" ? [["loop:checks>answer"]] : []), ["a>loop", true]] : []),
              [link, true], ...(r.parent ? [] : [[asked, true]])];
  }
  return [];
}
// The history that loads with the page is not played as if it were happening now.
// shortcut: if that load fails and the stream sends the history, old events are told from new by this machine's clock, so a page watched from a machine with a clock a few seconds off plays only the replay.
function mapEvent(r, e) {
  if (motionOff() || (!flow.live && Math.abs(Date.now() / 1000 - (e.ts || 0)) > 3)) return;
  flow.events.push([r, e, performance.now()]);
  if (flow.events.length > 40) flow.events.shift();            // far behind: the oldest are not played
  if (flow.rested) { clearTimeout(flow.timer); flow.timer = 0; flow.rested = false; }   // do not sit out the pause before a replay
}
function flowNote() {
  const hop = flow.hop, r = hop && runs.get(hop.run);
  const text = motionOff() ? "Motion is off" : !hop || !r ? ""
    : !hop.replay ? (hop.t0 - hop.tq > 3000 ? "Live, a few seconds behind" : "Live")
    : "Replaying " + (r.status === "running" ? "the " + (r.events.length > 24 ? "latest steps" : "run") + " of " + r.agent + " so far" : "the last run of " + r.agent);
  const note = document.getElementById("flowNote");
  if (note.textContent !== text) note.textContent = text;       // written only when it changes
}
function flowStep() {
  flow.timer = 0; flow.hop = null;
  if (motionOff()) { flow.events = []; flow.hops = []; return flowNote(); }
  if (away()) return flowNote();             // coming back into view, or to the tab, starts it again
  if (queued) { flow.timer = setTimeout(flowStep, 30); return; }   // after the diagram has the new run in focus
  const now = performance.now();
  // What is happening now is played before a replay. An event of the run in focus ends the
  // replay of that run; an event of another run is played and the replay then carries on.
  while (flow.events.length && (!flow.hops.length || flow.hops[0].replay)) {
    const [r, e, tq] = flow.events.shift(), mine = r.id === map.focus;
    if (now - tq > 10000) continue;          // it waited out of sight: too old to show as live
    const live = hopsOf(r, e, r.fl || (r.fl = {}), mine)
      .map((x) => ({ key: x[0], back: !!x[1], replay: false, run: r.id, tq, e }));
    if (live.length) { flow.hops = mine ? live : live.concat(flow.hops); flow.rested = false; }
  }
  if (!flow.hops.length) {                   // nothing is happening
    const r = runs.get(map.focus);
    if (!r) return flowNote();
    // A run that is working or waiting is replayed as far as it has got; where it is now
    // stays marked on its node.
    if (!flow.rested) { flow.rested = true; flow.timer = setTimeout(flowStep, 1600); return flowNote(); }
    const st = {};
    const past = r.status === "running" ? r.events.slice(-24) : r.events;     // work that goes on for hours is replayed from its latest steps
    for (const e of past)
      for (const x of hopsOf(r, e, st, true)) flow.hops.push({ key: x[0], back: !!x[1], replay: true, run: r.id, tq: now, e });
    flow.rested = false;
    if (!flow.hops.length) return flowNote();
  }
  const hop = flow.hops.shift();
  // A replay belongs to the run it was made from, and a step inside the loop to the run
  // whose loop is drawn: neither is played on another run's diagram.
  hop.key = map.alias[hop.key] || hop.key;   // a loop drawn with fewer steps
  if (hop.run !== map.focus && (hop.replay || !/^(s>h|h>a|kids):/.test(hop.key))) {
    if (hop.replay) flow.hops = flow.hops.filter((x) => !x.replay);
    flow.timer = setTimeout(flowStep, 0); return;
  }
  if (!map.d.has(hop.key)) { flow.timer = setTimeout(flowStep, 0); return; }   // a link the diagram does not show
  const waiting = flow.hops.filter((x) => !x.replay).length + flow.events.length * 3;
  hop.dur = hop.replay ? 640 : waiting > 24 ? 160 : waiting > 8 ? 320 : 520;   // catch up when far behind
  travel(hop.key, hop.back, hop.dur, hop.replay);
  hop.t0 = performance.now(); flow.hop = hop;
  flow.timer = setTimeout(flowStep, hop.dur * 0.85);
  flowNote(); drawSoon();
}
function flowKick() { if (!flow.timer) flow.timer = setTimeout(flowStep, 0); }
document.addEventListener("visibilitychange", () => { flowKick(); drawSoon(); });
if (window.IntersectionObserver) {           // scrolled out of sight, the diagram and the 3D scene play nothing
  const eye = new IntersectionObserver((seen) => {
    flow.seen = flow.seen || new Set();
    for (const s of seen) flow.seen[s.isIntersecting ? "add" : "delete"](s.target);
    flowKick(); drawSoon();
  });
  eye.observe(mapBox); eye.observe(document.getElementById("sceneSlot"));
}
// "Pause motion" stops everything that moves by itself: the dots, the moving dashes and
// halos, the status pulse, and the turning of the 3D scene.
const motionBtn = document.getElementById("motionBtn");
function motionShow() {
  motionBtn.hidden = REDUCED || detail === "lite";             // motion is already off: nothing to pause
  motionBtn.textContent = flow.paused ? "Play motion" : "Pause motion";
  document.body.classList.toggle("still", flow.paused);
}
motionBtn.addEventListener("click", () => {
  flow.paused = !flow.paused; saved("sarathi.motion", flow.paused ? "off" : "on");
  motionShow(); flowKick(); drawSoon();
});
motionShow();
function toAsks() {                        // to the question that waits, with the keyboard too
  const box = document.getElementById("asks"), first = box.querySelector("textarea, button.btn");
  box.scrollIntoView({ block: "center", behavior: REDUCED ? "auto" : "smooth" });
  if (first) first.focus({ preventScroll: true });
}
function clickAgent(name) {                // first click brings its loop into focus, the next opens it
  if (nav.level !== "fleet" || map.agent === name) return openAgent(name);
  map.pin = name; map.run = ""; render();
}

function drawMap(all) {
  document.getElementById("mapCard").hidden = !all.length;
  if (!all.length) return;
  const W = mapBox.clientWidth, fx = (f) => 112 + f * (W - 128), col = (n, i) => fx((i + 0.5) / n);
  const COLS = [0.14, 0.32, 0.5, 0.68, 0.86];
  const runsText = (n) => n + (n === 1 ? " run" : " runs");
  map.seen.clear();

  // the run in focus: the open run, or one that waits for a person, or the one working now
  let f = runs.get(selected);
  if (nav.level !== "run" || !f) {
    const name = nav.level === "agent" ? nav.agent : map.pin;
    const pool = name && all.some((r) => r.agent === name) ? all.filter((r) => r.agent === name) : all;
    const cur = runs.get(map.focus);
    const quiet = cur ? lastTs - ((cur.events[cur.events.length - 1] || {}).ts || 0) : 0;
    f = cur && pool.includes(cur) && cur.status === "running" && quiet < 30 ? cur   // stay with a run while it works
      : pool.find((r) => r.asks.some((a) => a.open)) || pool.slice().reverse().find((r) => r.status === "running")
        || pool[pool.length - 1];
    // A run the reader chose in the 3D scene stays in focus: the scene always gives it a seat.
    const own = runs.get(map.run);
    if (!own || !sceneOn || detail === "lite") map.run = "";
    else if (nav.level === "fleet" || own.agent === nav.agent) f = own;
  }
  map.focus = f.id; map.agent = f.agent;

  // Who works for whom: an agent whose run was started by a run of another agent sits under that agent.
  const by = new Map(), boss = Object.create(null);
  for (const r of all) { if (!by.has(r.agent)) by.set(r.agent, []); by.get(r.agent).push(r); }
  for (const r of all) { const p = runs.get(r.parent); if (p && p.agent !== r.agent) boss[r.agent] = p.agent; }
  const rootOf = (n) => { for (let i = 0; i < 8 && boss[n]; i++) n = boss[n]; return n; };
  for (const n of by.keys()) if (boss[n] && boss[rootOf(n)]) delete boss[n];     // agents that only name each other stand on their own
  const roots = [...by.keys()].filter((n) => !boss[n]), working = (n) => by.get(n).some((r) => r.status === "running");
  const watched = watchedAll(all), sum = (list) => list.reduce((p, q) => p + q, 0);
  const fit = Math.max(2, Math.floor((W - 128) / 176)), ROW = 84;
  let top = roots.length > fit ? roots.slice(-(fit - 1)) : roots;
  if (!top.includes(rootOf(f.agent))) top = [rootOf(f.agent), ...top.slice(1)];
  // An agent's sub-agents in the order they are seated: those on one model together, then by when they began,
  // each followed by its own sub-agents.
  const under = (n) => [...by.keys()].filter((k) => boss[k] === n)
    .sort((p, q) => modelOf(by.get(p)).localeCompare(modelOf(by.get(q))) || by.get(p)[0].t0 - by.get(q)[0].t0)
    .flatMap((k) => [k, ...under(k)]);
  // Each agent on the top row gets as much width as its sub-agents need, and they sit under it in up to three rows.
  // Those that still do not fit are counted in "+N more": the one in focus, those at work and the newest keep their seats.
  const lostRoots = roots.length - top.length, mine = new Map(top.map((n) => [n, under(n)]));
  const widths = (rows) => top.map((n) => Math.max(1, Math.ceil(mine.get(n).length / rows)));
  const latest = (n) => { const l = by.get(n); return l[l.length - 1].t0; };
  let rows = 1, left = 0;
  while (rows < 3 && sum(widths(rows)) + (lostRoots ? 1 : 0) > fit) rows++;
  let share = widths(rows);
  if (sum(share) + (lostRoots ? 1 : 0) > fit) {                 // still too many: a seat each, the rest of the width to whoever has most left over
    share = top.map(() => 1);
    for (let spare = fit - top.length - 1; spare > 0; spare--) {
      const over = top.map((n, i) => mine.get(n).length - share[i] * rows);
      share[over.indexOf(Math.max(...over))]++;
    }
    top.forEach((n, i) => {
      const l = mine.get(n), cap = share[i] * rows;
      const best = new Set(l.slice().sort((p, q) => (q === f.agent) - (p === f.agent) || working(q) - working(p) || latest(q) - latest(p)).slice(0, cap));
      left += l.length - best.size; mine.set(n, l.filter((k) => best.has(k)));
    });
  }
  const used = Math.max(0, ...top.map((n, i) => Math.ceil(mine.get(n).length / share[i])));    // rows of sub-agents in use
  const units = sum(share) + (lostRoots || left ? 1 : 0), deep = used ? used * ROW + 10 : 0;
  const cardW = Math.max(96, Math.min(240, Math.floor((W - 128) / units) - 14));              // a card is as wide as its seat allows
  const Y = { ask: 28, harness: 110, agents: 206, kids: 300, loop: 304 + deep, tools: 420 + deep };
  mapBox.style.height = 452 + deep + "px";
  mapBands[2].style.height = 84 + deep + "px"; mapBands[3].style.top = 266 + deep + "px"; mapBands[4].style.top = 388 + deep + "px";
  document.getElementById("mapHint").textContent = "In focus: " + f.agent + ", \u201c" + short(f.task || f.id, 60)
    + "\u201d. Click an agent to see its loop; click it again, or a step, to open it.";
  const envs = [...new Set(all.map((r) => r.env).filter(Boolean))].join(", ");
  document.getElementById("mapStage").textContent = watched && envs ? "branch " + envs : envs;

  // layer 1: who asks
  map.layer = 0;
  const H = [Math.round(fx(0.5)), Y.harness], from = Object.create(null);
  for (const r of all) if (!r.parent) from[source(r)] = (from[source(r)] || 0) + 1;
  Object.keys(SOURCES).filter((k) => from[k]).forEach((k, i, list) =>
    mlink("s>h:" + k, down(mnode("src:" + k, col(list.length, i), Y.ask, "src", SOURCES[k],
                                 k === "you" ? from[k] + (from[k] === 1 ? " prompt" : " prompts") : runsText(from[k])), H), ""));

  // layer 2: the harness and its guards; or, for sessions read from a coding tool, that tool and the models in use
  map.layer = 1;
  const s = stats(all);
  document.getElementById("mapHubName").textContent = watched ? "2 Tool" : "2 Harness";
  document.getElementById("mapHubSub").textContent = watched ? "and the models in use" : "guards every step";
  if (watched) {
    const on = new Map();                                       // model -> the agents on it
    for (const [name, list] of by) {
      const m = modelOf(list) || "model not known yet", x = on.get(m) || { agents: [], working: 0 };
      x.agents.push(name); x.working += working(name) ? 1 : 0; on.set(m, x);
    }
    const list = [...on].sort((p, q) => q[1].agents.length - p[1].agents.length || p[0].localeCompare(q[0])), offs = [-146, 146, -292, 292];
    const pills = list.length > 4 ? list.slice(0, 3) : list;
    if (map.model && !pills.some(([m]) => m === map.model)) map.model = "";
    pills.forEach(([m, x], i) =>
      mnode("m:" + m, H[0] + offs[i], Y.harness, "guard model" + hueOf(modelOf(by.get(x.agents[0]))) + (map.model === m ? " picked" : ""), mshort(m),
            x.agents.length + (x.agents.length === 1 ? " agent" : " agents") + (x.working ? ", " + x.working + " working" : ""),
            () => { map.model = map.model === m ? "" : m; render(); },
            m + ": " + x.agents.join(", ") + ". Click to pick out the agents on this model; click again to show all."));
    if (list.length > 4) mnode("more:m", H[0] + offs[3], Y.harness, "more", "+" + (list.length - 3) + " more", "models", openFleet,
                               list.slice(3).map(([m, x]) => m + ": " + x.agents.join(", ")).join(". "));
    const tools = [...new Set(all.map((r) => r.via))].join(", ");
    mnode("harness", H[0], H[1], "core reader", tools, "sessions read here", () => { map.pin = ""; map.run = ""; map.model = ""; render(); },
          tools + ": read from its session files. Nothing is held or checked here. Click to follow the work as it happens");
  } else {
    map.model = "";
    const flagged = all.filter((r) => failing(r).length).length, over = all.filter((r) => r.stop === "budget").length;
    const capped = all.some((r) => ["max_steps", "max_tokens", "max_seconds", "max_dollars"].some((k) => r.limits && r.limits[k]));
    mnode("g:budget", fx(COLS[0]), Y.harness, "guard" + (over ? " warn" : ""), "Limits",
          over ? over + " stopped at a limit" : capped ? "none reached" : "none set", null,
          "Limits on turns, time, tokens and money. They are set with budget= where an agent is made.");
    mnode("g:approve", fx(COLS[1]), Y.harness, "guard" + (s.waiting ? " wait" : ""), "Approvals",
          s.waiting ? s.waiting + " waiting for you" : all.reduce((n, r) => n + r.asks.length, 0) + " asked",
          toAsks);
    mnode("harness", H[0], H[1], "core", "Harness", runsText(s.n) + ", " + s.tokens.toLocaleString() + " tokens",
          () => { map.pin = ""; map.run = ""; render(); }, "Harness: click to follow the work as it happens");
    mnode("g:checks", fx(COLS[3]), Y.harness, "guard" + (flagged ? " warn" : ""), "Checks",
          flagged ? runsText(flagged) + " flagged" : "nothing flagged");
    mnode("g:trace", fx(COLS[4]), Y.harness, "guard", "Trace",
          all.reduce((n, r) => n + r.events.length, 0).toLocaleString() + " events");
  }

  // layer 3: the agents, as a tree. Each says what it is doing now and which model it is on.
  map.layer = 2;
  map.up = Object.create(null);            // the link an agent's events travel along: from the hub, or into its caller's group
  const pos = Object.create(null), half = Object.create(null);
  // A harness whose agents all share one model need not say it on every card; a coding tool's agents always say theirs.
  const oneModel = !watched && new Set([...by.values()].map(modelOf)).size <= 1;
  const agentNode = (name, x, y) => {
    const list = by.get(name), st = stats(list), v = verdict(list[list.length - 1]), model = modelOf(list);
    const kind = st.waiting ? "wait" : st.running ? "run" : v.kind;
    const live = list.slice().reverse().find((r) => r.status === "running"), doing = live && live.rows[live.rows.length - 1];
    const sub = st.waiting ? "waiting for you" : st.running ? (doing ? doing.text.replace(/^Running /, "") : "running")
              : v.kind === "good" && st.n === 1 ? GLYPH.good + " done" : GLYPH[v.kind] + " " + runsText(st.n);
    pos[name] = mnode("a:" + name, x, y, "ag " + kind + (name === f.agent ? " focus" : "") + (map.model && (model || "model not known yet") !== map.model ? " off" : "")
        + (oneModel ? "" : hueOf(model)), name, sub, () => clickAgent(name),
      name + (model ? ", on " + model : "") + ": " + (st.running ? sub : v.text) + (boss[name] ? ". Started by " + boss[name] + "." : ""),
      oneModel ? "" : mshort(model));
    const el = map.nodes.get("a:" + name);
    el.style.width = cardW + "px";
    half[name] = (el.offsetHeight || 58) / 2;                   // a name may take two lines
  };
  let u = 0;
  top.forEach((name, i) => {
    const kids = mine.get(name), x0 = fx(u / units) + 3, x1 = fx((u + share[i]) / units) - 3, cx = fx((u + share[i] / 2) / units);
    agentNode(name, cx, Y.agents);
    map.nodes.get("a:" + name).style.width = Math.max(cardW, Math.min(320, x1 - x0 - 8)) + "px";
    map.up[name] = "h>a:" + name;
    mlink("h>a:" + name, down(H, pos[name], 20, half[name]), working(name) ? "live" : "");
    kids.forEach((k, j) => {
      agentNode(k, fx((u + j % share[i] + 0.5) / units), Y.kids + ROW * Math.floor(j / share[i]));
      map.up[k] = "kids:" + name;
    });
    if (kids.length) {                     // one frame round its sub-agents and one link into it: a line to each would cross the others
      const y0 = Y.kids - 43, y1 = Y.kids + ROW * (Math.ceil(kids.length / share[i]) - 1) + 43, q = 10;
      mlink("group:" + name, "M" + (x0 + q) + " " + y0 + "H" + (x1 - q) + "Q" + x1 + " " + y0 + "," + x1 + " " + (y0 + q) + "V" + (y1 - q)
        + "Q" + x1 + " " + y1 + "," + (x1 - q) + " " + y1 + "H" + (x0 + q) + "Q" + x0 + " " + y1 + "," + x0 + " " + (y1 - q) + "V" + (y0 + q)
        + "Q" + x0 + " " + y0 + "," + (x0 + q) + " " + y0 + "Z", "group");
      mlink("kids:" + name, "M" + Math.round(cx) + " " + Math.round(Y.agents + half[name]) + "V" + y0, kids.some(working) ? "live" : "call");
    }
    for (const k of kids) {                // a sub-agent's own sub-agent: a short link when it sits right beside or right under it
      const p = pos[boss[k]], c = pos[k];
      if (boss[k] === name || !p) continue;
      if (p[1] === c[1] && c[0] > p[0] && c[0] - p[0] < cardW + 40)
        mlink("call:" + boss[k] + ">" + k, "M" + (p[0] + cardW / 2) + " " + p[1] + "H" + (c[0] - cardW / 2), "call");
      else if (p[0] === c[0] && c[1] - p[1] === ROW) mlink("call:" + boss[k] + ">" + k, down(p, c, half[boss[k]], half[k]), "call");
    }
    u += share[i];
  });
  if (lostRoots) mnode("more:a", fx((units - 0.5) / units), Y.agents, "more", "+" + lostRoots + " more", "all agents", openFleet);
  if (left) mnode("more:k", fx((units - 0.5) / units), Y.kids, "more", "+" + left + " more",
                  left === 1 ? "sub-agent" : "sub-agents", openFleet, "Sub-agents that do not fit here. Click for all agents; the timeline has a lane for each.");

  // layer 4: the loop of the run in focus. A coding tool's session says nothing of a gate or of checks, so none is drawn for it.
  map.layer = 3;
  document.getElementById("mapLoopOf").textContent = "of " + short(f.agent, 44);
  const L = f.limits || {}, LOOP = f.via ? ["model", "tool", "answer"] : ["model", "gate", "tool", "checks", "answer"], lp = {};
  const places = f.via ? [COLS[1], COLS[2], COLS[3]] : COLS, turns = f.via ? "tool" : "checks";   // turns: the last step before it goes round again
  map.alias = f.via ? { "loop:model>gate": "loop:model>tool", "loop:model>checks": "loop:model>answer" } : {};
  const busy = f.queue.find((q) => q.state === "running"), bad = failing(f).length;
  const ask = (f.asks.find((a) => a.open) || {}).kind;        // an approval waits at the gate, a correction at the checks
  const held = ask === "approval" ? "gate" : ask ? "checks" : "";
  const subs = { model: mshort(f.model) || "proposes the next action", gate: held === "gate" ? "waiting for you" : "risk and approval",
                 tool: busy ? busy.tool : "the action runs",
                 checks: held === "checks" ? "waiting for you" : bad ? bad + " flagged" : "output and checks",
                 answer: f.status === "running" ? "not yet" : verdict(f).text };
  LOOP.forEach((key, i) => {
    const here = held ? held === key : f.stage === key || (f.via && ((f.stage === "gate" && key === "tool") || (f.stage === "checks" && key === "model")));
    const cls = here && f.status === "running" ? (held ? " wait" : " active")
              : here && f.status === "degraded" ? " bad" : key === "answer" && f.status === "ok" ? " good" : "";
    const sub = here && f.status === "degraded" ? "stopped here"
              : here && f.status === "running" && !held ? "now: " + subs[key] : subs[key];
    lp[key] = mnode("loop:" + key, fx(places[i]), Y.loop, "step" + cls, STAGES.find((x) => x[0] === key)[1], sub,
                    () => openRun(f.id), STAGES.find((x) => x[0] === key)[2] + ": " + sub);
    map.nodes.get("loop:" + key).toggleAttribute("aria-current", here && f.status !== "ok");
    if (i) mlink("loop:" + LOOP[i - 1] + ">" + key,
                 "M" + (lp[LOOP[i - 1]][0] + 56) + " " + Y.loop + "L" + (lp[key][0] - 57) + " " + Y.loop, "flow");
  });
  // an answer needs no tool: it goes from the model over the steps between to the checks, or where there are none to the answer
  const over = f.via ? lp.answer : lp.checks;
  mlink("loop:model>" + (f.via ? "answer" : "checks"), "M" + lp.model[0] + " " + (Y.loop - 21) + "C" + lp.model[0] + " " + (Y.loop - 46) + ","
        + over[0] + " " + (Y.loop - 46) + "," + over[0] + " " + (Y.loop - 21), "skip");
  // From the agent in focus to its loop, where nothing sits between them. Where rows of sub-agents do, no line is drawn
  // through or round them: the band says whose loop it is, and the agent is marked.
  const fp = pos[f.agent];
  if (fp[1] >= Y.agents + deep) mlink("a>loop", down(fp, lp.model, half[f.agent]), "tie");
  mlink("loop:back", dip(lp[turns], lp.model, 54), "flow");
  mnode("loop:turn", (lp.model[0] + lp[turns][0]) / 2, Y.loop + 45, "turnlabel",
        !f.steps ? "not started" : (lp[turns][0] - lp.model[0] < 300 ? "turn " : "back to Model: turn ")
          + (L.max_steps ? Math.min(f.steps, L.max_steps) + " of at most " + L.max_steps : f.steps), "");

  // layer 5: its tools. The agents it handed work to are in layer 3, under their caller.
  map.layer = 4;
  document.getElementById("mapToolsSub").textContent = f.via ? "it has used" : "used and allowed";
  const tools = toolsOf([f]);
  const tfit = Math.max(2, Math.floor((W - 128) / 116));
  let items = [...tools.filter((t) => t.calls), ...tools.filter((t) => !t.calls)];
  if (items.length <= tfit) items = tools;                    // when all fit, keep the order they were given in
  const extra = items.length - tfit > 0 ? items.length - tfit + 1 : 0;
  if (extra) items = items.slice(0, tfit - 1);
  const slots = items.length + (extra ? 1 : 0);
  items.forEach((it, i) => {
    const x = col(slots, i);
    const q = f.queue.find((c) => c.tool === it.name && !FINAL.has(c.state)), used = it.calls || q;
    const live = q && q.state === "running" ? " active" : q && q.state === "approval" ? " wait" : "";
    if (f.via)                             // its risk is a guess from its name: only what cannot be undone is marked
      mnode("t:" + it.name, x, Y.tools, (it.risk === "irreversible" ? "irreversible " : "") + "used" + live, it.name,
            "used " + it.calls + "\u00d7" + (it.risk === "irreversible" ? ", not undoable" : ""), () => openRun(f.id),
            it.name + ": used " + it.calls + (it.calls === 1 ? " time" : " times") + " in this run"
              + (it.risk === "irreversible" ? ". It pushed, published, deployed or deleted something, which cannot be undone." : ""));
    else
      mnode("t:" + it.name, x, Y.tools, (used ? it.risk + " used" : "unused") + live, it.name,
            it.calls ? it.risk + ", used " + it.calls + "\u00d7" : q ? it.risk + ", asked for" : "not used",
            () => openRun(f.id), it.name + " (" + it.risk + (used ? ")" : "): allowed, not used"));
    mlink("loop>t:" + it.name, down(lp.tool, [Math.round(x), Y.tools]), used ? "used" : "unused");
  });
  if (extra) mnode("more:t", col(slots, slots - 1), Y.tools, "more", "+" + extra + " more", "open the run", () => openRun(f.id));

  let lost = false;
  for (const [key, el] of map.nodes) if (!map.seen.has(key)) {
    lost = lost || el === document.activeElement; el.remove(); map.nodes.delete(key);
  }
  if (lost) map.nodes.get("a:" + f.agent).focus();
  for (const [key, p] of map.links) if (!map.seen.has("L" + key)) { p.remove(); map.links.delete(key); map.d.delete(key); }
  if (!map.opened) openMap(H);
  flowKick();
}

function render() {
  queued = false;
  const active = document.activeElement || document.body;
  const typing = active.dataset.ask, caret = typing ? active.selectionStart : 0;   // keep the cursor
  const held = active.dataset.key;                                                 // and the focus
  const all = order.map((id) => runs.get(id));
  const s = stats(all), stat = (big, label) => h("div", {}, h("b", {}, big), h("span", {}, label));
  const models = new Set(all.map((x) => x.model).filter(Boolean)).size;
  document.getElementById("totals").replaceChildren(...(!all.length ? [] : watchedAll(all) ? [
    stat(String(new Set(all.map((x) => x.agent)).size), "agents"), stat(String(models), models === 1 ? "model" : "models"),
    stat(String(s.n), s.n === 1 ? "run" : "runs"), stat(String(s.running), "working now"), stat(s.tokens.toLocaleString(), "tokens used"),
  ] : [
    stat(String(new Set(all.map((x) => x.agent)).size), "agents"), stat(String(s.n), "runs"),
    stat(String(s.running), "running now"), stat(String(s.early), "stopped early"),
    stat(s.tokens.toLocaleString(), "tokens used"), stat(money(s.dollars), "spent"),
    stat(String(s.waiting), "waiting for you"),
  ]));
  document.body.className = detail + " view-" + who + (flow.paused ? " still" : "");      // a page redrawn stays paused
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

  drawMap(all);
  const asking = all.filter((x) => x.asks.some((a) => a.open)), bar = document.getElementById("askBar");
  bar.hidden = !asking.length;
  bar.replaceChildren(...(asking.length ? [icon("wait"),
    asking.length + (asking.length === 1 ? " run is" : " runs are") + " waiting for your decision: "
      + [...new Set(asking.map((x) => x.agent))].join(", ") + ".",
    h("button", { class: "btn", "data-key": "askbar", onclick: toAsks }, "Review")] : []));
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
  mapEvent(r, e);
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
    // the wheel, the timeline and the steps first, then the other pictures, which stand on it
    document.head.append(h("script", { src: "scene.js" + location.search, onload: () => document.head.append(h("script", { src: "figures.js" + location.search })) }));
  }
  drawSoon();
}
addEventListener("resize", () => { if (!queued) { queued = true; requestAnimationFrame(render); } });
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
    detail = detailBox.value; saved("sarathi.detail", BASE + ":" + detail); motionShow(); showScene(); render();
  });
  document.getElementById("sceneBtn").addEventListener("click", () => { sceneOn = !sceneOn; showScene(); render(); });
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

// The history comes as one compressed download and is applied in one pass; the stream then
// carries only what is new. If that download fails, the stream sends everything, as before.
let lastId = -1;
const query = (more) => (location.search ? location.search + "&" : "?") + more;
function connect() {
  const es = new EventSource("events" + query("from=" + (lastId + 1)));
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
fetch("snapshot.json" + query("ids=1"))
  .then((res) => res.ok ? res.json() : Promise.reject(res.status))
  .then((past) => {
    lastId = past.base + past.events.length - 1;      // set first: the stream must not send these again
    for (const e of past.events) { try { onEvent(e); } catch (err) { /* skip a malformed event */ } }
    flow.live = true;                                 // from here on, what the stream sends is happening now
  })
  .catch(() => {})
  .then(connect);
</script>
</body>
</html>
"""
