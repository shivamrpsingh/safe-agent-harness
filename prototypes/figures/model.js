// One task and everyone who works on it, folded from the live view's own events. The three figures draw this and nothing else.
const LOOK = /^(Read|Grep|Glob|LS|NotebookRead)$/, CHANGE = /^(Edit|Write|MultiEdit|NotebookEdit)$/, WEB = /^(WebFetch|WebSearch)$|claude-in-chrome/;
const CHECK = /\b(tests?|pytest|lint|ruff|check|verify|typecheck|tsc|build|vitest|jest|eval|selfeval)\b/i;
const short = (s, n) => (s = String(s || "").trim()).length > n ? s.slice(0, n - 1).trimEnd() + "…" : s;
const fileOf = (p) => { const x = String(p).split("/").filter(Boolean); return { folder: x.length > 1 ? x[x.length - 2] : "top folder", name: x[x.length - 1] || "file" }; };
const hostOf = (u) => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return "web"; } };

function newWorld(files) {
  const w = { agents: new Map(), files: new Map(), runs: [], sites: new Map(), task: "", said: "", answer: "", over: false, seen: { asked: 0, look: 0, change: 0, check: 0, answer: 0 }, now: "asked", n: 0 };
  for (const f of files || []) addFile(w, f);
  return w;
}
function addFile(w, path) {
  const { folder, name } = fileOf(path), key = folder + "/" + name;
  if (!w.files.has(key)) w.files.set(key, { key, folder, name, read: 0, changed: 0, checked: false, level: 0 });
  return w.files.get(key);
}
// Folds one event. `at` is the picture's own clock, in seconds.
function fold(w, e, at) {
  const a = w.agents.get(e.trace_id);
  if (e.event === "run_start") {
    const lead = !w.agents.size;
    if (lead) { w.task = e.task; w.seen.asked = 1; w.now = "asked"; w.said = "The task has arrived."; }
    w.agents.set(e.trace_id, { id: e.trace_id, name: lead ? "Lead" : e.agent, full: e.agent, lead, parent: e.parent, task: e.task, model: "", kind: "think", target: "", doing: lead ? "reading the task" : "reading its part",
      at, start: at, steps: 0, open: [], touched: new Map(), over: false, ok: true, i: w.n++ });
    if (!lead) w.said = nameOf(w.agents.get(e.parent)) + " handed “" + e.agent + "” to a new agent.";
    return;
  }
  if (!a) return;
  const go = (kind, target, doing) => { a.kind = kind; a.target = target; a.doing = doing; a.at = at; };
  if (e.event === "model_step") { a.model = e.model || a.model; a.steps++; if (a.kind !== "think") go("think", a.target, "thinking"); }
  else if (e.event === "tool_call") {
    const x = e.args || {}, t = e.tool, wait = (on) => a.open.push({ tool: t, on });
    if (LOOK.test(t) && x.file_path) { const f = addFile(w, x.file_path); f.read++; wait(f); a.touched.set(f.key, a.touched.get(f.key) || "read"); go("look", f.key, "reading " + f.name); w.now = "look"; w.seen.look++; }
    else if (LOOK.test(t)) { go("look", "", "searching for " + short(x.pattern || x.path || "something", 26)); w.now = "look"; w.seen.look++; }
    else if (CHANGE.test(t)) { const f = addFile(w, x.file_path || "file"); wait(f); a.touched.set(f.key, "changed"); go("change", f.key, "changing " + f.name); w.now = "change"; w.seen.change++; }
    else if (WEB.test(t)) { const host = x.url ? hostOf(x.url) : t === "WebSearch" ? "web search" : "browser"; const s = w.sites.get(host) || { host, n: 0 }; s.n++; w.sites.delete(host); w.sites.set(host, s); go("web", host, x.query ? "searching the web for " + short(x.query, 26) : "reading " + host); w.now = "look"; w.seen.look++; }
    else if (/^(Agent|Task|SendMessage|SubagentHandback)$/.test(t)) go("team", "", t === "SubagentHandback" ? "reporting back" : t === "SendMessage" ? "messaging an agent" : "handing out work");
    else {
      const what = x.description || x.command || t, check = CHECK.test(what), r = { id: ++w.n, what: short(what, 60), check, state: "run", at, by: a.id };
      w.runs.push(r); wait(r); go("run", "run" + r.id, (check ? "checking: " : "running: ") + short(what, 40)); if (check) { w.now = "check"; w.seen.check++; }
    }
    w.said = nameOf(a) + " is " + a.doing + (/[.…]$/.test(a.doing) ? "" : ".");
  } else if (e.event === "tool_result" || e.event === "tool_failed") {
    const ok = e.event === "tool_result" && e.status !== "failed", i = a.open.findIndex((x) => !e.tool || x.tool === e.tool), o = i < 0 ? null : a.open.splice(i, 1)[0].on; a.ok = ok;      // several calls can be open: the oldest of that tool is answered
    if (o && o.state) { o.state = ok ? "ok" : "bad"; o.end = at; w.said = nameOf(a) + (ok ? " finished: " : " got a failure from: ") + o.what + "."; if (ok && o.check) for (const f of w.files.values()) if (f.changed) f.checked = true; }
    else if (o && ok && CHANGE.test(e.tool)) { o.changed++; o.checked = false; w.said = nameOf(a) + " changed " + o.name + "."; }
  } else if (e.event === "run_end") {
    a.over = true; for (const x of a.open) if (x.on.state === "run") x.on.state = "left"; a.open = []; a.ok = e.status === "ok"; go("done", "", a.ok ? "finished" : "stopped");
    w.said = a.lead ? "The task is finished." : nameOf(a) + (a.ok ? " finished its part." : " stopped before it was done.");
    if (a.lead) { w.over = true; w.answer = e.answer; w.now = "answer"; w.seen.answer = 1; }
  }
}
const nameOf = (a) => a ? a.name : "Someone";
// Who is in the picture: the lead, those at work, then those who finished last. Eight, plus the lead.
const cast = (w) => [...w.agents.values()].sort((p, q) => q.lead - p.lead || p.over - q.over || q.at - p.at).slice(0, 9).sort((p, q) => p.i - q.i);

// The example: a made-up shop with one real kind of job. Times are seconds.
const STORY = (() => {
  const out = [], put = (t, id, event, more) => out.push({ t, trace_id: id, event, ...more });
  const say = (t, id, model) => put(t, id, "model_step", { model });
  const step = (t, d, id, tool, args, ok = true) => { put(t, id, "tool_call", { tool, args }); put(t + d, id, "tool_result", { tool, status: ok ? "ok" : "failed" }); };
  const start = (t, id, agent, model) => { put(t, "lead", "tool_call", { tool: "Agent", args: { description: agent } }); put(t + .4, id, "run_start", { agent, parent: "lead", task: agent }); say(t + .5, id, model); say(t + .9, "lead", "fable"); };
  const end = (t, id) => put(t, id, "run_end", { status: "ok" });
  put(0, "lead", "run_start", { agent: "lead", task: "Orders with 3 items show tax off by a cent. Find it, fix it, and prove it with a test." }); say(1, "lead", "fable");
  step(3, 2.4, "lead", "Read", { file_path: "cart/checkout.py" });
  start(7, "a", "Trace the bug", "opus"); start(8.5, "b", "Find other callers", "haiku"); start(10, "c", "Check the tax rule", "haiku");
  step(9.5, 2.6, "a", "Read", { file_path: "cart/tax.py" }); say(12.4, "a", "opus"); step(13.5, 2.6, "a", "Read", { file_path: "cart/money.py" }); step(17.5, 3, "a", "Bash", { description: "Repeat it with 3 items" }); end(22, "a");
  step(11, 2.6, "b", "Read", { file_path: "cart/invoice.py" }); step(15, 2.8, "b", "Read", { file_path: "api/orders.py" }); end(20, "b");
  step(12.5, 3, "c", "WebFetch", { url: "https://docs.python.org/3/library/decimal.html" }); step(17, 3, "c", "WebSearch", { query: "round tax per line or per order" }); step(21.5, 2.2, "c", "Read", { file_path: "docs/tax.md" }); end(25, "c");
  start(24, "d", "Write a test", "sonnet"); step(26.5, 2.2, "d", "Read", { file_path: "tests/test_tax.py" }); step(30, 3, "d", "Edit", { file_path: "tests/test_tax.py" }); step(34.5, 3, "d", "Bash", { description: "Run the new test" }, false); end(39.5, "d");
  start(35, "e", "Fix the rounding", "opus"); step(37.5, 2.4, "e", "Read", { file_path: "cart/tax.py" }); say(40, "e", "opus"); step(41.5, 3.4, "e", "Edit", { file_path: "cart/tax.py" }); step(46.5, 3, "e", "Edit", { file_path: "cart/invoice.py" }); step(51, 3.4, "e", "Bash", { description: "Run the cart tests" }); end(56, "e");
  start(50, "g", "Update the docs", "haiku"); step(52.5, 2.6, "g", "Edit", { file_path: "docs/tax.md" }); step(56.5, 2.6, "g", "Edit", { file_path: "CHANGELOG.md" }); end(60.5, "g");
  start(55.5, "f", "Review the fix", "opus"); step(58, 2.4, "f", "Read", { file_path: "cart/tax.py" }); step(61.5, 2.4, "f", "Read", { file_path: "tests/test_tax.py" }); step(65, 3.6, "f", "Bash", { description: "Run all the tests" }); end(70, "f");
  step(72, 2.2, "lead", "Bash", { description: "Show what changed" }); say(75, "lead", "fable");
  put(77, "lead", "run_end", { status: "ok", answer: "Tax was rounded on every line. It is now rounded once for the order, with a test that failed before and passes now." });
  return { events: out.map((e, i) => ({ ...e, i })).sort((p, q) => p.t - q.t || p.i - q.i), length: 86,
    files: ["cart/checkout.py", "cart/tax.py", "cart/money.py", "cart/invoice.py", "cart/items.py", "api/orders.py", "api/users.py", "tests/test_tax.py", "tests/test_cart.py", "docs/tax.md", "docs/setup.md", "shop/CHANGELOG.md"].map((f) => f.replace("shop/CHANGELOG.md", "CHANGELOG.md")) };
})();
