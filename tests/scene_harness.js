// Loads the page script and the scene script in one scope with a stub DOM, so a test can feed
// events, run frames and read what the scene drew. No browser: nothing is laid out.
// usage: node harness.js <page.js> <scene.js> <scenario.js>
const fs = require("fs");
const [pageSrc, sceneSrc, scenario] = process.argv.slice(2).map((f) => fs.readFileSync(f, "utf8"));

let CLOCK = 1000000;                         // ms, shared by performance.now and Date.now
const WALL0 = 1800000000000;
const T = { advance(ms) { CLOCK += ms; } };
const rafQ = [], timers = [];
let timerId = 1;
const bad = [];                               // non-finite numbers given to the canvas
const calls = {};
function mkctx() {
  const state = {};
  return new Proxy(state, {
    get(t, k) {
      if (k in t) return t[k];
      if (k === "createRadialGradient" || k === "createLinearGradient") return (...a) => { chk(k, a); return { addColorStop() {} }; };
      if (k === "measureText") return (s) => ({ width: String(s ?? "").length * 6 });
      if (k === "roundRect" && globalThis.NO_ROUNDRECT) return undefined;
      return (...a) => { calls[k] = (calls[k] || 0) + 1; chk(k, a); };
    },
    set(t, k, v) { if (typeof v === "number" && !isFinite(v)) bad.push("set " + k + "=" + v); t[k] = v; return true; },
  });
}
function chk(k, a) { for (const v of a) if (typeof v === "number" && !isFinite(v)) { bad.push(k + "(" + a.join(",") + ")"); break; } }
const els = new Map();
function mkel(tag, id) {
  const e = {
    tag, id, children: [], attrs: {}, style: {}, dataset: {}, hidden: false, _text: "", listeners: {}, parentNode: null,
    scrollLeft: 0, clientWidth: tag === "canvas" ? 900 : 800, clientHeight: tag === "canvas" ? 520 : 100, scrollWidth: 800, offsetLeft: 0,
    scrollLog: [],
    classList: { s: new Set(), add(c) { this.s.add(c); }, remove(c) { this.s.delete(c); }, contains(c) { return this.s.has(c); },
                 toggle(c, f) { if (f === undefined) f = !this.s.has(c); f ? this.s.add(c) : this.s.delete(c); return f; } },
    get className() { return [...this.classList.s].join(" "); }, set className(v) { this.classList.s = new Set(String(v).split(/\s+/).filter(Boolean)); },
    get textContent() { return this._text + this.children.map((c) => c.textContent || "").join(""); },
    set textContent(v) { this._text = String(v); this.children = []; },
    set innerHTML(v) { this._html = v; },
    get firstChild() { return this.children[0]; }, get lastChild() { return this.children[this.children.length - 1]; },
    append(...k) { for (const c of k) { if (c && c.nodeType) { c.parentNode = this; this.children.push(c); } else if (c !== undefined) this.children.push({ textContent: String(c) }); } },
    replaceChildren(...k) { this.children = []; this._text = ""; this.append(...k); },
    remove() {}, focus() { document.activeElement = this; }, scrollIntoView() {}, setPointerCapture() {},
    addEventListener(n, f) { (this.listeners[n] = this.listeners[n] || []).push(f); },
    fire(n, ev) { for (const f of this.listeners[n] || []) f(ev || {}); },
    setAttribute(k, v) { this.attrs[k] = v; if (k === "class") this.className = v; }, getAttribute(k) { return this.attrs[k]; },
    toggleAttribute() {}, querySelector() { return null; }, querySelectorAll() { return []; },
    getBoundingClientRect() { return { left: 0, top: 0, width: this.clientWidth, height: this.clientHeight }; },
    getAnimations() { return []; }, animate() { return { playState: "finished", finish() {} }; }, getTotalLength() { return 100; }, getPointAtLength() { return { x: 0, y: 0 }; },
    getContext() { return this._ctx || (this._ctx = mkctx()); }, nodeType: 1,
  };
  if (tag === "canvas") { e.width = 0; e.height = 0; }
  return e;
}
const TAGS = { scene: "canvas" };
const document = {
  hidden: false, activeElement: null, body: mkel("body"), head: mkel("head"), documentElement: mkel("html"),
  getElementById(id) { if (!els.has(id)) els.set(id, mkel(TAGS[id] || "div", id)); return els.get(id); },
  createElement: (t) => mkel(t), createElementNS: (ns, t) => mkel(t), createTextNode: (s) => ({ textContent: String(s), nodeType: 3 }),
  querySelector: () => null, querySelectorAll: () => [], addEventListener() {}, startViewTransition: undefined,
};
document.getElementById("map").querySelectorAll = () => [0, 1, 2, 3, 4].map(() => mkel("div"));
const window = globalThis;
globalThis.document = document;
globalThis.matchMedia = (q) => ({ matches: q.includes("reduced") ? !!globalThis.WANT_REDUCED : false, addEventListener() {} });
globalThis.localStorage = { getItem: () => null, setItem() {} };
globalThis.location = { search: "" };
globalThis.CSS = { escape: (s) => s };
globalThis.getComputedStyle = () => ({ getPropertyValue: (n) => "#123456" });
globalThis.requestAnimationFrame = (f) => { rafQ.push(f); return rafQ.length; };
globalThis.setTimeout = (f, ms) => { const id = timerId++; timers.push({ id, f, at: CLOCK + (ms || 0) }); return id; };
globalThis.clearTimeout = (id) => { const i = timers.findIndex((t) => t.id === id); if (i >= 0) timers.splice(i, 1); };
globalThis.performance = { now: () => CLOCK };
Date.now = () => WALL0 + CLOCK;
globalThis.addEventListener = () => {};
globalThis.fetch = () => ({ then() { return this; }, catch() { return this; } });
globalThis.EventSource = function () {};
globalThis.IntersectionObserver = undefined;
globalThis.Path2D = function (d) { this.d = d; };
globalThis.innerWidth = 1200; globalThis.devicePixelRatio = 1;
const nowS = () => (WALL0 + CLOCK) / 1000;
// run one animation frame: due timers first, then every queued rAF callback
function frame(ms) {
  T.advance(ms === undefined ? 16 : ms);
  for (const t of timers.slice()) if (t.at <= CLOCK) { timers.splice(timers.indexOf(t), 1); t.f(); }
  const q = rafQ.splice(0); for (const f of q) f(CLOCK);
  return q.length;
}
function frames(n, ms) { let drawn = 0; for (let i = 0; i < n; i++) drawn += frame(ms) ? 1 : 0; return drawn; }

eval(pageSrc + "\n;" + sceneSrc.replace('"use strict";', "") + "\n;" + scenario);
