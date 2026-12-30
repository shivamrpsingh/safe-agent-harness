"""Tell the live view the moment Claude Code asks for permission.

    safe-agent-harness alerts on        # this folder; --everywhere for all of them
    safe-agent-harness alerts off

An open permission prompt is not in the session files, so without this it looks like a step that
is still running. `on` adds two hooks to Claude Code's settings. They run this file in the
background, which means they cannot answer a prompt, change it or hold it up.

What is written down is which session asked, for which tool, and when: never the command.
This file uses the standard library only and nothing of the package, because the hook starts it by
its path with `python -I`, so that no file in the folder being worked on can be loaded by it.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

ASKS = {"AskUserQuestion", "ExitPlanMode"}      # the session file itself shows these
EVENTS = {"PermissionRequest": "", "Notification": "permission_prompt"}     # the second covers a sandboxed command's network prompt


def folder() -> Path:
    return Path(os.environ.get("SARATHI_HOME") or Path.home() / ".safe-agent-harness") / "waiting"


def note(raw: str) -> None:
    """Write down that a session asked, over what it asked before."""
    e = json.loads(raw)
    tool, session, agent = str(e.get("tool_name") or ""), str(e.get("transcript_path") or ""), str(e.get("agent_id") or "").removeprefix("agent-")
    if not session or tool in ASKS:
        return
    home = folder()
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    now = time.time()
    def key(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()[:16]
    path = home / f"{key(session)}-{key(agent)}.json"
    if not tool and any(now - f.stat().st_mtime < 60 for f in home.glob(f"{key(session)}-*.json")):
        # shortcut: taken for the reminder about the prompt already written down, which does not say if it is a helper's. A network prompt within a minute of
        # another prompt is missed; keep one file for each kind if that is seen to happen.
        return
    draft = path.with_suffix(f".{os.getpid()}")
    draft.write_text(json.dumps({"at": now, "session": session, "agent": agent, "tool": tool}), encoding="utf-8")
    draft.replace(path)
    for old in home.iterdir():
        if now - old.stat().st_mtime > 86_400:
            old.unlink(missing_ok=True)


def asked() -> dict[tuple[str, str], tuple[float, str]]:
    """What each session last asked: (session file, sub-agent id) -> (when, tool)."""
    out = {}
    try:
        for path in folder().glob("*.json"):
            try:
                e = json.loads(path.read_text(encoding="utf-8"))
                out[(str(e["session"]), str(e["agent"]))] = (float(e["at"]), str(e["tool"]))
            except (OSError, ValueError, KeyError, TypeError):
                continue
    except OSError:
        pass
    return out


def settings_file(where: str | None) -> Path:
    """This folder's private settings, or with None the user's own."""
    if where is None:
        return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "settings.json"
    return Path(where) / ".claude" / "settings.local.json"


def _ours(hook: object) -> bool:
    return isinstance(hook, dict) and any(str(a).endswith(os.path.join("safe_agent_harness", "alerts.py")) for a in hook.get("args") or [])


def is_on(path: Path) -> bool:
    try:
        hooks = json.loads(path.read_text(encoding="utf-8")).get("hooks", {})
        return any(_ours(h) for entry in hooks.get("PermissionRequest", []) for h in entry["hooks"])
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        return False


def switch(path: Path, on: bool) -> None:
    """Add or take out our two hooks. Everything else in the file stays; a file that cannot be read is left alone."""
    path = path.resolve()                   # a settings file that is a link stays one
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if not isinstance(data, dict) or not isinstance(data.setdefault("hooks", {}), dict) \
            or not all(isinstance(data["hooks"].get(event, []), list) for event in EVENTS):
        raise ValueError(f"{path} does not look like Claude Code settings")
    for event, matcher in EVENTS.items():
        rest = []
        for entry in data["hooks"].get(event, []):      # a hook of yours beside ours stays
            hooks = entry.get("hooks") if isinstance(entry, dict) else None
            if not isinstance(hooks, list) or not any(map(_ours, hooks)):
                rest.append(entry)
            elif kept := [h for h in hooks if not _ours(h)]:
                rest.append({**entry, "hooks": kept})
        if on:
            rest.append({**({"matcher": matcher} if matcher else {}),
                         "hooks": [{"type": "command", "command": sys.executable, "args": ["-I", str(Path(__file__).resolve())], "async": True, "timeout": 10}]})
        if rest:
            data["hooks"][event] = rest
        else:
            data["hooks"].pop(event, None)
    if not data["hooks"]:
        del data["hooks"]
    if not data and not on:
        path.unlink(missing_ok=True)        # it held nothing but this
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_name(path.name + ".new")
    try:
        with open(os.open(draft, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:     # it can hold keys
            f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        if path.exists():
            draft.chmod(path.stat().st_mode & 0o777)
        draft.replace(path)
    finally:
        draft.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        note(sys.stdin.read())
    except Exception:                       # noqa: BLE001, S110 - an alert that fails must never be the coding tool's problem
        pass
