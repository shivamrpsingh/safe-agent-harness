"""The proof card: what a task's own events say was checked, and what they do not."""
import json
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request

import pytest
from test_v070_sessions import rec, said, use

from safe_agent_harness.checks import checks, outward
from safe_agent_harness.cli import main
from safe_agent_harness.proof import TestsSoFar, card, markdown, tasks
from safe_agent_harness.proof import test_changes as changes_to_tests
from safe_agent_harness.sessions import Watcher
from safe_agent_harness.viz import LiveView


def answer(t, tool_id, text="", error=False, patch=None, path=""):
    more = {"toolUseResult": {"filePath": path, "structuredPatch": [{"lines": patch}]}} if patch else {}
    return rec("user", t, message={"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": tool_id, "content": text, "is_error": error}]}, **more)


@pytest.fixture
def shop(tmp_path, monkeypatch):
    """A coding session in a folder: call it with more lines, get the card of its latest task and all events."""
    folder = tmp_path / "shop"
    folder.mkdir()
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    home = tmp_path / "claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(folder.resolve()))
    home.mkdir(parents=True)
    lines = [rec("user", 1, message={"role": "user", "content": "Fix the total"}, origin={"kind": "human"}, cwd=str(folder))]

    def add(*new):
        lines.extend(new)
        (home / "s1.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        events = []
        Watcher(folder, lambda line: events.append(json.loads(line))).step()
        return card(events, tasks(events)[-1]), events
    add.folder = folder
    return add


def step(t, tool_id, name, reply, **args):
    return said(t, f"m{t}", use(tool_id, name, **args)), reply


def test_work_taken_up_again_after_a_wait_is_the_same_task(shop):
    code = str(shop.folder / "total.py")
    shop(*step(2, "a", "Edit", answer(3, "a", patch=["-x = 1", "+x = 2"], path=code), file_path=code),
         said(4, "m4", {"type": "text", "text": "The tests run in the background."}, stop="end_turn"),
         rec("user", 5, message={"role": "user", "content": "<task-notification>finished</task-notification>"}, origin={"kind": "task"}))
    c, events = shop(*step(6, "b", "Bash", answer(7, "b", "9 passed"), command="pytest -q"))
    assert (c["verdict"], c["files"], len(tasks(events))) == ("Checks passed", ["total.py"], 1)
    c, events = shop(rec("user", 8, message={"role": "user", "content": "Now the tax"}, origin={"kind": "human"}))
    assert (c["asked"], c["files"], len(tasks(events))) == ("Now the tax", [], 2)


def test_a_pass_is_only_told_as_one_when_it_covers_the_work(shop):
    code, tests = str(shop.folder / "total.py"), str(shop.folder / "tests/test_total.py")
    c, _ = shop(*step(2, "a", "Edit", answer(3, "a", patch=["-x = 1", "+x = 2"], path=code), file_path=code))
    assert (c["verdict"], c["files"]) == ("No check was seen", ["total.py"])
    c, _ = shop(*step(4, "b", "Bash", answer(5, "b", "1 passed"), command="pytest -q -k total"))
    assert (c["verdict"], c["level"]) == ("Only part of the tests passed", "warn")
    c, _ = shop(*step(6, "c", "Bash", answer(7, "c", "9 passed"), command="ruff check . && pytest -q"))
    assert (c["verdict"], c["level"]) == ("Checks passed", "good")
    c, _ = shop(*step(8, "d", "Edit", answer(9, "d", patch=["-def test_zero():", "-    assert total([]) == 0"], path=tests), file_path=tests))
    assert c["verdict"] == "Changed since the tests passed"
    c, events = shop(*step(10, "e", "Bash", answer(11, "e", "8 passed"), command="pytest -q"))
    assert c["verdict"] == "Passed, but the tests were changed" and "1 test removed or renamed: test_zero" in c["open"]
    assert [e.get("note") for e in events if e["event"] == "tool_result" and e.get("check") == "passed"] == [
        "only part of the tests ran", None, "the tests themselves were changed"]
    # A later run of one file does not hide that the whole failed.
    c, _ = shop(*step(12, "f", "Bash", answer(13, "f", "1 failed", error=True), command="pytest -q"),
                *step(14, "g", "Bash", answer(15, "g", "2 passed"), command="pytest tests/test_other.py"))
    assert c["verdict"] == "Checks failed"


# After an edit of total.py: each entry is the commands that followed, with what they printed, and True where they failed.
RED_OR_UNSURE = {
    "another suite is out of date": [("pytest -q", "9 passed"), "edit", ("npm test", "")],
    "another suite says nothing": [("pytest -q", "9 passed"), ("npx playwright test | tail -1", "done")],
    "the same check failed in another folder": [("cd api && npm test", "1 failed", True), ("cd web && npm test", "")],
    "a different part passed after one failed": [("pytest services/a", "1 failed", True), ("pytest services/b", "2 passed"), ],
    "moved to the background": [("pytest -q", "..F..\nCommand did not complete within its 120s timeout and was moved to the background (ID: b).")],
    "no tests in go": [("go test ./...", "?   x/cart [no test files]")],
    "no tests in cargo": [("cargo test", "running 0 tests\ntest result: ok. 0 passed; 0 failed")],
    "all skipped": [("pytest -q", "5 skipped in 0.1s")],
    "only listed": [("pytest --co", "9 tests collected")],
    "two checks, one set of words": [("npm test; pytest -q", "sh: jest: command not found\n9 passed")],
    "inside an echo": [("echo $(pytest -q)", "1 failed, 8 passed")],
    "only the line that hides it": [("npx vitest run | tail -1", "      Tests  50 passed (50)")],
    "written to a file": [("pytest -q > log; echo done", "done")],
    "its failure is thrown away": [("pytest -q || true", "1 failed, 8 passed")],
    "a comment with an apostrophe": [("pytest -q", "9 passed"), ("# don't stop\npytest -q | tail -3\n# it's ok", "1 failed, 8 passed")],
    "started another way": [("pytest -q", "9 passed"), ("uv run --with x pytest -q", "1 failed", True)],
    "the tests of another package": [("cd api && npm test", "")],
    "it runs only when something else fails": [("ls tests || pytest -q", "test_a.py")],
    "a filter that drops the failures": [("pytest -q | grep -oE '[0-9]+ passed'", "9 passed")],
    "an error beside the passes": [("pytest -q | tail -3", "9 passed, 1 error in 2.0s")],
    "make had nothing to do": [("make test", "make: 'test' is up to date.")],
    "no such script": [("npm test --if-present", "")],
    "built without its tests": [("./gradlew build -x test", "BUILD SUCCESSFUL")],
    "one package of many": [("npm test -w packages/a", "9 passed")],
    "arguments given to make": [('make test ARGS="-k total"', "1 passed")],
    "a fixer ran after the tests": [("pytest -q && ruff check --fix . # sed", "9 passed")],
    "failed behind env": [("pytest -q", "9 passed"), ("env X=1 pytest -q", "1 failed", True)],
    "failed inside bash -c": [("pytest -q", "9 passed"), ("bash -c 'pytest -q'", "1 failed", True)],
    "failed in a command it does not know": [("pytest -q", "9 passed"), ("./run-all.sh", "1 failed, 8 passed", True)],
    "jest does not settle npm test": [("npm test", "1 failed", True), ("npx jest", "9 passed")],
    "another folder's script does not settle it": [("cd web && npx jest", "1 failed", True), ("npm test", "9 passed")],
    "a tool that only sounds like a test": [("mcp__ci__run_tests", "3 failed, 2 passed")],
    "it passed while the edits were stashed": [("pytest -q", "1 failed", True), ("git stash", "Saved working directory"), ("pytest -q", "9 passed"), ("git stash pop", "On branch main\nYour branch is up to date with 'origin/main'.\nDropped")],
    "it passed on another branch": [("pytest -q", "1 failed", True), ("git switch main", "Switched"), ("pytest -q", "9 passed"), ("git switch fix", "Switched")],
    "it passed on another branch, in one command": [("git checkout main && pytest -q; git checkout -", "9 passed")],
    "it passed on another branch, with a tool of your own": [("git switch main", "Switched"), ("mcp__ci__run_tests", "9 passed"), ("git switch fix", "Switched")],
    "it passed on another branch, and left at once": [("git switch main", "Switched"), ("pytest -q; git switch -", "9 passed")],
    "a file was deleted after": [("pytest -q", "9 passed"), ("rm src/cart.py", "")],
    "a file was deleted by a command that failed later": [("pytest -q", "9 passed"), ("rm src/cart.py && grep -r cart src", "", True)],
    "a page with brackets in its name was deleted after": [("pytest -q", "9 passed"), ("rm 'app/[id]/page.tsx'", "")],
    "a folder was deleted after": [("pytest -q", "9 passed"), ("rm -rf src/old", "")],
    "a folder was deleted after, with git": [("pytest -q", "9 passed"), ("rm -rf scratch && git -C . rm -r cart", "rm 'cart/a.py'")],
    "a type check of one file after all failed": [("mypy .", "Found 3 errors in 2 files (checked 9 source files)", True), ("mypy cart.py", "Success: no issues found"), ("pytest -q", "9 passed")],
    "tests with an error of their own": [("npx vitest run && npx tsc --noEmit", " Test Files  1 passed (1)\n      Tests  3 passed (3)\n     Errors  1 error", True), ("npx tsc --noEmit", "")],
    "a lint of a folder after all failed": [("npx eslint .", "\u2716 1 problem (1 error, 0 warnings)", True), ("npx eslint --quiet src", ""), ("npm test", "9 passed")],
    "one Go package after another": [("go vet ./cart/tax", "vet: x", True), ("go vet ./cart", ""), ("go test ./...", "ok  \tx\t0.1s")],
    "the script's own type check failed": [("npm test && npm run lint", "> x@1 test\n> jest && tsc\n\nTest Suites: 1 passed, 1 total\nTests: 9 passed, 9 total\na.ts(3,5): error TS2307: x", True), ("npm run lint", "")],
    "a long output that was put in a file": [("make test | tee log", "<persisted-output>\nOutput too large (90KB). Full output saved to: /x\n\nPreview (first 2KB):\n9 passed in 0.1s")],
    "put away before the tests": [("git stash", "Saved working directory"), ("pytest -q", "9 passed")],
    "put away, and another file changed": [("git stash && git pull", "Saved working directory"), ("mcp__fs__write_file", "ok"), ("pytest -q", "9 passed")],
    "two stashes, one taken out": [("git stash", "Saved"), "edit", ("git stash", "Saved"), ("git stash pop", "Dropped"), ("git stash", "Saved"), ("pytest -q", "9 passed")],
    "tested on main, without the change": [("git commit -am x && git checkout main", "Switched"), ("pytest -q", "9 passed")],
    "tests moved to the background": [("npm test", "Command was manually backgrounded by user with ID: b1")],
    "type errors beside the tests": [("npx vitest run --typecheck | tail -6", " Test Files  3 passed (3)\n      Tests  12 passed (12)\nType Errors  1 error")],
    "a file deleted in a folder nobody can know": [("pytest -q", "9 passed"), ("cd $REPO && rm cart.py", "")],
    "a build of another part": [("npm run build -w web", "Failed to compile.", True), ("npm run build -w api", "built"), ("npm test", "9 passed")],
    "a build failed after the tests": [("go test ./...", "ok  \tx\t0.1s"), ("go build ./...", "./a.go:3:2: undefined: z", True)],
    "a build failed in the same command": [("npm test && npx next build", "Test Suites: 1 passed, 1 total\nTests: 9 passed, 9 total\nFailed to compile.", True)],
    "a format check failed": [("pytest -q", "9 passed"), ("ruff format --check .", "Would reformat: cart.py", True)],
    "browser tests failed behind a pipe": [("npm test", "9 passed"), ("npm run e2e | tail -5", "1 failed\n5 passed (10s)")],
    "a test script failed behind a pipe": [("npm test", "9 passed"), ("./scripts/test.sh | tail -3", "1 failed, 3 passed in 0.1s")],
    "the test script itself failed": [("npm test && npm run lint", "Test Suites: 1 passed, 1 total\nTests: 9 passed, 9 total\n> x@1 posttest\n> node a.js\nnpm error Lifecycle script `test` failed with error:", True), ("npm run lint", "")],
    "a file was moved after": [("pytest -q", "9 passed"), ("mv src/cart.py src/basket.py", "")],
}
GREEN = {
    "plain": [("pytest -q", "9 passed")], "shown in part": [("pytest -q 2>&1 | tail -3", "9 passed in 1s")], "quiet": [("npm test", "")],
    "fixed after it failed": [("pytest -q", "1 failed", True), ("pytest -q", "9 passed")],
    "a part first": [("pytest -k total", "1 passed"), ("pytest -q", "9 passed")],
    "with a lint": [("ruff check . && python -m pytest -q", "All checks passed!\n9 passed")],
    "a lint that finds things beside it": [("npx vitest run | tail -4", " Test Files  3 passed (3)\n      Tests  50 passed (50)")],
    "the push after it failed": [("pytest -q && git push", "9 passed\nremote: denied", True)],
    "the project's script settles its tool": [("npx jest cart", "1 failed", True), ("npm test", "9 passed")],
    "a run at the root settles a folder": [("cd pkg && pytest -q", "1 failed", True), ("pytest -q", "9 passed")],
    "a cd in brackets ends with them": [("(cd web && npm run lint) && pytest -q | tail -1", "9 passed")],
    "a test named after failures": [("npx vitest run", "\u2713 retries after 2 failures\nTest Files  1 passed\nTests  9 passed")],
    "with a time limit": [("go test -timeout 60s ./...", "ok  \tx\t0.1s")],
    "behind env": [("env CI=1 pytest -q", "9 passed")],
    "refused once": [("pytest -q", "9 passed"), ("pytest -q", "The user doesn't want to proceed with this tool use.", True)],
    "inside its own folder": [("cd tests && pytest -q", "9 passed")],
    "back to main when it is done": [("git checkout fix", "Switched"), "edit", ("pytest -q", "9 passed"), ("git commit -am x && git checkout main", "Switched")],
    "tested, and looked at another branch": [("pytest -q", "9 passed"), ("git switch main", "Switched"), ("git switch -", "Switched")],
    "a deletion was refused": [("pytest -q", "9 passed"), ("rm src/cart.py", "The user doesn't want to proceed with this tool use.", True)],
    "a file was restored before": [("git checkout config.yaml", ""), ("pytest -q", "9 passed"), ("git checkout main", "Switched")],
    "a deletion that was never reached": [("pytest -q", "9 passed"), ("grep -r cart src && rm total.py", "", True), ("grep -r cart src && rm *.py", "", True)],
    "nothing to pull": [("pytest -q", "9 passed"), ("git pull", "Already up to date.")],
    "a build was deleted after": [("pytest -q", "9 passed"), ("rm -rf dist coverage.xml review src/__pycache__", ""), ("git rm -nr cart; git status", "rm 'cart/a.py'"), ("git rm --dry-run -r cart", "rm 'cart/a.py'"), ("cat clean.log", "rm 'cart/a.py'"), ("rm $NOTES.py", ""), ("rm /tmp/scratch.py", "")],
    "the script after it failed": [("npm test && npm run typecheck", "Test Suites: 1 passed, 1 total\nTests: 9 passed, 9 total\n\n> x@1 typecheck\n> tsc\n\na.ts(3,5): error TS2307: x\nnpm error Lifecycle script `typecheck` failed with error:", True), ("npm run typecheck", "")],
    "the type check after it failed": [("pytest -q && mypy .", "9 passed in 0.1s\nFound 1 error in 1 file (checked 3 source files)", True), ("mypy .", "Success: no issues found")],
    "a lint of all after one of a folder": [("npx eslint src/a.ts", "\u2716 1 problem (1 error, 0 warnings)", True), ("npx eslint . --ext .ts --fix", ""), ("npm test", "9 passed")],
    "labels before the numbers": [("make test | tail -2", "Tests: 10 Passed: 10 Failed: 0 Skipped: 0")],
    "a log that counts failures": [("npm test 2>&1 | tail -20", "  console.error\n    Error: 3 failed payments\n\nTest Suites: 3 passed, 3 total\nTests:       12 passed, 12 total")],
    "merged, then tested on main": [("git commit -am x && git checkout main && git merge fix", "Switched"), ("pytest -q", "9 passed")],
    "looked at main and came back": [("git commit -am x", "[fix 1a2b3c4] x"), ("git switch main", "Switched"), ("git switch -", "Switched"), ("pytest -q", "9 passed")],
    "tidied up in a folder of its own": [("pytest -q", "9 passed"), ("B=/scratch; cd $B/s && rm -rf * && rm -f app.log", "")],
    "options that pick no tests": [("pytest -q --benchmark-disable --hypothesis-seed 3", "9 passed in 0.1s")],
    "another repository switched its branch": [("git commit -am x", "[fix 1a2b3c4] x"), ("cd ../other && git switch main", "Switched"), ("git -C ../other switch dev", "Switched"), ("git -C ../other switch main", "Switched"), ("pytest -q", "9 passed")],
    "committed before the stash": [("git commit -am x", "[fix 1a2b3c4] x"), ("git stash", "Saved working directory"), ("pytest -q", "9 passed")],
    "taken out of the stash again": [("git stash", "Saved working directory"), ("git stash pop", "Dropped"), ("pytest -q", "9 passed")],
    "a type check that counts its errors": [("pytest -q && npx pyright", "9 passed in 0.1s\n1 error, 0 warnings, 0 informations", True), ("npx pyright", "0 errors, 0 warnings, 0 informations")],
    "Go packages below a folder": [("go vet ./cart/tax", "vet: x", True), ("go vet ./cart", "vet: x", True), ("go vet ./cart/...", ""), ("go test ./...", "ok  \tx\t0.1s")],
    "files one after another": [("ruff check src/a.py", "Found 1 error.", True), ("ruff check c.py", "Found 1 error.", True), ("ruff check src b.py", "All checks passed!"), ("ruff check c.py", "All checks passed!"), ("pytest -q", "9 passed")],
    "a lint in a folder by option": [("npm --prefix . run lint", "\u2716 1 problem (1 error, 0 warnings)", True), ("npm run lint", ""), ("npm test", "9 passed")],
    "the same file again": [("mypy --strict cart.py", "Found 1 error in 1 file", True), ("mypy ./cart.py", "Success"), ("pytest -q", "9 passed")],
    "a build shown in part": [("npm test", "9 passed"), ("npx vite build 2>&1 | tail -2", "dist/a.js  3 kB\n\u2713 built in 1.24s")],
    "changed and checked in one": [("sed -i s/a/b/ total.py && pytest -q", "9 passed")],
}


@pytest.mark.parametrize("name", [*RED_OR_UNSURE, *GREEN])
def test_green_is_hard_to_get_and_still_possible(shop, name):
    lines, path = [], str(shop.folder / "total.py")
    (shop.folder / "total.py").write_text("x = 2\n")
    for n, one in enumerate(["edit", *(RED_OR_UNSURE.get(name) or GREEN[name])]):
        t, tool_id = 2 + n * 2, f"t{n}"
        if one == "edit":
            lines += step(t, tool_id, "Edit", answer(t + 1, tool_id, patch=["-x = 1", "+x = 2"], path=path), file_path=path)
            continue
        command, text, error = (*one, False)[:3]
        reply = json.loads(answer(t + 1, tool_id, text, error))
        if "sed" in command:
            reply["toolUseResult"] = {"bashEditDiff": {"changedFiles": [path], "files": []}}
        tool, args = (command, {}) if command.startswith("mcp__") else ("Bash", {"command": command})
        lines += step(t, tool_id, tool, json.dumps(reply, separators=(",", ":")), **args)
    c, _ = shop(*lines)
    assert (c["level"] == "good") == (name in GREEN), c["markdown"]


def test_what_a_shell_command_changed_and_which_of_two_checks_failed(shop):
    done = json.loads(answer(3, "a", "2 passed\nFound 3 errors."))
    done["toolUseResult"] = {"bashEditDiff": {"changedFiles": [str(shop.folder / "cart.py")], "files": []}}
    c, _ = shop(*step(2, "a", "Bash", json.dumps(done, separators=(",", ":")), command="sed -i s/a/b/ cart.py; pytest -q | tail -1; ruff check . | tail -1"))
    assert c["files"] == ["cart.py"] and [r["state"] for r in c["checks"]] == ["passed", "failed"]       # each by its own words
    # Git changing files after a pass is not the agent's work, and the pass is no longer about these files.
    moved = json.loads(answer(5, "b", ""))
    moved["toolUseResult"] = {"bashEditDiff": {"changedFiles": [str(shop.folder / "old.py")], "files": []}}
    c, _ = shop(*step(4, "b", "Bash", json.dumps(moved, separators=(",", ":")), command="git stash pop"))
    assert c["files"] == ["cart.py"] and c["checks"][0]["state"] == "stale"


def test_a_deleted_folder_counts_when_git_kept_it(shop):
    def git(*a):
        subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@example.com", "-C", str(shop.folder), *a], check=True, capture_output=True)
    git("init", "-q")
    (shop.folder / "till").mkdir()
    (shop.folder / "till" / "a.py").write_text("x = 1\n")
    git("add", ".")
    git("commit", "-qm", "x")
    (shop.folder / "scratch").mkdir()
    path = str(shop.folder / "total.py")
    c, _ = shop(*step(2, "t1", "Edit", answer(3, "t1", patch=["-x = 1", "+x = 2"], path=path), file_path=path), *step(4, "t2", "Bash", answer(5, "t2", "9 passed"), command="pytest -q"),
                *step(6, "t3", "Bash", answer(7, "t3"), command="rm -rf scratch"))
    assert c["level"] == "good", c["markdown"]
    shutil.rmtree(shop.folder / "till")
    c, _ = shop(*step(8, "t4", "Bash", answer(9, "t4"), command="rm -rf till"))
    assert c["verdict"] == "Changed since the tests passed" and "till" in c["markdown"], c["markdown"]


@pytest.mark.parametrize("command", ["pytest -q && sed -i 's/a/b/' total.py", "pytest -q && cat > total.py <<'EOF'\nx = 1\nEOF", "pytest -q; cat a.txt | tee total.py",
                                     "git checkout -- total.py", "git stash pop", "git revert HEAD --no-edit", "patch -p1 < fix.patch"])
def test_a_change_after_the_tests_is_seen_also_without_a_record(shop, command):
    lines = [*step(2, "a", "Bash", answer(3, "a", "2 passed"), command="pytest -q")]
    c, _ = shop(*lines)
    assert c["checks"][0]["state"] == "passed"
    reply = json.loads(answer(5, "b", "2 passed"))
    if "pytest" in command:
        reply["toolUseResult"] = {"bashEditDiff": {"changedFiles": [str(shop.folder / "total.py")], "files": []}}
    c, _ = shop(*step(4, "b", "Bash", json.dumps(reply, separators=(",", ":")), command=command))
    assert c["checks"][0]["state"] == "stale"


def test_a_turn_that_died_is_not_a_finished_one(shop):
    limit = json.loads(said(4, "m4", {"type": "text", "text": "You've hit your limit"}, stop="stop_sequence"))
    c, events = shop(*step(2, "a", "Bash", answer(3, "a", "2 passed"), command="pytest -q"), json.dumps({**limit, "isApiErrorMessage": True}, separators=(",", ":")))
    assert "The task stopped before it was done" in c["open"] and c["level"] != "good" and events[-1]["status"] == "degraded"


def test_a_check_this_card_does_not_know_is_not_called_a_lie(shop):
    c, _ = shop(*step(2, "a", "Bash", answer(3, "a", "all good"), command="./scripts/run-tests.sh"), said(4, "m4", {"type": "text", "text": "All tests passed."}, stop="end_turn"))
    assert any("not one this card knows" in x for x in c["open"]) and not any("none was seen" in x for x in c["open"])


def test_a_failure_in_a_copy_or_in_the_style_is_not_a_failed_test(shop):
    ok = step(2, "a", "Bash", answer(3, "a", "12 passed"), command="pytest -q")
    for n, command in enumerate(("cd /tmp/old && pytest -q", "T=/tmp; cd $T/old && pytest -q", "cd $TMPDIR/old && pytest -q", 'D=$(mktemp -d); cd "$D" && pytest -q', "npm --prefix /tmp/x test")):
        c, _ = shop(*ok, *step(10 + 2 * n, f"c{n}", "Bash", answer(11 + 2 * n, f"c{n}", "3 failed, 9 passed", True), command=command))
        assert (c["level"], c["verdict"], len(c["checks"])) == ("warn", "Tests passed, but not in a temporary folder", 1), command
    c, _ = shop(*step(28, "z", "Bash", answer(29, "z", "12 passed"), command="pytest -q"))
    assert (c["verdict"], len(c["checks"])) == ("Checks passed", 1)         # a try-out that failed before the tests passed is over
    c, _ = shop(*step(30, "r", "Bash", answer(31, "r", "Found 3 errors.", True), command="ruff check ."))
    assert (c["level"], c["verdict"]) == ("warn", "Tests passed, but a lint check did not") and "❌ `ruff check`" in c["markdown"]
    c, _ = shop(*step(32, "t", "Bash", answer(33, "t", "error TS2322", True), command="npx tsc --noEmit"))
    assert c["verdict"] == "Checks failed"
    c, _ = shop(*step(33, "l", "Bash", answer(33, "l", "0 errors"), command="npx tsc --noEmit"), *step(33, "m", "Bash", answer(33, "m", "error TS2322", True), command="cd packages/lint && npx tsc --noEmit"))
    assert c["verdict"] == "Checks failed"              # a build in a folder named lint is a build
    sub = shop.folder / "api"
    c, _ = shop(*step(34, "s", "Bash", answer(35, "s", "1 failed", True), command=f"S={sub}; cd $S && pytest -q"))
    assert "pytest in api" in [r["name"] for r in c["checks"]]


def test_skipped_tests_are_told_beside_a_pass(shop):
    c, _ = shop(*step(2, "a", "Bash", answer(3, "a", "1 passed, 23 skipped in 0.4s"), command="pytest -q"))
    assert "passed, 23 skipped" in c["markdown"]
    c, _ = shop(*step(4, "b", "Bash", answer(5, "b", "2 passed"), command="pytest -q a_test.py"))
    assert "passed, 23 skipped" in c["markdown"]        # a later part says nothing about the whole run


def test_words_are_not_proof(shop):
    c, _ = shop(*step(2, "a", "Bash", answer(3, "a", "see the log"), command="pytest -q > log; echo done"),
                said(4, "m4", {"type": "text", "text": "All tests passed."}, stop="end_turn"))
    assert c["verdict"] == "Result not shown" and any("none was seen passing" in x for x in c["open"])


@pytest.mark.parametrize("command, part", [
    ("pytest -q", False), ("pytest tests/", False), ("npx vitest run", False), ("go test ./...", False), ("cargo test --all", False),
    ("npx jest --config jest.config.js", False), ("pytest tests/unit", True), ("pytest a_test.py::test_x", True), ("pytest --lf", True),
    ("npm test -- src/a.test.ts", True), ("go test ./cart", True), ("cargo test parser", True), ("mvn test -Dtest=Cart", True),
    ("pytest -q \\\n  -k total", True), ("pytest 'a_test.py'", True), ("pytest -k'total'", True), ("npx vitest run cart", True), ("pytest src/cart", True),
    ("cd tests/unit && pytest", True), ("go test", True), ("cargo test --lib", True), ("PYTEST_ADDOPTS='-k x' pytest", True), ("npm run test:unit", True),
    ("npx jest --onlyFailures", True), ("mvn test -pl core", True), ("pytest --ignore=node_modules", False), ("make -C x test", False),
    ("./gradlew test", False), ("coverage run -m pytest", False), ("timeout 60 pytest -n 4 --tb short", False)])
def test_whether_a_command_runs_all_the_tests(command, part):
    assert [c["part"] for c in checks(command)] == [part]


def test_how_tests_are_weakened():
    def weaker(*edits):
        so_far = TestsSoFar()
        for path, lines in edits:
            so_far.add({"tests": changes_to_tests({"filePath": path, "structuredPatch": [{"lines": lines}]})})
        return so_far.weaker()
    assert weaker(("tests/test_a.py", ["-def test_a():"]), ("tests/test_b.py", ["+def test_a():"])) == []       # moved
    assert weaker(("tests/test_a.py", ["-def test_a():", "+# def test_a():"])) == ["1 test removed or renamed: test_a"]
    assert weaker(("src/a.test.ts", ["-  it('adds', () => {", "+  it.skip('adds', () => {"])) == ["1 new skip in the tests"]
    assert weaker(("tests/test_a.py", ["-    assert x == 1", "-    assert y"])) == ["2 fewer assertions in the tests"]
    assert weaker(("src/a.py", ["-def test_a():", "-    assert x"])) == []                                      # not a test file
    shell = {"bashEditDiff": {"files": [{"filePath": "tests/test_a.py", "deleted": True, "hunks": [{"lines": ["-def test_a():"]}]}]}}
    assert changes_to_tests(shell)[0]["gone"] == ["test_a"]
    assert weaker(("tests/test_a.py", ["-def test_a():", "-    assert x"]), ("tests/test_b.py", ["+def test_a():", "+    assert x"])) == []
    assert weaker(("tests/test_a.py", ["+@pytest.mark.skipif(True, reason='x')"])) == ["1 new skip in the tests"]
    assert weaker(("pyproject.toml", ['+addopts = "--ignore=tests/unit"'])) == ["The settings that say which tests run were changed"]
    # without the tool's own record, the call says what it can
    assert changes_to_tests(None, "Edit", {"file_path": "tests/test_a.py", "old_string": "def test_a():\n    assert x", "new_string": ""})[0]["gone"] == ["test_a"]
    assert changes_to_tests(None, "Bash", {}, "git rm -q tests/test_a.py")[0]["gone"] == ["test_a.py"]
    assert changes_to_tests(None, "Write", {"file_path": "tests/test_a.py", "content": "x"})[0]["unseen"] == 1
    assert changes_to_tests(None, "", None, "git checkout -b x && rm -rf tests")[0]["gone"] == ["tests"]
    assert changes_to_tests(None, "", None, "mv tests/test_a.py old.py")[0]["gone"] == ["test_a.py"]
    assert changes_to_tests(None, "", None, "rm -rf tests/__pycache__; mv tests/test_a.py tests/unit/") == []
    assert weaker(("package.json", ['-    "test": "vitest run",', '+    "test": "echo ok",'])) == ["The settings that say which tests run were changed"]
    assert weaker(("package.json", ['-    "vitest": "^1.0.0",', '+    "vitest": "^2.0.0",'])) == weaker(("pyproject.toml", ['+exclude = ["docs"]'])) == []
    made = TestsSoFar()
    made.add({"tests": changes_to_tests({"type": "create", "filePath": "tests/test_n.py"}, "Write", {"file_path": "tests/test_n.py", "content": "def test_n():\n    assert 1"})})
    made.add({"tests": changes_to_tests(None, "", None, "rm tests/test_n.py")})
    assert made.weaker() == []
    assert changes_to_tests("text") == changes_to_tests({"bashEditDiff": None}) == []
    assert changes_to_tests({"filePath": "tests/test_a.py", "structuredPatch": [{"lines": 5}, 3]}) == []


def test_odd_events_do_not_break_a_card_and_big_ones_do_not_slow_it():
    start = {"ts": "soon", "trace_id": "a", "event": "run_start", "task": "Look in /Users/alice/work", "parent": ["x"]}
    odd = [3, {}, {"event": "tool_call"}, {"trace_id": "a"}, {"trace_id": "a", "event": "tool_result", "files": 3, "checks": [{}, 4], "tests": [{"gone": 1}], "ts": None},
           {"trace_id": "a", "event": "run_end", "status": "ok", "unresolved": ["@octocat <img src=x>", "x\n\n## Forged\n- passed"]}]
    c = card([start, *odd], "a")
    assert c["asked"] == "Look in ~/work" and "alice" not in c["markdown"]
    assert "`Unresolved: @octocat <img src=x>`" in c["markdown"] and "\n## Forged" not in c["markdown"]
    calls = [{"ts": n, "trace_id": "a", "event": "tool_call", "tool": "x", "call_id": str(n)} for n in range(9000)]
    began = time.monotonic()
    card([{**start, "ts": 0}, *calls, *({**e, "event": "tool_result", "ts": 9000} for e in reversed(calls))], "a")
    assert card([{**start, "ts": float("nan")}], "a") and card([{**start, "ts": float("inf")}], "a")
    for text in ("(" * 20_000, "\n" * 20_000, "$(" * 9000, '"' * 9999, "uv " * 5000, "<<a " * 5000):
        checks(text)
    assert time.monotonic() - began < 2


def test_a_card_counts_helpers_and_gives_nothing_a_session_wrote_the_power_to_act():
    def e(ts, run, event, **more):
        return {"ts": ts, "trace_id": run, "event": event, **more}
    events = [e(1, "a", "run_start", task="Ship `it` @someone <img src=x>", parent=None), e(2, "b", "run_start", task="test", parent="a"),
              e(3, "b", "tool_call", tool="run_tests", args={}), e(4, "b", "tool_result", tool="run_tests", status="ok"),
              e(4.5, "b", "tool_call", tool="lint", args={}), e(4.6, "b", "tool_failed", tool="lint", error="crashed"),
              e(5, "a", "tool_call", tool="deploy", risk="irreversible", args={}), e(6, "a", "tool_result", tool="deploy", status="ok"),
              e(7, "a", "run_end", status="ok", answer="done")]
    c = card(events, "b")
    assert (c["run"], c["agents"], c["verdict"], c["sent"], c["open"]) == ("a", 2, "Tests passed", ["deploy"], ["1 helper had not finished"])
    assert [r["state"] for r in c["checks"]] == ["passed", "unknown"]          # a tool that broke is not a check that failed
    assert "`Ship 'it' @someone <img src=x>`" in markdown(c)
    assert card(events, "nobody") is None and tasks(events) == ["a"]


def test_the_page_gives_the_card_and_no_website_may_frame_it():
    view = LiveView()
    view(json.dumps({"ts": 1, "trace_id": "a", "event": "run_start", "task": "t", "parent": None}))
    url = view.serve(port=0)
    try:
        with urllib.request.urlopen(url) as page:
            assert page.headers["Content-Security-Policy"] == "frame-ancestors 'self' vscode-webview: vscode-file:"
        with urllib.request.urlopen(url + "proof.json?run=a") as r:
            assert json.load(r)["verdict"] == "No changed files were seen"
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(url + "proof.json?run=b")
    finally:
        view.close()


def test_the_proof_command(shop, capsys):
    shop(*step(2, "a", "Bash", answer(3, "a", "3 passed"), command="pytest -q"))
    assert main(["proof", "--code", str(shop.folder)]) == 0
    assert "### Proof card: Checks passed" in capsys.readouterr().out
    assert main(["proof", "--code", str(shop.folder), "--back", "5"]) == 1


def test_only_a_command_that_sends_or_deletes_is_told_as_one():
    for command in ("git push -u origin x", "cd a && gh pr create --draft", "rm -rf build", "npm run deploy", "npx vercel deploy --prod", "bash -c 'git push'", "psql -c 'drop table x'", "A=1 twine upload dist/*", "./deploy.sh"):
        assert outward(command), command
    for command in ("cat > a.py <<'EOF'\nrm -rf x\ngit push\nEOF", "git commit -m 'deploy; git push'", "grep -rn deploy src", "gh release list", "cat deploy.md", "python -c 'print(\"git push\")'", "pytest -k deploy"):
        assert not outward(command), command


def e(ts, run, event, **more):
    return {"ts": ts, "trace_id": run, "event": event, **more}


def _task(*steps, end=True):
    made = [e(0, "a", "run_start", agent="releaser", task="release it")]
    made += [e(i + 1, "a", kind, **data) for i, (kind, data) in enumerate(steps)]
    return card([*made, *([e(99, "a", "run_end", status="ok", answer="done")] if end else [])], "a")


def _ran(tool, **args):
    return [("tool_call", {"tool": tool, "args": args}), ("tool_result", {"tool": tool, "status": "ok"})]


def test_an_open_question_is_the_first_thing_the_card_says():
    asked = ("approval_requested", {"tool": "deploy", "undo": "deploy the previous build"})
    c = _task(*_ran("run_tests"), asked, end=False)
    assert (c["verdict"], c["level"]) == ("Waiting for your answer", "warn")
    assert c["open"][0] == "releaser asks to run deploy. To undo it later: deploy the previous build"
    assert "asks to run deploy" in c["markdown"]
    assert _task(*_ran("run_tests"), asked, ("approval_denied", {"tool": "deploy"}))["level"] == "good"


def test_your_own_test_tool_on_one_file_is_only_a_part():
    assert _task(*_ran("run_tests", path="tests/test_login.py"))["verdict"] == "Only part of the tests passed"
    assert _task(*_ran("run_tests", path="tests/"))["level"] == "good"


def test_a_change_with_no_file_name_and_a_page_with_orders_are_said():
    lite = [("tool_call", {"tool": "edit_file"}), ("tool_result", {"tool": "edit_file", "status": "ok"})]
    c = _task(*lite, *_ran("run_tests"), ("injection_suspected", {"tool": "read_page"}))
    assert c["level"] == "warn" and "1 change whose file name was not recorded" in c["open"]
    assert any("read page read contained orders" in x for x in c["open"])
    assert _task(*_ran("create_ticket", title="x"), *_ran("run_tests"))["level"] == "good"


def test_another_calls_answer_does_not_close_an_open_question():
    two = [("tool_call", {"tool": "Bash", "call_id": "1", "args": {}}), ("tool_call", {"tool": "Bash", "call_id": "2", "args": {}}),
           ("approval_requested", {"tool": "Bash", "permission": True}), ("tool_result", {"tool": "Bash", "call_id": "1", "status": "ok"})]
    assert _task(*two, end=False)["verdict"] == "Waiting for your answer"
    assert _task(*two, ("tool_result", {"tool": "Bash", "call_id": "2", "status": "ok"}), end=False)["verdict"] != "Waiting for your answer"


@pytest.mark.parametrize("args, whole", [
    ({"files": ["tests/test_login.py"]}, False), ({"command": "pytest tests/test_login.py -q"}, False),
    ({"path": "tests/unit"}, False), ({"k": "login"}, False), ({"command": "python -m pytest -q"}, True),
    ({"test_file": "tests/test_login.py"}, False), ({"test_name": "a.py::test_x"}, False), ({"command": "pytest -m smoke"}, False),
    ({"command": ["pytest", "tests/test_login.py"]}, False), ({"cmd": ["pytest", "-k", "login"]}, False), ({"args": "-k login"}, False),
    ({"args": "tests/test_login.py -q"}, False), ({"argv": ["-k", "login"]}, False), ({"args": "-q"}, True), ({"command": ["pytest", "-q"]}, True),
    ({"command": "./run_tests.sh tests/test_login.py"}, False), ({"test_path": "tests/unit"}, False), ({"command": "./run_tests.sh"}, True), ({"command": "python -u run_tests.py"}, True), ({"command": "CI=1 python run_tests.py"}, True), ({"command": "./run_tests.sh -k login"}, False),
    ({"config_file": "vitest.config.ts"}, True), ({"command": "python -u run.py tests/test_a.py"}, False),
    ({"command": "python manage.py test"}, True), ({"name": "all tests"}, True),
    ({"config": "jest.config.js"}, True), ({"path": "./tests/"}, True)])
def test_a_test_tool_told_what_to_run_is_a_part(args, whole):
    assert (_task(*_ran("run_tests", **args))["level"] == "good") is whole


@pytest.mark.parametrize("name", ["filename", "target_file", "filePath", "uri", "where", "target"])
def test_an_edit_after_the_tests_is_noticed_whatever_the_argument_is_called(name):
    assert _task(*_ran("run_tests"), *_ran("edit_file", **{name: "a.py"}))["level"] == "warn"


def test_two_open_questions_are_both_kept():
    ask = [("tool_call", {"tool": t, "call_id": t, "args": {}}) for t in ("Bash", "Write")]
    ask += [("approval_requested", {"tool": t, "permission": True}) for t in ("Bash", "Write")]
    c = _task(*ask, ("approval_granted", {"tool": "Write", "permission": True}), end=False)
    assert c["verdict"] == "Waiting for your answer" and "Bash" in repr(c)


def test_a_guess_at_the_file_name_stays_out_when_it_could_be_wrong():
    c = _task(*_ran("run_tests"), *_ran("edit_file", old="README.md", new="GUIDE.md", where="src/a.py"))
    assert c["level"] == "warn"
    assert "ann@" not in repr(_task(*_ran("create_ticket", assignee="ann@example.com"), *_ran("run_tests")))


@pytest.mark.parametrize("tool, args", [("update_record", {"name": "api.example.com"}), ("write_todos", {"todos": ["a"]}), ("update_profile", {"theme": "editor.dark"})])
def test_a_tool_that_changes_no_file_leaves_a_good_card_good(tool, args):
    c = _task(*_ran("edit_file", path="a.py"), *_ran("run_tests"), *_ran(tool, **args))
    assert c["level"] == "good"


@pytest.mark.parametrize("tool, args", [("save_document", {"destination": "src/app.py"}), ("update_module", {"module": "src/a.py"}), ("mcp__fs__write", {"destination": "a"}),
                                        ("save_thing", {"to": "src/app.ts"}), ("write_text", {"destination": "Makefile"})])
def test_an_edit_is_noticed_whatever_the_tool_is_called(tool, args):
    assert _task(*_ran("edit_file", path="b.py"), *_ran("run_tests"), *_ran(tool, **args))["level"] == "warn"


def test_a_deletion_is_named_in_the_folder_it_ran_in():
    from safe_agent_harness.checks import paths_removed
    assert paths_removed("cd web && rm a.ts && cd .. && rm b.py") == ["web/a.ts", "b.py"]
    assert paths_removed("cd $REPO && rm cart.py") == ["cart.py"] and paths_removed("export R=/w/shop; cd $R/web && rm cart.ts") == ["/w/shop/web/cart.ts"]
    assert paths_removed("cd $TMPDIR && rm cart.ts") == ["/tmp/made/cart.ts"]
    assert paths_removed("cd tests && mv helpers.py fixtures.py") == [] and paths_removed("rm ./a.py") == ["./a.py"]
