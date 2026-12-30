// node prototypes/figures/check.js   the story and overlapping calls are folded as they happened
const assert = require("assert"), fs = require("fs"), path = require("path");
const { newWorld, fold, STORY } = new Function(fs.readFileSync(path.join(__dirname, "model.js"), "utf8") + "; return { newWorld, fold, STORY };")();
const w = newWorld(STORY.files); for (const e of STORY.events) fold(w, e, e.t);
const named = (f) => [...w.files.values()].filter(f).map((x) => x.name).sort().join();
assert.equal(named((f) => f.changed), "CHANGELOG.md,invoice.py,tax.md,tax.py,test_tax.py");
assert.equal(named((f) => f.changed && !f.checked), "");
assert.equal(w.runs.filter((r) => r.state === "bad").map((r) => r.what).join(), "Run the new test");
assert.ok(w.over && [...w.agents.values()].every((a) => a.over && a.ok) && w.runs.every((r) => r.state !== "run"));
const p = newWorld(), ev = (event, more) => fold(p, { trace_id: "a", event, ...more }, 0);
ev("run_start", { agent: "a", task: "t" }); ev("tool_call", { tool: "Bash", args: { description: "one" } }); ev("tool_call", { tool: "Bash", args: { description: "two" } }); ev("tool_call", { tool: "Edit", args: { file_path: "x/y.py" } });
ev("tool_result", { tool: "Edit", status: "failed" }); ev("tool_result", { tool: "Bash", status: "ok" });
assert.deepEqual(p.runs.map((r) => r.state), ["ok", "run"]); assert.equal(p.files.get("x/y.py").changed, 0);      // an edit that failed changed nothing
ev("run_end", { status: "ok" }); assert.equal(p.runs[1].state, "left");      // never answered: neither passed nor failed
console.log("ok");
