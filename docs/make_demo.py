"""Build docs/demo.gif and docs/demo.mp4: a short tour of Sarathi.

    python docs/make_demo.py

Needs Chrome (or Edge) and ffmpeg. Set CHROME or FFMPEG to their paths if they are not found.
No API key is used: the runs come from the scripted demo in the package.

How it works: title and code slides are small HTML pages. The run itself is the real live
view page, loaded with the trace events up to each step and screenshotted in a headless
browser. ffmpeg joins the frames.
"""
from __future__ import annotations

import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from safe_agent_harness import Tracer
from safe_agent_harness._demo import _lost_reply, _too_large, _went_right
from safe_agent_harness._live_page import PAGE

W, H = 1280, 720
DOCS = Path(__file__).resolve().parent


def find(env: str, names: list[str], paths: list[str]) -> str:
    if os.environ.get(env):
        return os.environ[env]
    for name in names:
        hit = shutil.which(name)
        if hit:
            return hit
    for path in paths:
        if Path(path).is_file():
            return path
    sys.exit(f"Could not find {names[0]}. Set the {env} environment variable to its path.")


CHROME = find("CHROME", ["google-chrome", "chromium", "chrome", "msedge"], [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
])
FFMPEG = find("FFMPEG", ["ffmpeg"], [])

CSS = """
* { box-sizing: border-box; }
body { margin: 0; width: 1280px; height: 720px; background: #0b0b0b; color: #efefef;
  font: 22px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; display: grid;
  place-items: center; }
.wrap { width: 1080px; }
h1 { font-size: 84px; margin: 0; font-weight: 700; letter-spacing: -0.02em; }
h2 { font-size: 40px; margin: 0 0 26px; font-weight: 650; }
.step { color: #338ced; font-weight: 650; }
p { margin: 14px 0 0; color: #9c9c9c; font-size: 26px; }
p b { color: #efefef; font-weight: 600; }
pre { margin: 0; background: #191919; border: 1px solid rgba(255,255,255,0.10);
  border-radius: 12px; padding: 22px 26px; font: 19px/1.55 ui-monospace, "Cascadia Mono",
  Consolas, monospace; color: #efefef; overflow: hidden; }
.file { color: #9c9c9c; font: 16px ui-monospace, Consolas, monospace; margin-bottom: 8px; }
.k { color: #9887ef; } .s { color: #53c556; } .c { color: #9c9c9c; }
.hl { background: #14253a; display: inline-block; width: 100%; margin: 0 -26px;
  padding: 0 26px; border-left: 3px solid #338ced; }
ul { margin: 22px 0 0; padding: 0; list-style: none; }
li { margin: 9px 0; color: #9c9c9c; font-size: 23px; }
li b { color: #efefef; font-weight: 600; }
.pill { display: inline-block; margin-top: 30px; background: #191919; border-radius: 10px;
  border: 1px solid rgba(255,255,255,0.10); padding: 12px 20px;
  font: 22px ui-monospace, Consolas, monospace; }
.center { text-align: center; }
.prompt { color: #338ced; }
"""


def page(body: str) -> str:
    return f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style></head>" \
           f"<body><div class='wrap'>{body}</div></body></html>"


def code(source: str, highlight: tuple[str, ...] = ()) -> str:
    """Escape the code and mark keywords, strings, comments, and highlighted lines."""
    out = []
    for line in source.strip("\n").split("\n"):
        text = html.escape(line)
        if line.strip().startswith("#"):
            text = f"<span class='c'>{text}</span>"
        else:
            for word in ("class ", "def ", "return ", "lambda "):
                text = text.replace(word, f"<span class='k'>{word}</span>")
            for word in ("@tool",):
                text = text.replace(word, f"<span class='k'>{word}</span>")
        if any(mark in line for mark in highlight):
            text = f"<span class='hl'>{text}</span>"
        out.append(text)
    return "<pre>" + "\n".join(out) + "</pre>"


TOOL_CODE = '''
class RefundArgs(BaseModel):
    order_id: str = Field(pattern=r"^[A-Z]\\d{1,6}$")
    amount: float = Field(gt=0, le=1000)
    reason: str = Field(min_length=3, max_length=200)

@tool("refund", "Refund an order", RefundArgs, risk=Risk.IRREVERSIBLE)
def refund(a: RefundArgs):
    return f"Refunded ${a.amount:.2f} on {a.order_id} ({a.reason})"
'''

HARNESS_CODE = '''
# small refunds run; larger ones go to a person
APPROVER = policy_approver({"refund": lambda a: a["amount"] <= 50},
                           escalate=cli_approver)

agent = Harness(models, TOOLS, approver=APPROVER, system=SYSTEM,
                output_validator=OutputValidator(),
                budget=lambda: Budget(max_steps=6),
                tracer=Tracer(LiveView()))

agent.run("u1", "s1", "Order A1 arrived broken, please refund it.")
'''

SLIDES = {
    "title": page("<div class='center'><h1>Sarathi</h1>"
                  "<p>One driver, every rein in hand.</p>"
                  "<p style='margin-top:34px'><b>A harness for AI agents.</b> The model proposes. "
                  "The harness decides what runs.</p>"
                  "<div class='pill'>pip install safe-agent-harness</div></div>"),
    "tool": page("<h2><span class='step'>1.</span> Give every tool a risk tier</h2>"
                 "<div class='file'>examples/support_agent.py</div>"
                 + code(TOOL_CODE, ("risk=Risk.IRREVERSIBLE",)) +
                 "<ul><li><b>Bad arguments</b> are rejected before the tool runs.</li>"
                 "<li><b>Irreversible</b> tools need approval, and run once per key.</li></ul>"),
    "harness": page("<h2><span class='step'>2.</span> Let the harness decide</h2>"
                    "<div class='file'>examples/support_agent.py</div>"
                    + code(HARNESS_CODE, ("approver=APPROVER", "budget=", "tracer=")) +
                    "<ul><li>The rules are <b>code</b>. A prompt cannot talk its way around them."
                    "</li></ul>"),
    "assistant": page("<h2><span class='step'>3.</span> Or ask your coding assistant</h2>"
                      "<pre><span class='prompt'>&gt;</span> /sarathi-new a support agent that looks up orders and issues refunds\n"
                      "<span class='prompt'>&gt;</span> /sarathi-audit src/agents/\n"
                      "<span class='prompt'>&gt;</span> /sarathi strict\n"
                      "<span class='prompt'>&gt;</span> /sarathi-watch</pre>"
                      "<ul><li>Works in <b>Claude Code</b>, <b>Cursor</b>, and tools that read "
                      "<b>AGENTS.md</b>.</li>"
                      "<li>Levels: <b>advise</b>, <b>guard</b>, <b>strict</b>, or <b>off</b>.</li></ul>"),
    "watch": page("<div class='center'><h2>Now watch a run</h2>"
                  "<p>Order A1 arrived broken. The customer wants a refund.</p></div>"),
    "large": page("<div class='center'><h2>What if the refund is $900?</h2>"
                  "<p>Policy allows $50 without a person.</p></div>"),
    "lost": page("<div class='center'><h2>What if the payment provider never replies?</h2>"
                 "<p>The refund may have gone through. Sending it again could pay twice.</p></div>"),
    "end": page("<div class='center'><h1>Sarathi</h1>"
                "<div class='pill'>pip install safe-agent-harness</div><br>"
                "<div class='pill'>uvx safe-agent-harness init</div><br>"
                "<div class='pill'>safe-agent-harness watch</div>"
                "<p style='margin-top:34px'>github.com/shivamrpsingh/safe-agent-harness</p></div>"),
}


def shot(url: str, out: Path, profile: Path, wait_ms: int) -> None:
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    f"--window-size={W},{H}", f"--timeout={wait_ms}",
                    f"--user-data-dir={profile}", f"--screenshot={out}", url],
                   capture_output=True, timeout=90, check=False)
    if not out.is_file():
        sys.exit(f"Chrome did not write {out.name}")


def live_page(events: list[dict]) -> str:
    """The live view page with these events already loaded, so a screenshot never races it."""
    data = json.dumps(events).replace("</", "<\\/")       # tool output can contain markup
    feed = (f"window.SARATHI_FREEZE = true; const EVENTS = {data}; EVENTS.forEach(onEvent);"
            "render(); drawScene();"
            "document.getElementById('conn').classList.add('on');"
            "document.getElementById('connText').textContent = 'Live';")
    assert "connect();\n</script>" in PAGE
    return PAGE.replace("connect();\n</script>", feed + "\n</script>")


def record(scenario) -> list[dict]:
    """Run a scripted scenario and return its trace events with steady timestamps."""
    lines: list[str] = []
    scenario(Tracer(lines.append))
    events = [json.loads(line) for line in lines]
    start = events[0]["ts"]
    for i, event in enumerate(events):
        event["ts"] = start + i * 0.6
        if event["event"] == "model_step":
            event["seconds"] = round(i * 0.6, 1)
    return events


def main() -> None:
    work = Path(tempfile.mkdtemp(prefix="sarathi-demo-"))
    profile = work / "chrome"
    frames: list[tuple[Path, float]] = []          # (image, seconds on screen)

    def slide(name: str, seconds: float) -> None:
        src = work / f"{name}.html"
        src.write_text(SLIDES[name], encoding="utf-8")
        out = work / f"slide-{name}.png"
        shot(src.as_uri(), out, profile, 400)
        frames.append((out, seconds))
        print("slide", name)

    shown: list[dict] = []                         # earlier runs stay in the run bar

    def run(name: str, scenario, step: float, hold: float) -> None:
        events = record(scenario)
        for i, event in enumerate(events):
            shown.append(event)
            src = work / f"{name}-{i:02d}.html"
            src.write_text(live_page(shown), encoding="utf-8")
            out = work / f"{name}-{i:02d}.png"
            shot(src.as_uri(), out, profile, 400)
            frames.append((out, hold if i == len(events) - 1 else step))
        print("run", name, len(events), "frames")

    slide("title", 2.6)
    slide("tool", 4.0)
    slide("harness", 4.2)
    slide("assistant", 4.0)
    slide("watch", 2.0)
    run("right", _went_right, 0.5, 3.0)
    slide("large", 2.4)
    run("large", _too_large, 0.6, 3.0)
    slide("lost", 2.8)
    run("lost", _lost_reply, 0.6, 3.5)
    slide("end", 4.0)

    listing = work / "frames.txt"
    with open(listing, "w", encoding="utf-8") as f:
        for image, seconds in frames:
            f.write(f"file '{image.as_posix()}'\nduration {seconds}\n")
        f.write(f"file '{frames[-1][0].as_posix()}'\n")      # ffmpeg needs the last one twice

    base = [FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing)]
    subprocess.run(base + ["-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "24",
                           "-movflags", "+faststart", str(DOCS / "demo.mp4")], check=True)
    subprocess.run(base + ["-vf", "fps=8,scale=960:-1:flags=lanczos,split[a][b];"
                                  "[a]palettegen=max_colors=96[p];"
                                  "[b][p]paletteuse=dither=bayer:bayer_scale=4",
                           str(DOCS / "demo.gif")], check=True)
    total = sum(seconds for _, seconds in frames)
    for name in ("demo.mp4", "demo.gif"):
        print(f"{name}: {(DOCS / name).stat().st_size / 1e6:.1f} MB")
    print(f"{len(frames)} frames, {total:.0f} seconds")
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
