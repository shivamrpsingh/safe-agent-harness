"""Turn a coding agent's review into a pass or a fail, and fail when there is no review.

    python check_findings.py run.json [prior.json] > new.json

`run.json` is what `claude -p --output-format json --json-schema ...` printed. Exit codes:
0 reviewed with nothing blocking, 1 blocking findings, 2 the review did not happen. Only
findings that are not in `prior.json` are printed, so a comment is not posted twice; one that
is still open still blocks.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

FIELDS = {"file", "line", "severity", "category", "problem", "failure", "fix"}


def findings_in(run: object) -> list[dict]:
    """The findings of a finished review. Raises ValueError for anything less than one."""
    if not isinstance(run, dict):
        raise ValueError("the output is not one JSON object")
    if run.get("is_error") or run.get("subtype") != "success":
        raise ValueError(f"the review stopped early: {run.get('subtype')} {run.get('result', '')}"[:300])
    output = run.get("structured_output")
    found = output.get("findings") if isinstance(output, dict) else None
    if not isinstance(found, list) or not all(
            isinstance(f, dict) and FIELDS <= f.keys() and f["severity"] in ("blocking", "advice")
            and all(isinstance(f[k], str) for k in FIELDS - {"line"}) for f in found):
        raise ValueError("the output has no findings in the agreed form")
    return found


def key(finding: dict) -> tuple:
    """The same problem after the lines moved. shortcut: a reworded problem counts as new."""
    return finding["file"], finding["category"], " ".join(finding["problem"].lower().split())


def main(argv: list[str]) -> int:
    try:
        found = findings_in(json.loads(Path(argv[0]).read_text()))
        prior = Path(argv[1]) if len(argv) > 1 else None
        seen = {key(f) for f in json.loads(prior.read_text())} if prior and prior.exists() else set()
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"No usable review, so this check fails: {e}", file=sys.stderr)
        return 2
    print(json.dumps([f for f in found if key(f) not in seen], indent=1))
    blocking = [f for f in found if f["severity"] == "blocking"]
    for f in blocking:
        print(f"blocking  {f['file']}:{f['line']}  {f['problem']}", file=sys.stderr)
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
