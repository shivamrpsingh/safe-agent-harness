"""`safe-agent-harness init` - install the skill, commands, and rules into a repo.

    uvx safe-agent-harness init            # interactive
    uvx safe-agent-harness init --all      # Claude Code + Cursor + AGENTS.md
    uvx safe-agent-harness init --claude --cursor
"""
from __future__ import annotations

import argparse
import shutil
import sys
from importlib.resources import files
from pathlib import Path

def _bundle():
    """Wheel installs ship files under _bundle; source checkouts use the repo folders."""
    b = files("safe_agent_harness") / "_bundle"
    if b.is_dir():
        return {"skill": b / "skill", "commands": b / "commands", "adapters": b / "adapters"}
    repo = Path(__file__).resolve().parents[2]
    return {"skill": repo / "skills" / SKILL,
            "commands": repo / "commands", "adapters": repo / "adapters"}
SKILL = "sarathi"
MARK = "<!-- sarathi -->"


def _copy_tree(src, dst: Path) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        target = dst / item.name
        if item.is_dir():
            _copy_tree(item, target)
        else:
            target.write_bytes(item.read_bytes())


def _append_once(path: Path, text: str) -> str:
    existing = path.read_text() if path.exists() else ""
    if MARK in existing:
        return "already present"
    path.write_text(existing + ("\n\n" if existing else "") + f"{MARK}\n{text}")
    return "updated" if existing else "created"


def install(root: Path, claude: bool, cursor: bool, agents: bool) -> list[str]:
    done = []
    B = _bundle()
    adapters = B["adapters"]
    count = sum(1 for _ in B["commands"].iterdir())
    # Claude Code reads AGENTS.md only while there is no CLAUDE.md, so a new CLAUDE.md that
    # did not import it would silently drop the team's own rules.
    hides = claude and (root / "AGENTS.md").exists() and not (root / "CLAUDE.md").exists()
    if cursor or agents:            # the folder Codex, Gemini CLI, Cursor and others look in
        _copy_tree(B["skill"], root / ".agents" / "skills" / SKILL)
        done.append(f".agents/skills/{SKILL}/")
    if claude:
        _copy_tree(B["skill"], root / ".claude" / "skills" / SKILL)
        _copy_tree(B["commands"], root / ".claude" / "commands")
        if hides:
            (root / "CLAUDE.md").write_text("@AGENTS.md\n")
        r = _append_once(root / "CLAUDE.md", (adapters / "CLAUDE.md.snippet").read_text())
        rules = root / ".claude" / "rules"
        rules.mkdir(parents=True, exist_ok=True)
        if not (rules / f"{SKILL}.md").exists():        # yours to edit once it is there
            (rules / f"{SKILL}.md").write_text((adapters / "claude-rule.md").read_text())
        done += [f".claude/skills/{SKILL}/", f".claude/commands/ ({count})",
                 f".claude/rules/{SKILL}.md", f"CLAUDE.md ({r})"]
    if cursor:
        rules = root / ".cursor" / "rules"
        rules.mkdir(parents=True, exist_ok=True)
        (rules / f"{SKILL}.mdc").write_text((adapters / "cursor-rule.mdc").read_text())
        _copy_tree(B["commands"], root / ".cursor" / "commands")
        done += [f".cursor/rules/{SKILL}.mdc", f".cursor/commands/ ({count})"]
    if agents:
        r = _append_once(root / "AGENTS.md", (adapters / "AGENTS.md.snippet").read_text())
        done.append(f"AGENTS.md ({r})")
    return done


def _load_agent(target: str):
    """Import `path.py[:name]` or `module[:name]` and return the Harness it holds."""
    import importlib
    import importlib.util

    from .core import Harness

    name = ""
    if not Path(target).is_file():
        left, _, right = target.rpartition(":")
        if left and (Path(left).is_file() or "/" not in right and "\\" not in right):
            target, name = left, right
    if Path(target).is_file():
        path = Path(target).resolve()
        sys.path.insert(0, str(path.parent))            # so the file can import its neighbours
        spec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[path.stem] = module
        spec.loader.exec_module(module)
    else:
        module = importlib.import_module(target)
    names = [name] if name else ["agent", "harness", "build", "make_agent", "create_agent"]
    for candidate in names:
        value = getattr(module, candidate, None)
        if value is None:
            continue
        if not isinstance(value, Harness) and callable(value):
            value = value()
        if isinstance(value, Harness):
            return value
    raise SystemExit(f"No Harness found in {target}. Name it, as in {target}:my_agent, or give "
                     "a function that takes no arguments and returns one.")


def _slug(text: str) -> str:
    import re
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    if not slug or slug[0].isdigit():
        raise SystemExit("Give the agent a name that starts with a letter.")
    return slug[:-6] if slug.endswith("_agent") else slug


def scaffold(name: str, root: Path) -> list[Path] | None:
    """Write `<name>_agent.py` and its test. Returns None if either file already exists."""
    from ._templates import AGENT, TEST
    slug = _slug(name)
    title = slug.replace("_", " ").capitalize()
    files = {root / f"{slug}_agent.py": AGENT, root / f"test_{slug}_agent.py": TEST}
    if any(path.exists() for path in files):
        return None
    root.mkdir(parents=True, exist_ok=True)
    for path, text in files.items():
        path.write_text(text.replace("__SLUG__", slug).replace("__TITLE__", title),
                        encoding="utf-8")
    return list(files)


def _ask(q: str) -> bool:
    try:
        return input(f"{q} [Y/n] ").strip().lower() in ("", "y", "yes")
    except EOFError:
        return False


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="safe-agent-harness")
    sub = p.add_subparsers(dest="cmd")
    i = sub.add_parser("init", help="install the skill into this repo")
    i.add_argument("--claude", action="store_true", help="Claude Code")
    i.add_argument("--cursor", action="store_true", help="Cursor")
    i.add_argument("--agents", action="store_true", help="AGENTS.md (Codex, Copilot, Windsurf, Gemini CLI)")
    i.add_argument("--all", action="store_true")
    i.add_argument("--path", default=".", help="repo root (default: current dir)")
    sub.add_parser("version")
    e = sub.add_parser("evals-from-failures",
                       help="turn a failures.jsonl file into draft eval cases")
    e.add_argument("failures", help="path of the FailureLog file")
    e.add_argument("-o", "--output", help="write the cases here (default: print them)")
    n = sub.add_parser("new", help="write a working agent and its tests to start from")
    n.add_argument("name", help="what to call the agent, for example 'invoice helper'")
    n.add_argument("--path", default=".", help="folder to write into (default: current dir)")
    au = sub.add_parser("audit", help="check an agent's configuration against the pointers")
    au.add_argument("target", help="path/to/agent.py or module, optionally :name of the Harness")
    au.add_argument("--ignore", nargs="*", default=[], metavar="ID",
                    help="finding ids to accept, for example P1.single-model")
    au.add_argument("--env", choices=["dev", "staging", "production"],
                    help="check it as it would run there (default: AGENT_ENV, or dev)")
    au.add_argument("--json", action="store_true", help="print the findings as JSON")
    ho = sub.add_parser("handoff", help="write the page a team needs to take over an agent")
    ho.add_argument("target", help="path/to/agent.py or module, optionally :name of the Harness (its file is run)")
    ho.add_argument("-o", "--output", default="HANDOFF.md", help="the page (default: HANDOFF.md)")
    ho.add_argument("--env", choices=["dev", "staging", "production"], default="production",
                    help="describe it as it would run there (default: production)")
    ho.add_argument("--check", action="store_true",
                    help="write nothing; fail when the page is out of date or a line is still open")
    r = sub.add_parser("report", help="count what happened in a trace file and what to fix")
    r.add_argument("trace", help="a JSONL trace file")
    r.add_argument("--json", action="store_true", help="print the numbers as JSON")
    lv = sub.add_parser("live", help="turn the live working view on or off for this project")
    lv.add_argument("state", nargs="?", choices=["on", "off"], help="omit to see the setting")
    lv.add_argument("--path", default=".", help="repo root (default: current dir)")
    for name, text in (("detail", "sets watch, trace, and eval together"),
                       ("watch", "how much the page shows"),
                       ("trace", "how much of each argument and result is recorded"),
                       ("eval", "how often runs are checked; full asks a model and costs tokens")):
        lv.add_argument(f"--{name}", choices=["lite", "standard", "full"], help=text)
    lv.add_argument("--checks", nargs="+", choices=["task", "model", "system"],
                    help="which checks run (default: all three)")
    al = sub.add_parser("alerts", help="show in the live view when Claude Code asks for permission")
    al.add_argument("state", nargs="?", choices=["on", "off"], help="omit to see the setting")
    al.add_argument("--path", default=".", help="the folder it is for (default: current dir)")
    al.add_argument("--everywhere", action="store_true", help="for every folder: writes your own Claude Code settings")
    se = sub.add_parser("selfeval", help="check that the live view notices what goes wrong")
    se.add_argument("--min", type=float, default=0.0, metavar="SCORE",
                    help="exit with 1 below this score, for example 0.95")
    se.add_argument("--json", action="store_true", help="print the result as JSON")
    pf = sub.add_parser("proof", help="the proof card of a task: what was asked, what changed, which checks passed")
    pf.add_argument("--code", default=".", metavar="FOLDER", help="the folder your coding agents work in (default: this one)")
    pf.add_argument("--trace", metavar="FILE", help="read a JSONL trace file instead")
    pf.add_argument("--back", type=int, default=0, metavar="N", help="the Nth task before the latest one")
    pf.add_argument("--hours", type=float, default=24.0, help="how far back to look for sessions (default: 24)")
    pf.add_argument("--json", action="store_true", help="print the card as JSON")
    w = sub.add_parser("watch", help="show runs live in the browser")
    w.add_argument("trace", nargs="?", help="a JSONL trace file to follow (default: demo run)")
    w.add_argument("--port", type=int, default=8765)
    w.add_argument("--no-browser", action="store_true", help="do not open a browser tab")
    w.add_argument("--code", nargs="?", const=".", metavar="FOLDER",
                   help="show the coding agents at work in a folder (default: this one), read from the "
                        "session files Claude Code already writes. This is also what happens with no "
                        "trace file when the folder has a recent session.")
    w.add_argument("--demo", choices=["story", "endings"],
                   help="play a scripted demo instead: 'story' is one change to a codebase from plan to "
                        "release; 'endings' is one run for each way a run can end, limits included")
    w.add_argument("--term", action="store_true", help="show the runs in this terminal instead: no browser, no server")
    w.add_argument("--once", action="store_true", help="with --term: print one frame and stop")
    w.add_argument("--window", type=float, default=60.0,
                   help="with --term: seconds of work the lanes cover (0 for the whole trace)")
    a = p.parse_args(argv)

    if a.cmd == "version":
        from . import __version__
        print(__version__)
        return 0
    if a.cmd == "evals-from-failures":
        from .evals import draft_cases_from_failures
        source = draft_cases_from_failures(a.failures)
        if a.output:
            Path(a.output).write_text(source, encoding="utf-8")
            print(f"wrote {a.output}")
        else:
            print(source)
        return 0
    if a.cmd == "new":
        written = scaffold(a.name, Path(a.path))
        if written is None:
            print("Those files already exist. Nothing was written.")
            return 1
        agent_file, test_file = written
        print(f"  + {agent_file}\n  + {test_file}\n")
        print(f"Run it:    python {agent_file.name}")
        print(f"Watch it:  WATCH=1 python {agent_file.name}")
        print(f"Check it:  safe-agent-harness audit {agent_file.name}")
        print(f"Test it:   pytest -q {test_file.name}")
        return 0
    if a.cmd == "report":
        import json

        from .evals import process_report
        data = process_report(a.trace)
        if a.json:
            print(json.dumps(data, indent=2))
            return 0
        for key, value in data.items():
            if key != "look_at":
                print(f"{key:<20} {value}")
        print("\nLook at first:" if data["look_at"] else "\nNothing stands out.")
        for line in data["look_at"]:
            print(f"  - {line}")
        return 0
    if a.cmd == "audit":
        if a.env:                           # set before the agent's file is imported
            import os
            os.environ["AGENT_ENV"] = a.env
        report = _load_agent(a.target).audit(ignore=a.ignore)
        print(report.model_dump_json(indent=1) if a.json else report.summary())
        return 0 if report.ok else 1
    if a.cmd == "handoff":
        import os

        from . import handoff
        os.environ["AGENT_ENV"] = a.env
        agent, out = _load_agent(a.target), Path(a.output)
        before = out.read_text(encoding="utf-8") if out.exists() else ""
        if before and handoff.END not in before:
            print(f"{out} was not written by handoff, so it was left alone. Choose another name with -o.")
            return 1
        if not a.check:
            before = handoff.page(agent, before)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(before, encoding="utf-8")
            print(f"wrote {out}")
        wrong = handoff.problems(agent, before)
        for line in wrong:
            print(f"  - {line}")
        return 1 if a.check and wrong else 0
    if a.cmd == "live":
        import os

        from .viz import SWITCH_ENV, save_settings, settings
        new = {"live": a.state, "detail": a.detail, "watch": a.watch, "trace": a.trace,
               "eval": a.eval, "checks": " ".join(a.checks) if a.checks else None}
        if any(v is not None for v in new.values()):
            print(f"wrote {save_settings(a.path, **new)}")
        cfg = settings(a.path)
        print(f"The live working view is {'on' if cfg['live'] else 'off'}.")
        print(f"Detail: watch {cfg['watch']}, trace {cfg['trace']}, eval {cfg['eval']}. "
              f"Checks: {', '.join(cfg['checks'])}.")
        if os.getenv(SWITCH_ENV) or os.getenv("SARATHI_DETAIL"):
            print(f"{SWITCH_ENV} or SARATHI_DETAIL is set, and it wins over the file.")
        return 0
    if a.cmd == "alerts":
        from . import alerts
        if not Path(a.path).is_dir():
            print(f"nothing was changed: {a.path} is not a folder")
            return 1
        where, everywhere = alerts.settings_file(a.path), alerts.settings_file(None)
        if a.state:
            file = everywhere if a.everywhere else where
            try:
                alerts.switch(file, a.state == "on")
            except (OSError, ValueError) as e:
                print(f"nothing was changed: {e}")
                return 1
            print(f"{'added to' if a.state == 'on' else 'taken out of'} {file}")
        print("Permission alerts are " + ("on in every folder" if alerts.is_on(everywhere) else "off" if a.everywhere else
              f"{'on' if alerts.is_on(where) else 'off'} in this folder")
              + ". They only tell the live view that a prompt is open; they cannot answer it.")
        return 0
    if a.cmd == "selfeval":
        import json

        from .selfeval import selfeval
        r = selfeval()
        if a.json:
            print(json.dumps(r, indent=2))
        else:
            print(f"Live view self-evaluation: {r['score']:.1%} of {r['cases']} cases passed")
            for key, label in (("problems_noticed", "problem runs noticed"),
                               ("clean_runs_left_alone", "clean runs left alone"),
                               ("dev", "dev cases"), ("held", "held-out cases")):
                print(f"  {label:<24}{r[key]:.1%}")
            for row in r["failed"]:
                print(f"  not passed [{row['split']}] {row['name']}: {row['why']}")
        return 0 if r["score"] >= a.min else 1
    if a.cmd == "proof":
        import json

        from .proof import card, tasks
        events: list[dict] = []
        if a.trace:
            try:
                lines = Path(a.trace).read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError as e:
                print(f"{a.trace} cannot be read: {e.strerror}", file=sys.stderr)
                return 1
            for line in lines:
                try:
                    events.append(json.loads(line))
                except ValueError:
                    continue
        else:
            from .sessions import Watcher
            Watcher(a.code, lambda line: events.append(json.loads(line)), hours=a.hours, keep=a.back + 1).step()
        given = tasks(events)
        if len(given) <= a.back:
            print(f"No such task: {len(given)} found in {a.trace or Path(a.code).resolve()}. Use --hours to look further back.", file=sys.stderr)
            return 1
        found = card(events, given[-1 - a.back])
        print(json.dumps(found, indent=2) if a.json else found["markdown"], end="\n" if a.json else "")
        return 0
    if a.cmd == "watch":
        code = a.code
        if not (a.trace or a.demo or code):          # nothing named: your own sessions if there are any
            from .sessions import find
            code = "." if find(".") else None
        if code and not Path(code).is_dir():
            print(f"{code} is not a folder", file=sys.stderr)
            return 1
        if a.term:
            from .term import watch_term
            return watch_term(a.trace, once=a.once, window=a.window, demo=a.demo or "story", code=code)
        from .viz import watch
        return watch(a.trace, port=a.port, open_browser=not a.no_browser, demo=a.demo or "story", code=code)
    if a.cmd != "init":
        p.print_help()
        return 1

    claude, cursor, agents = a.claude or a.all, a.cursor or a.all, a.agents or a.all
    if not (claude or cursor or agents):
        if not sys.stdin.isatty():
            print("No target given. Use --claude, --cursor, --agents, or --all.")
            return 1
        claude = _ask("Install for Claude Code?")
        cursor = _ask("Install for Cursor?")
        agents = _ask("Add to AGENTS.md (Codex, Copilot, Windsurf, Gemini CLI)?")

    root = Path(a.path).resolve()
    for line in install(root, claude, cursor, agents):
        print(f"  + {line}")
    print("\nDone. Try: /sarathi-new a support agent that looks up orders and issues refunds\n      /sarathi-help lists the levels and commands.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
