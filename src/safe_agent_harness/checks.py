"""Which checks a shell command ran, whether they covered all the tests, and how they came out.

"Passed" is the hardest answer to get: when a command, its exit or its words leave room for doubt, the
answer is "part" or "" (not known). A missed pass costs a second look; a false one costs trust.
"""
from __future__ import annotations

import json
import os
import re
from itertools import pairwise
from typing import Any

TEST_TOOLS = {"pytest", "py.test", "unittest", "vitest", "jest", "mocha", "rspec", "phpunit", "tox", "nox", "ava", "ctest"}
OTHER_TOOLS = {"eslint", "flake8", "mypy", "pyright", "tsc", "vue-tsc", "pylint"}
NO_TEST = {"ruff": {"check"}, "biome": {"check", "lint", "ci"}, "golangci-lint": {"run"}, "next": {"build"}, "vite": {"build"}}       # a check only with this word
FORMATS = {"black": "black", "prettier": "prettier", "ruff": "ruff format", "cargo": "cargo fmt"}       # a check only with --check
WITH_WORD = {**NO_TEST, "playwright": {"test"}, "cypress": {"run"},
             "manage.py": {"test"}, "rails": {"test"}, "artisan": {"test"}, "flutter": {"test"}, "react-scripts": {"test"}}
SCRIPTS = {"npm", "pnpm", "yarn", "bun", "turbo", "nx", "lerna"}
BUILDERS = {"go", "cargo", "dotnet", "mvn", "mvnw", "gradle", "gradlew", "swift", "make", "just", "deno", "rake", "mix"}
# Words that only start another program: npx, uv run, python -m ...
STARTERS = {"npx", "bunx", "uvx", "pipx", "uv", "poetry", "pipenv", "hatch", "pdm", "rye", "time", "env", "command", "exec", "nice", "nohup",
            "timeout", "bundle", "coverage", "dotenv", "xvfb-run", "cross-env", "dlx", "run", "sudo", "stdbuf", "caffeinate", "php"}
BOXES = {"docker", "docker-compose", "podman", "podman-compose"}      # docker compose exec web pytest
BOX_VALUED = re.compile(r"-[ewuvp]$|--(?:env|env-file|workdir|user|volume|publish|name|entrypoint|network|platform|mount)$")
SHELLS = {"bash", "sh", "zsh", "dash"}
LISTS = re.compile(r"--(?:version|help|collect-only|co|listTests|list|list-tests|fixtures|markers|showConfig|print-config|setup-plan|setup-only|cache-show|clear-?[cC]ache|init|dry-run|just-print|recon|no-run|notest)(?:=|$)|-h$|-V$")
# The same as one letter, which means something else to other tools.
DRY = {"ctest": r"-N$|--show-only", "make": r"-\w*[nqt]\w*$", "tox": r"-(?:n|l|a)$", "nox": r"-l$", "go": r"-(?:c|n)$", "gradle": r"-m$", "gradlew": r"-m$", "dotnet": r"-t$"}
# An option that picks some of the tests.
PICKS = re.compile(r"-(?:k|m|t|g|run|skip|short|pl|Dtest\S*)(?:=|$)|-k\S|--(?:lf|last-failed|deselect|ignore|ignore-glob|grep|fgrep|filter|tests?|changed|related|only\w*|only-\w[\w-]*"
                   r"|findRelatedTests|test-?name-?pattern\w*|test-?path-?\w+(?:-\w+)*|shard|project|selectProjects|exclude|skip|package|lib|bins?|examples?|doc|sw|stepwise|spec|group|testsuite|tags)(?:=|$)|-D(?:it\.test|(?:excluded)?groups|surefire\.\S*|failsafe\.\S*|includes?|excludes?|cucumber\.\S*)=",
                   re.IGNORECASE)
# An option that says how to run them, not which. Any other option leaves room for doubt.
HOW = re.compile(r"-(?:[qvsxlbBdUSeE]+|r[A-Za-z]*|vv+|[nj](?:\d+|=?auto)|ntp|W\S*|p\S*|race|cover|failfast|json|benchmem|v=\S+|(?:count|cpu|timeout|parallel|p|mod|vet|shuffle|cover\w*)=\S+)$"
                 r"|--(?:verbose|quiet|silent|no-(?!run\b|tests?\b)[\w-]+|exitfirst|bail|fail-?fast|fail-on-\S+|strict[\w-]*|disable-[\w-]+|colou?rs?|cov[\w-]*|coverage[\w.-]*|junit[\w-]*|report\w*|tb|durations[\w-]*|capture"
                 r"|show-?locals|show-?capture|full-trace|trace\w*|trace-config|debug|inspect[\w-]*|runInBand|detect\w+|forceExit|logHeapUsage|expand|json|ci|watch(?:All)?=false|run|pass-?with-?no-?tests|update-?snapshots?|snapshot-update"
                 r"|head(?:ed|less)|ui|forbid-only|fully-parallel|all|all-features|all-targets|workspaces?|release|locked|offline|frozen|continue|stacktrace|info|scan|build-cache|daemon|rerun-tasks|parallel|experimental-[\w-]+|allow-[\w-]+"
                 r"|cache-clear|nf|new-first|ff|failed-first|random-order\S*|randomly-\S+|dist|maxprocesses|reruns[\w-]*|asyncio-mode|reuse-db|create-db|keepdb|nomigrations|browser|base-url|html|self-contained-html|alluredir"
                 r"|if-present|ignore-scripts|nocapture|test-threads|test-concurrency|test-timeout|test-reporter[\w-]*|test-force-exit|test-coverage[\w-]*|import|output|repeat-each|max-failures|global-timeout|maxfail|nologo|snapshot|sequence[\w.-]*|isolate|globals"
                 r"|testTimeout|retry|typecheck|recursive|exit|ds|doctest-modules|show-output|console|testdox|output-on-failure|test-dir|top-level-directory|benchmark-(?:disable|enable)|hypothesis-[\w-]+|logger|verbosity)(?:=|$)|-D(?:spring|file\.encoding|java|user)\S*=",
                 re.IGNORECASE)
NARROWS = re.compile(r"(?:addopts|testpaths|norecursedirs|python_\w+|collect_\w+)\s*=", re.IGNORECASE)     # pytest settings that pick tests
USUAL = re.compile(r"(?:\S*/)?(?:pytest\.ini|pyproject\.toml|tox\.ini|setup\.cfg|\.?\w+(?:\.config)?\.[cm]?[jt]s(?:on)?|\.\w+rc(?:\.\w+)?|phpunit\.xml(?:\.dist)?)$")       # a settings file with its usual name
# A variable handed to make that says how to run, not what. Any other leaves room for doubt.
PLAIN_VAR = re.compile(r"(?:V|Q|VERBOSE|SILENT|CI|DEBUG|(?:NO_)?COLOR|CC|CXX|LD|AR|PYTHON|PY|PIP|UV|POETRY|VENV|NODE|GO|CARGO|DOCKER|JOBS?|J|PREFIX|DESTDIR|BUILD|BUILD_TYPE|CONFIG|ARCH|OS|PLATFORM|ENV|SHELL|COV|COVERAGE)=", re.IGNORECASE)
BUILDS = re.compile(r"(?:NODE|RUST|RUSTDOC|CARGO|MAVEN|GRADLE|JAVA|JAVA_TOOL|JVM|SBT|C|CXX|CPP|LD|DOTNET)_?(?:OPTS|OPTIONS|FLAGS)=")      # how to build, not what to test
SETS = ("PYTEST_ADDOPTS=", "GOFLAGS=")          # what the shell hands a test tool beside its words
NOT_TESTS = re.compile(r"--ignore(?:-glob)?[= ]\S*(?:node_modules|venv|build|dist|\.git|\.tox)\b\S*")
# An option followed by a value of its own, which is not a file to test.
VALUED = re.compile(r"-(?:n|p|c|o|W|j|r|w|C|I|D|T|timeout|coverprofile|covermode|coverpkg|count|cpu|parallel)$|--(?:maxfail|tb|cov|cov-report|cov-config|durations|rootdir|config|reporters?|numprocesses|timeout|jobs|color|junitxml|junit-xml|workers|basetemp|log-level"
                    r"|log-cli-level|retries|maxWorkers|max-workers|require|extension|features|target|configuration|outputFile|parallel|confcutdir|import-mode|environment|pool|root|rootDir|dir|cwd|output|repeat-each|max-failures|global-timeout|browser|base-url|trace|dist|asyncio-mode|reruns|reruns-delay|html|alluredir|test-concurrency|test-timeout|test-reporter|test-reporter-destination|import|override-ini|seed|testTimeout|retry|ds|console|test-dir|logger|verbosity|hypothesis-(?:seed|profile|verbosity))$")
ALL = re.compile(r"(?:\./)?(?:\.|\.\.\.|(?:tests?|specs?|__tests__)/?|(?:(?:tests?|specs?|__tests__)/)?\*\*/\*[\w.*{},]*)$|\d+$|discover$|--$|[\w./-]+\.slnx?$")
# A value handed to make, just or rake that is likely to pick tests: make test ARGS="-k total".
GIVEN = re.compile(r"(?!\w*(?:URL|DB|DATABASE|HOST|PORT|ENV|KEY|TOKEN|USER)\w*=)(?:\w*(?:ARG|OPT|FLAG|TEST|FILTER|ONLY|PKG|PACKAGE|SUITE|PATTERN)\w*|K)=\S", re.IGNORECASE)
NO_TESTS = re.compile(r"-DskipTests(?!=false)|-Dmaven\.test\.skip(?!=false)|-DskipITs")
FIXES = re.compile(r"--(?:fix|write|apply|update|snapshot-update|updateSnapshot|unsafe-fixes)\b|-u$|\S*:(?:fix|write|update|format)\b")
# Programs that show only some of what they are given, so that a total may be missing its worse half.
SIFTS = {"grep", "egrep", "rg", "awk", "sed", "cut", "head", "jq"}
QUIET = {"echo", "printf", "true", ":", "exit", "cat", "tail", "ls", "pwd", "date", "wc", "wait", "fi", "done", "}", *SIFTS}      # these change no file
NEEDS = r"(?:(?:requirements|constraints|CMakeLists)[^/\n]*|(?:^|/)(?:requirements|constraints)/[^\n]*)$"      # a text file that the work needs
ASIDE = re.compile(r"^(?:/dev/|(?:/private)?/(?:tmp|var/folders)/|\$\{?\w*(?:TMP|TEMP|JOB_DIR)\w*)|^(?!.*" + NEEDS + r").*\.(?:log|txt|out|md)$|^\d+$")         # a log or a note, not the work
TEMPORARY = re.compile(r"^(?:TMP|TEMP)(?:DIR)?$|_JOB_DIR$")
IN_TESTS = re.compile(r"(?:^|/)(?:tests?|specs?|__tests__)/\w")

# What a check prints.
FAILED = re.compile(r"\b[1-9]\d*[ \t]+(?:(?:tests?|specs?|suites?|checks?|cases?|examples?)[ \t]+|(?!(?:timed )?\w+(?:[ \t]*[:=][ \t]*0\b|[ \t]+0\b(?![ \t]*[\w.]))))(?:failed|failing|failures?|timed out|errored|crashed|broken|interrupted)\b(?![ \t]+(?:attempts?|log-?ins?|requests?|retry|retries|tries|times)\b)|\b[1-9]\d* errors?\b(?=[ \t]+(?:in|found|occurred)\b|[,.)]|[ \t]*$)|^[ \t]*(?-i:FAIL(?:ED)?|not ok)\b|^Failed!|^E {3}"
                    r"|\berror TS\d+|\b(?:fail|failures|errors)[:=]?[ \t]*[1-9]|\bcancelled [1-9]|\bthreshold\b[^\n]{0,80}\bnot met\b|\bdoes not meet\b[^\n]{0,40}\bthreshold\b|\bcoverage failure\b", re.IGNORECASE | re.MULTILINE)
TESTS_FAILED = re.compile(r"\b[1-9]\d*[ \t]+(?:(?:tests?|specs?|suites?|checks?|cases?|examples?)[ \t]+|(?!(?:timed )?\w+(?:[ \t]*[:=][ \t]*0\b|[ \t]+0\b(?![ \t]*[\w.]))))(?:failed|failing|failures?|timed out|errored|crashed|broken|interrupted)\b(?![ \t]+(?:attempts?|log-?ins?|requests?|retry|retries|tries|times)\b)|^[ \t]*(?-i:FAIL(?:ED)?|not ok)\b|^Failed!|^E {3}|\b[1-9]\d* errors? in [\d.]+ ?s\b|^[ \t]*(?:Type )?Errors[ \t]+[1-9]|\b[1-9]\d* errors? occurred\b|\b(?:fail|failures)[:=]?[ \t]*[1-9]|\bcancelled [1-9]|\bthreshold\b[^\n]{0,80}\bnot met\b|\bdoes not meet\b[^\n]{0,40}\bthreshold\b|\bcoverage failure\b", re.IGNORECASE | re.MULTILINE)
COLOUR = re.compile(r"\x1b\[[\d;]*[A-Za-z]")
# How a test program words its own result. Beside a clean total, other lines about failures are a log, a commit or a name.
TOTAL_LINE = re.compile(r"(?!\s*Error:[ \t]+\d+[ \t]+\w+[ \t]+[a-z])(?:\S+(?: \S+)?[ \t]*[:|][ \t]*)?[\W\u2139]*(?:\d+%?[ \t,]+(?:tests?|specs?|suites?|checks?|cases?|examples?|runs?|assertions?|passed|passing|fail(?:ed|ing|ures?)?|errors?|errored|skipped|problems?|crashed|broken|interrupted|timed out|flaky|deselected|x?failed)\b"
                        r"|\d+[ \t]*(?:/|of)[ \t]*\d|(?:tests?|specs?|suites?|files|summary|total|results?|found|ran|executed|cancelled|fail(?:ed|ures?)?|errors?)\b)", re.IGNORECASE)       # Error: 3 failed payments, in a log
SURE = re.compile(r"[ \t]*(?:(?:Type )?Errors[ \t]+[1-9]|(?-i:FAIL(?:ED)?|not ok)\b|Failed!|E {3}|error TS|coverage failure)|.*\bthreshold\b", re.IGNORECASE)
# How a build says that it broke.
BROKE = re.compile(r"^\W*Failed to compile\b|\berror during build\b|\bbuild failed\b|\bELIFECYCLE\b|\bLifecycle script\b[^\n]{0,60}\bfailed\b|^npm (?:error|ERR!) code \S|\bcould not compile\b|^vet: |\bCode style issues found\b|^(?:\S*make\S*: )?\*\*\* .*\bError [1-9]"
                   r"|^(?![>$] )[^\n]*\bexit(?:ed)?(?: with)?(?: code| status)?(?::? |=)[1-9]", re.IGNORECASE | re.MULTILINE)       # not in the script that npm shows first
VITE_BUILT = re.compile(r"^\u2713 built in [\d.]+m?s\s*\Z", re.MULTILINE)       # its last line, and only when all went well
OWN_SCRIPT = re.compile(r"\bLifecycle script [`'\"]?([\w:.-]+)[`'\"]? failed")
HEADER = re.compile(r"^[>$] \S", re.MULTILINE)       # npm, pnpm and Yarn show each script before they run it
LATER = re.compile(r"\bcould not compile\b|\bfailed to compile\b|\berror during build\b|\bwould (?:be )?reformat|^Diff in \S|\bCode style issues found\b|\berror TS\d|\b\d+ problems? \(|\b\d+ errors?, \d+ warnings?\b|\bFound \d+ errors?\b|^\d+ issues?:", re.IGNORECASE | re.MULTILINE)       # what no test program says
SCRIPT = re.compile(r"^> \S+@\S+ \S[^\n]*\n> .*$|^\$ .*$", re.MULTILINE)            # what npm, Yarn and Bun show first: the script itself
TRACEBACK = re.compile(r"^Traceback \(most", re.MULTILINE)       # a test that passes may log one
# Words of trouble beside a total. When the exit is lost behind a pipe, they leave it open whether all went well.
TROUBLE = re.compile(r"^\W*(?:\w+ )?(?:error|err!)(?=\W|$)|^Traceback \(most|\*\*\* .*\bError\b|\b(?-i:FAIL(?:ED|URE)?)\b|\bfail(?:ed|ures?)\b(?!\s+to\b|\s*[:=]?\s*0\b)|\bnot met\b|\bdid(?: not|n't) pass\b|\bSegmentation fault\b|^worker '[^'\n]+' crashed\b|:\("
                     r"|\bELIFECYCLE\b|\bexit(?:ed)?(?: with)?(?: code| status)?(?::? |=)[1-9]", re.IGNORECASE | re.MULTILINE)
ODD = re.compile(r"\b[1-9]\d*(?: [a-z]\w*){0,2} (?:errors?|failing|regressions?|KO)\b|^\W*(?:\w+ )?(?:error|err!)(?=\W|$)|\bdid(?: not|n't) pass\b|\bSegmentation fault\b|\bcommand not found\b|^worker '[^'\n]+' crashed\b", re.IGNORECASE | re.MULTILINE)      # beside the clean total of a tool of your own
NO_TROUBLE = re.compile(r"\b0 (?:(?:tests?|suites?) )?(?:fail(?:ed|ing|ures?)?|errors?)\b", re.IGNORECASE)
PLAYED = re.compile(r"^[ \t]*\d+ passed \([\d.]+(?:ms|s|m|h)\)", re.MULTILINE)       # Playwright tells what failed on the lines above
SKIPPED = re.compile(r"\b([1-9]\d*) skipped\b|\bskipped[=:] ?([1-9]\d*)", re.IGNORECASE)
GOOD_LINE = re.compile(r"^[ \t]*(?:[\u2713\u2714\u221a]|ok \d+ |\(pass\) ).*$|^\S+::.*\bPASSED\b.*$|^.*\bPASSED\b \S+::.*$", re.MULTILINE)      # one test that passed: its name may hold any words
PASSED = re.compile(r"\b(?i:pass(?:ed)?[ \t]*[:=][ \t]*[1-9]\d*[ \t,;|]+fail(?:ed|ures?)?[ \t]*[:=][ \t]*0)\b|\b[1-9]\d*[ \t]+(?:tests?[ \t]+)?(?:passed|passing)\b|\bpass[ \t]+[1-9][^\0]{0,80}\bfail[ \t]+0\b|\b[1-9]\d* pass\s+0 fail\b|\btest result: ok\. [1-9]|^Ran [1-9]\d* tests?\b[^\n]*\n\s*OK\b|\bTests run: [1-9]\d*, Failures: 0, Errors: 0\b|\b[1-9]\d* examples?, 0 failures\b|^OK \([1-9]\d* tests?|\b[1-9]\d* tests?, 0 failures\b|\bPassed!\s+-\s+Failed:\s+0, Passed:\s+[1-9]", re.MULTILINE)
GO_PASSED = re.compile(r"^ok\s+\S+\s+(?:[\d.]+s|\(cached\))", re.MULTILINE)
SOME_LEFT = re.compile(r"\b[1-9]\d* deselected\b")
COUNTS = re.compile(r"\b(\d{1,7})\s*(?:/|of|out of)\s*(\d{1,7})\s+(?:\w+\s+)?(?:passed|passing|pass|ok|succeeded)\b|\b(\d{1,7})\s+(?:\w+\s+)?(?:passed|passing|succeeded)\s+(?:out\s+)?of\s+(\d{1,7})\b", re.IGNORECASE)     # "8 of 10 passed"
NONE_RAN = re.compile(r"\bno tests? (?:ran|found|to run|files|files found)\b|\b(?:collected|ran|running) 0 (?:items|tests)\b|\b0 (?:passed|passing|tests)\b|\btests 0\b|\bis up to date\.|\bnothing to be done for\b|\b\d+ (?:skipped|deselected)\b"
                      r"|\btests are skipped\b|\bno examples found\b|\b0 examples\b|\bno tests executed\b|\bexecuted 0 tests\b|^> (?:echo|true|exit 0)\b[^&|;\n]*(?:&& ?(?:exit 0|true)[ \t]*)?$", re.IGNORECASE | re.MULTILINE)
GIT_SPOKE = re.compile(r"^(?:To \S+$| ! \[|error: (?:failed to push|src refspec)|fatal: |remote: |On branch |nothing to commit|Everything up-to-date|\[[\w./-]+ (?:\(root-commit\) )?[0-9a-f]{7,}\])", re.MULTILINE)
IDLE = re.compile(r":test (?:NO-SOURCE|SKIPPED)\b")                             # what Gradle says of a module with no tests
DID = re.compile(r"^> Task \S*:test(?: UP-TO-DATE| FROM-CACHE)?[ \t]*$", re.MULTILINE)
NOT_STARTED = re.compile(r"\bcommand not found\b|\bNo module named (?:pytest|unittest|tox|nox|mypy|ruff)\b|\bMissing script\b|\bNo such file or directory: '?(?:pytest|npm)", re.IGNORECASE)
# What a tool of your own returns instead of the words of a test program.
BAD_RESULT = re.compile(r"[\"']?\b(?:exit[_ ]?(?:code|status)|return_?code)\b[\"']?\s*[:= ]\s*-?[1-9]|[\"'](?:passed|ok|success|succeeded)[\"']\s*:\s*false|[\"'](?:code|status|rc)[\"']\s*:\s*-?(?!2\d\d\b)[1-9]"
                        r"|[\"'](?:status|state|result|outcome|conclusion)[\"']\s*:\s*[\"'](?:fail|err|broke|time|cancel)|\*\*\* .*\bError \d"
                        r"|\bexited (?:with )?(?:code |status )?[1-9]|[\"'](?:failed|failures?|errors?)(?:_?(?:tests?|count|cases?|suites?|total))?[\"']\s*:\s*(?:[1-9]|true|[\[{]\s*[^\s\]}]|[\"'][^\"'])", re.IGNORECASE)
BAD_START = re.compile(r"\W*(?:false|failed|failure|\w*error|red(?=\W*\Z))\b(?![\"']?\s*[:=]\s*(?:0\b|null|none|false|[\"'\[{]\s*[\"'\]}]))", re.IGNORECASE)
GOOD_RESULT = re.compile(r"[\"']?\b(?:exit[_ ]?(?:code|status)|return_?code)\b[\"']?\s*[:= ]\s*0\b|[\"'](?:passed|ok|success|succeeded)[\"']\s*:\s*(?:true|[1-9])"
                         r"|\A\W*(?:ok|true|pass(?:ed)?|success|succeeded|green|all (?:\w+ )?(?:tests|checks) pass(?:ed)?)\W*\Z", re.IGNORECASE)
# A tool of your own that is a check: run_tests, npm_test, lint, build_project. Not verify_customer, build_report or book_test_drive.
CHECK_TOOL = re.compile(r"(?:^|__)(?:(?:run|execute|exec|do|npm|yarn|pnpm|go|cargo|make|all|the|unit|e2e|integration|project|smoke|regression|backend|frontend|api|web|ui)[_-]?)*"
                        r"(?:tests?|pytest|jest|vitest|lint(?:er)?|type[_-]?check(?:er)?|build|verify|checks?)(?:[_-]?(?:suites?|runner|run|all|code|project|app|repo|files?|changes?|unit|e2e))*$", re.IGNORECASE)
# How a coding tool words a refusal, and a command it left running.
REFUSED = re.compile(r"\s*(?:The user doesn't want to|Permission (?:to use|for)\b.{0,300}denied|Claude requested permission)", re.DOTALL)
BACKGROUND = re.compile(r"\bCommand\b.{0,120}\bbackground(?:ed)?\b")


class Part:
    """One command of a shell line: its words, what stands after it, and whether its exit is used up by something else."""

    def __init__(self, inner: bool, group: tuple[int, ...]) -> None:
        self.words: list[str] = []
        self.after = ""                 # "&&", "||", "|", ";", "&", or "" at the end
        self.inner = inner              # inside $( ) or backticks
        self.out = False                # its output goes to a file
        self.into: list[str] = []       # and these are the files
        self.group = group              # the brackets it stands in: a `cd` there ends with them


def parts(command: str) -> list[Part]:
    """The commands of a shell line, in order. Quotes, comments, here-documents, groups and redirections are understood."""
    text = re.sub(r"\\\r?\n", " ", command)[:20_000]
    done: list[Part] = []
    now, word, i, ends = Part(False, ()), None, 0, []     # ends: the here-documents whose bodies start on the next line
    outer: list[tuple[Part, str | None, str]] = []        # what a $( ) stands in
    group: tuple[int, ...] = ()

    def close(after: str) -> None:
        nonlocal now, word
        if word is not None:
            now.words.append(word)
            word = None
        if now.words:
            now.after = after
            done.append(now)
        elif after and done and not done[-1].after:
            done[-1].after = after                        # ") | tail": what follows a group follows its last command
        now = Part(now.inner, group)

    while i < len(text):
        if len(group) > 50:
            return []                                     # nobody writes this: it is made to be slow
        c = text[i]
        if c == "'":
            j = text.find("'", i + 1)
            j = len(text) if j < 0 else j
            word, i = (word or "") + text[i + 1:j], j + 1
        elif c == '"':
            m = re.compile(r'"((?:[^"\\]|\\.)*)"?', re.DOTALL).match(text, i)
            word, i = (word or "") + m[1], m.end()
        elif c == "\\":
            word, i = (word or "") + text[i + 1:i + 2], i + 2
        elif c == "#" and word is None:
            i = text.find("\n", i) if "\n" in text[i:] else len(text)
        elif text.startswith("$((", i):
            j = text.find("))", i)
            word, i = (word or "") + "0", len(text) if j < 0 else j + 2
        elif text.startswith("$(", i) or (c == "`" and not (outer and outer[-1][2] == "`")):
            outer.append((now, word, c))
            group = (*group, i)
            now, word, i = Part(True, group), None, i + (2 if c == "$" else 1)
        elif outer and c == {"$": ")", "`": "`"}[outer[-1][2]] and (c == "`" or len(group) == len(outer[-1][0].group) + 1):
            close(";")
            now, word, _ = outer.pop()
            group = now.group
            word, i = (word or "") + "$", i + 1
        elif text.startswith("<<", i) and not text.startswith("<<<", i):
            m = re.compile(r"<<-?\s*([\"']?)([\w.-]+)\1").match(text, i)
            i = m.end() if m else i + 2
            if m:
                ends.append(m[2])
        elif c in "<>" or text.startswith("&>", i):
            m = re.compile(r"&>>?|<<<|>>?&?|>\||<&?").match(text, i)
            fd, i = (word if word is not None and word.isdigit() else ""), m.end()
            word = None if fd else word
            if word is not None:
                now.words.append(word)
                word = None
            to = re.compile(r"[ \t]*(\d+|-)(?![\w.])" if m[0].endswith("&") else r"[ \t]*(\"[^\"]*\"|'[^']*'|[^\s;|&()<>]+)").match(text, i)
            i = to.end() if to else i
            now.out = now.out or (">" in m[0] and not m[0].endswith("&") and fd != "2")
            if to and ">" in m[0] and not m[0].endswith("&"):
                now.into.append(to[1].strip("\"'"))
        elif c == "\n":
            close(";")
            i += 1
            for end in ends:
                m = re.compile(r"^[ \t]*" + re.escape(end) + r"[ \t]*$", re.MULTILINE).search(text, i)
                i = m.end() if m else len(text)
            ends = []
        elif c in " \t\r":
            if word is not None:
                now.words.append(word)
                word = None
            i += 1
        elif c in ";|&":
            op = next(o for o in ("&&", "||", "|&", ";;", c) if text.startswith(o, i))
            close({"|&": "|", ";;": ";"}.get(op, op))
            i += len(op)
        elif c in "()":
            close("" if c == ")" else ";")
            group = (*group, i) if c == "(" else group[:-1] if len(group) > (len(outer[-1][0].group) + 1 if outer else 0) else group
            now.group = group
            i += 1
        else:
            m = re.compile(r"[^\s'\"\\$`<>;|&()#]+|.", re.DOTALL).match(text, i)
            word, i = (word or "") + m[0], m.end()
    close("")
    while outer:                                          # a $( that never closed
        now, word, _ = outer.pop()
        close("")
    return done


def _program(words: list[str]) -> tuple[str, bool, list[str], bool] | None:
    """The check a command starts: its name, whether it runs tests, the words after it, and whether it names only some."""
    some = False
    while words and re.match(r"[A-Za-z_]\w*=", words[0]):
        some = some or words[0].startswith(SETS) or bool(GIVEN.match(words[0])) and any(
            w.rsplit("/", 1)[-1] in SCRIPTS | BUILDERS for w in words) and not BUILDS.match(words[0])
        words = words[1:]
    started = False
    for i, word in enumerate(words):
        name, rest = word.rsplit("/", 1)[-1], words[i + 1:]
        if re.fullmatch(r"python[\d.]*|pypy3?", name):
            k = 0
            while k < len(rest) and rest[k].startswith("-") and rest[k] not in ("-m", "-Im"):
                k += 2 if rest[k] in ("-W", "-X") else 1
            if rest[k:k + 1] in (["-m"], ["-Im"]) or k < len(rest) and rest[k].rsplit("/", 1)[-1] == "manage.py":
                started = True
                continue
            return None
        if name == "node" or name == "bun" and rest[:1] == ["test"]:
            if name == "node" and not any(w in ("--test", "--check") for w in rest):
                return None
            tests = name == "bun" or "--test" in rest
            return f"{name} {'test' if name == 'bun' else '--test' if tests else '--check'}", tests, [w for w in rest if w not in ("--test", "test")], some
        if name in TEST_TOOLS or name in OTHER_TOOLS:
            return name, name in TEST_TOOLS, rest[1:] if name == "vitest" and rest[:1] in (["run"], ["watch"]) else rest, some
        if name in FORMATS and "--check" in rest and (len(FORMATS[name].split()) == 1 or rest[0] == FORMATS[name].split()[1]):
            return FORMATS[name], False, [w for w in rest if w not in ("--check", "format", "fmt")], some
        if name in WITH_WORD:
            at = next((n for n, w in enumerate(rest) if not w.startswith("-")), -1)
            return (f"{name} {rest[at]}", name not in NO_TEST, rest[at + 1:], some) if at >= 0 and rest[at] in WITH_WORD[name] else None
        if name in BOXES:                                 # what runs inside it, after the options and the name of the box
            at = next((n for n, w in enumerate(rest) if w in ("exec", "run")), len(rest)) + 1
            while at < len(rest) and rest[at].startswith("-"):
                at += 2 if BOX_VALUED.match(rest[at]) else 1
            inner = _program(rest[at + 1:])
            return inner and (*inner[:3], inner[3] or any(s in w for s in SETS for w in rest[:at]))      # exec -e PYTEST_ADDOPTS=... web pytest
        if name in SCRIPTS or name in BUILDERS:
            return _script(name, rest, some)
        if name in STARTERS or word.startswith("-") and started or started and (word.isdigit() or re.fullmatch(r"\d+[smh]|[A-Za-z_]\w*=.*", word, re.DOTALL)):
            some = some or word.startswith(SETS)          # env PYTEST_ADDOPTS=... pytest
            started = True
            continue
        if started and (words[i - 1].startswith("--") or words[i - 1] in ("-W", "-X")):     # the value of a starter's own option: uv run --with x pytest
            continue
        return None
    return None


TEST_GOAL = re.compile(r":?(?:[\w-]+:)*(?:t|tests?|verify)(?:[:-][\w:.-]+)?")


def _script(name: str, rest: list[str], some: bool) -> tuple[str, bool, list[str], bool] | None:
    """npm test, pnpm run lint, go test, make -C x test, ./gradlew test ..."""
    skip, many = False, name in ("make", "just", "rake") or name.startswith(("gradle", "mvn"))
    for i, w in enumerate(rest):
        if skip:
            skip = False
            continue
        if w.startswith("-"):
            some = some or bool(re.match(r"(?:-w|-F|-pl|-p|--filter|--workspace|--package|--project)(?:=|$)", w)) \
                or name.startswith(("gradle", "mvn", "dotnet", "cargo", "swift")) and not w.startswith("-T") and bool(PICKS.match(w))      # mvn -Dtest=One test, but not -T 4
            skip = w in ("-C", "-f", "-w", "-F", "-pl", "-p", "--filter", "--workspace", "--prefix", "--dir", "--cwd", "--package", "--manifest-path", "--directory")
            continue
        if name in SCRIPTS and w in ("run", "exec", "dlx", "x", "workspace", "workspaces"):
            continue
        if name in SCRIPTS and (w in TEST_TOOLS or w in OTHER_TOOLS or w in WITH_WORD or w in FORMATS):
            return _program([w, *rest[i + 1:]])
        plain = re.fullmatch(r":?(?:[\w-]+:)*(t|test|tests|nextest|check|verify|vet|clippy|lint|build|typecheck|type-check|validate|e2e|cy(?=:(?:run|ci)))((?:[:-][\w:.-]+)?)", "verify" if name.startswith("mvn") and w in ("install", "package", "deploy", "integration-test") else w)
        if name in SCRIPTS or name in ("make", "just", "rake", "mix", "deno") or name.startswith(("gradle", "mvn", "dotnet", "swift", "go", "cargo")):
            if not plain:
                if name in ("make", "just", "gradle", "gradlew", "mvn", "mvnw") and i + 1 < len(rest):
                    some = some or bool(GIVEN.match(w)) and not BUILDS.match(w)     # make TESTS=one.py test
                    continue                              # make clean test, mvn clean verify
                return None
            tests = plain[1] in ("t", "test", "tests", "nextest", "e2e", "cy") or name in ("mvn", "mvnw") and plain[1] == "verify" or name.startswith("gradle") and plain[1] in ("check", "build")
            if many and not tests and any(TEST_GOAL.fullmatch(x) for x in rest[i + 1:]):
                continue                                  # make lint test
            part = plain[1] in ("e2e", "cy") or bool(plain[2]) and plain[2][1:] not in ("ci", "all", "run", "once", "coverage", "cov") or bool(w[:plain.start(1)].strip(":")) and (name.startswith(("gradle", "nx")) or ":" in w[:plain.start(1)].strip(":"))
            more = [x for x in rest[:i] if "=" in x and not x.startswith("-")] + rest[i + 1:]
            if name == "turbo":
                more = [x for x in more if x.startswith("-")]       # turbo run test lint
            if name in SCRIPTS:                           # npm test -w packages/a
                own = more[:more.index("--")] if "--" in more else more
                some = some or any(re.match(r"(?:-w|-F|--filter|--workspace)(?:=|$)", x) for x in own)
            if tests and (any(NO_TESTS.match(x) for x in rest) or name.startswith("gradle") and any(a in ("-x", "--exclude-task") and "test" in b.lower() for a, b in pairwise(rest))):
                return f"{name} {w} without tests", False, more, some
            return f"{name} {w}", tests, more[1:] if w == "nextest" else more, some or tests and part
    return None


def _picked(name: str, rest: list[str]) -> tuple[list[str], list[str]]:
    """The words that make a test command run only some of the tests, and options that perhaps do."""
    doubt: list[str] = []
    line = NOT_TESTS.sub("", " ".join(rest)).split() if any(w.startswith("--ignore") for w in rest) else rest
    out, valued = [], False
    for w, after in zip(line, [*line[1:], ""]):
        if valued:
            valued = False
        elif name in ("nox", "tox") and w in ("-s", "-e", "--session", "--sessions"):
            valued = True
            if not re.fullmatch(r"(?:tests?|py)[\d.-]*", after):
                out.append(after)
        elif name == "unittest" and w in ("-s", "--start-directory", "-p", "--pattern"):
            valued = True
            if not ALL.match(after) and after not in ("test*.py", "test_*.py"):
                out.append(f"{w} {after}")
        elif BUILDS.match(w):
            continue
        elif name == "ctest" and re.match(r"-(?:R|L|E|LE|I)$|--(?:tests|label|exclude)-", w):
            out.append(w)
        elif name == "jest" and w == "-i" or name.startswith("deno") and w == "-A" or name == "ctest" and re.match(r"-VV?$", w):
            continue
        elif name.startswith("mvn") and w.startswith("-T"):
            valued = w == "-T"
        elif name in ("pytest", "py.test") and re.match(r"-o|--override-ini(?:=|$)", w):
            valued = w in ("-o", "--override-ini")
            if NARROWS.search(after if valued else w):
                out.append(f"{w} {after}" if valued else w)
        elif name.startswith("cargo") and re.match(r"-p|--(?:bin|test)$", w) or name == "jest" and w == "-o" or PICKS.match(w) or GIVEN.match(w):
            out.append(w)
        elif re.match(r"(?:-c|--config(?:-file)?)(?:=|$)", w) and not name.startswith(("go ", "cargo", "dotnet")):
            valued = "=" not in w
            if not USUAL.match(after if valued else w.split("=", 1)[1]):
                doubt.append(f"{w} {after}" if valued else w)
        elif w.startswith("-") and w != "--":
            valued = bool(VALUED.match(w))
            if not valued and not HOW.match(w) and not VALUED.match(w.split("=", 1)[0]):
                doubt.append(w)
        elif "=" in w and name.split()[0] in ("make", "just", "rake"):
            if not PLAIN_VAR.match(w):
                doubt.append(w)
        elif name.startswith("make") or "=" in w and "/" not in w:
            continue
        elif not ALL.match(w) or name.startswith("go ") and w == ".":
            out.append(w)
    if name.startswith("go ") and not any(w.endswith("...") and w in ("./...", "...") for w in line):
        out.append(".")                                   # without ./... it is the one package
    return out, doubt


def _scope(words: list[str], bare: bool) -> str:
    """The files, folders or packages that a lint, a type check or a build was told to look at, or "" for all of them.
    `bare`: any word that is not an option is one. Else only what looks like a path."""
    out, before = [], ""
    for w in words:
        one = re.match(r"--(?:project|workspace|filter|package)=(.+)", w)
        if one or re.fullmatch(r"-[pwF]|--(?:project|workspace|filter|package)", before):
            out.append(one[1] if one else w)
        elif not w.startswith("-") and not re.match(r"-[coC]$|--(?:[\w-]*config|out|cache|prefix|dir|cwd|root)", before) and "=" not in w \
                and (re.search(r"/|\w\.(?:pyi?|[cm]?[jt]sx?|vue|go|rs)$", w) or bare and (not before.startswith("-") or HOW.match(before) or FIXES.match(before))):
            out.append(w)
        before = w
    names = {os.path.normpath(re.sub(r"(?:^|/)tsconfig\.json$", "", w)) for w in out}
    return "" if names & {".", "...", "**", "**/*"} else " ".join(sorted(names))


def _inner(words: list[str]) -> str | None:
    """The command line that bash -c, or env X=1 sh -c, is given."""
    for i, w in enumerate(words):
        if w.rsplit("/", 1)[-1] in SHELLS:
            return next((words[k + 1] for k in range(i + 1, len(words) - 1) if re.fullmatch(r"-\w*c", words[k])), None)
        if not (w in STARTERS or "=" in w or w.startswith("-") or re.fullmatch(r"\d+[smh]?", w)):
            return None
    return None


def _bare(p: Part) -> tuple[list[str], bool]:
    """A command's words without the shell's own, and whether those use up its exit."""
    words, cond = list(p.words), False
    while words and words[0] in ("if", "then", "do", "while", "until", "!", "{", "else", "elif"):
        cond = cond or words[0] in ("if", "while", "until", "!", "elif")
        words.pop(0)
    return words, cond


def checks(command: str, where: str = "", handed: bool = False) -> list[dict]:
    """The checks in a shell command, each with its folder, whether it runs tests, and what it was narrowed to.
    `handed`: the shell already holds a setting that picks tests, such as an exported PYTEST_ADDOPTS."""
    out: list[dict] = []
    line = parts(command)
    stands: dict[tuple[int, ...], str] = {(): where}
    start, inner = where, []
    known = {"HOME": os.path.expanduser("~")}     # T=/tmp/copy; cd $T && pytest: a run in a copy is not about the work

    def filled(text: str) -> str:
        quoted = re.fullmatch(r"\$\((.*)\)", text, re.DOTALL)          # "$(git rev-parse --show-toplevel)"
        ran = quoted[1].split() if quoted else inner if text == "$" else []
        if ran[:1] == ["mktemp"]:
            return "/tmp/made"
        if ran[:3] == ["git", "rev-parse", "--show-toplevel"]:      # shortcut: the folder the task runs in is taken for the top, ask git when a sub-folder matters
            return start if f"{where}/".startswith(f"{start}/") else where
        return re.sub(r"\$\{?(\w+)\}?", lambda m: where or m[0] if m[1] == "PWD" else known.get(m[1]) or ("/tmp/made" if TEMPORARY.search(m[1]) else m[0]), text)

    maybe: int | None = None                              # after ||: it runs only when what stands before it fails
    for n, p in enumerate(line):
        if n and line[n - 1].after == "||":
            maybe = len(line[n - 1].group) if maybe is None else min(maybe, len(line[n - 1].group))
        elif n and line[n - 1].after in (";", "&") and maybe is not None and len(p.group) <= maybe:
            maybe = None
        group = p.group
        while group not in stands:
            group = group[:-1]
        where = stands[group]
        words, cond = _bare(p)
        inner = line[n - 1].words if n and line[n - 1].inner and not (n > 1 and line[n - 2].inner) else []       # what stands in this command's $( ), if it is one
        if words[:1] in (["cd"], ["pushd"]) and len(words) > 1:
            stands[p.group] = os.path.normpath(os.path.join(where, os.path.expanduser(filled(words[1]))))
            continue
        if all(re.match(r"[A-Za-z_]\w*=|-\w+$", w) or w in ("export", "declare", "typeset") for w in words):
            handed = handed or any(w.startswith(SETS) for w in words)
            for m in filter(None, (re.match(r"([A-Za-z_]\w*)=(.+)", w, re.DOTALL) for w in words)):
                known[m[1]] = filled(m[2])
        after = [q.after for q in line[n:]]
        own = not (p.inner or cond or maybe is not None) and all(a == "&&" for a in after[:-1]) and after[-1] == ""
        piped = []
        for q in line[n:-1]:
            if q.after != "|":
                break
            piped.append(line[n + len(piped) + 1].words)
        sifted = any(w and w[0] in SIFTS and not (w[0] in ("grep", "egrep", "rg") and re.search(r"fail", " ".join(w), re.IGNORECASE)
                                                  and not any(re.match(r"-\w*v|--invert", x) for x in w)) for w in piped)
        tail = any(w and w[0] == "tail" for w in piped)
        inside = _inner(words)
        if inside is not None:
            out += [{**c, "_own": c["_own"] and own, "_after": c["_after"][:-1] + [c["_after"][-1] or after[0], *after[1:]], "_out": c["_out"] or p.out,
                     "_sifted": c["_sifted"] or sifted, "_tail": c["_tail"] or tail, "_at": n} for c in checks(inside, where, handed or any(w.startswith(SETS) for w in words))]
            continue
        found = _program(words)
        if not found or "nextest list" in " ".join(words) or any(LISTS.match(w) for w in words if not (w == "-V" and found[0] == "ctest")):
            continue
        name, tests, rest, some = found
        own_words = words[next(k for k, w in enumerate(words) if w.rsplit("/", 1)[-1].startswith(name.split()[0])) + 1:]        # not those of `nice -n 10` before it
        if (dry := DRY.get(name.split()[0])) and any(re.match(dry, w) for w in own_words):
            continue
        some = some or handed
        folder = next((v for k, w in enumerate(words) for o in ("-C", "--prefix", "--dir", "--cwd", "--directory", "--root", "--rootDir")
                       if (v := words[k + 1] if w == o and k + 1 < len(words) else w[len(o) + 1:] if w.startswith(o + "=") else "")), "")
        folder = os.path.normpath(os.path.join(where, filled(folder))) if folder else where
        picked, doubt = _picked(name, rest) if tests else ([], [])
        # the last lines of many packages, or of a browser test, do not show what failed above them
        sifted = sifted or tail and (name.split()[0] in ("playwright", "turbo", "nx", "lerna", "dotnet") or any(re.match(r"-r$|--recursive$|--workspaces$|-ws$", w) for w in own_words))
        ignores = any("failure.ignore" in w.lower() or "failureignore" in w.lower() for w in own_words) or name.startswith("make") and any(re.match(r"-\w*i\w*$|--ignore-errors$", w) for w in own_words)
        only = " ".join([*picked, *(words if some and tests else ())])
        maybe_some = " ".join(doubt) if tests and not only else ""
        if not tests:
            bare = name.split()[0] in {*OTHER_TOOLS, *NO_TEST, "black", "prettier"}
            only = _scope(rest if bare else own_words, bare)
        out.append({"name": name, "folder": folder, "tests": tests, "part": tests and bool(only or maybe_some or IN_TESTS.search(folder + "/")),
                    "only": (only or maybe_some)[:120], **({"doubt": True} if maybe_some else {}), "_out": p.out, "_after": after, "_own": own and not ignores, "_sifted": sifted, "_tail": tail, "_next": line[n + 1].words[:1] if after[0] == "&&" and n + 1 < len(line) else [], "_soft": "--if-present" in words,
                    "_fixes": any(FIXES.match(w) for w in words), "_at": n,
                    # the command after it, and the last one, prints how it ended: npm run build; echo "exit: $?"
                    "_asks": len(line) == n + len(piped) + 2 and line[-2].after == ";" and line[-1].words[:1] in (["echo"], ["printf"])
                             and bool(re.search(r"PIPESTATUS\[0\]|pipestatus\[1\]" if piped else r"\$\?", " ".join(line[-1].words)))})
    return out


def _bad(words: re.Pattern, text: str, clean: bool) -> re.Match | None:
    """Where this output says that something failed."""
    for m in words.finditer(text):
        if not clean or SURE.match(m[0]) or TOTAL_LINE.match(text, text.rfind("\n", 0, m.start()) + 1):
            return m
    return None


def _hides(c: dict, text: str) -> bool:
    """Whether the end of what this script printed may hide a failure: it runs the tests of several packages one after
    another, also after one failed, and its first lines, which name the script, are cut off."""
    tool, *script = c["name"].split()
    if not c["_tail"] or tool not in ("npm", "yarn", "pnpm", "bun"):
        return False
    try:
        with open(os.path.join(c["folder"], "package.json"), encoding="utf-8") as f:
            runs = str(json.load(f)["scripts"][script[-1]])
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return False
    many = re.search(r"\b(?:npm|pnpm|yarn|bun)\b[^&|;]*\s(?:-r|-ws|-w|--recursive|--workspaces?|--filter|workspaces)\b|(?:^|\s)(?:turbo|nx|lerna|npm-run-all|run-[ps]|concurrently)\s", runs)
    return bool(many) and not any(x.strip().startswith((f"> {runs}", f"$ {runs}")) for x in text.strip().split("\n")[:3])     # $: Yarn 1 and Bun


def _text(block: dict) -> str:
    content = block.get("content")
    if isinstance(content, list):
        content = "\n".join(str(b.get("text", "")) for b in content if isinstance(b, dict))
    return COLOUR.sub("", str(content or ""))


def said(text: str, status: str | None = None, cut: bool = False) -> str:
    """How a check of your own came out: "passed", "failed", or "" when what it returned does not say. A
    function that returns is not a test that passed: many return "2 failed" or an exit code. `status` is
    the word of a ToolResult, and `cut` says that the text is not all of it."""
    text = GOOD_LINE.sub("", COLOUR.sub("", text).replace("\\n", "\n"))      # inside JSON a new line is two signs
    passed = first = PASSED.search(text) or GO_PASSED.search(text)
    counts = [(int(m[1] or m[3]), int(m[2] or m[4])) for m in COUNTS.finditer(text)]
    totals, done, left = ([int(n) for n in re.findall(rf"\b(?:{word})[\"']?\s*[:=]\s*(\d{{1,7}})\b(?![ \t]+(?:passed|failed|skipped)\b(?!\s*[=:]))", text)]
                          for word in ("total|tests", "passed", "skipped"))       # {"passed": 8, "total": 10}, tests=10 passed=8
    if totals and done:
        if len(totals) != len(done):                    # which belongs to which is not known
            left = left if len(left) == 1 and len({*totals}) == 1 else []
            totals, done = [max(totals)], [max(done)]
        if left and len(left) != len(done):             # skipped is told for some suites only, or twice: hold the sums together
            totals, done, left = [sum(totals)], [sum(done)], [sum(left) if len(left) < len(done) else max(left)]
        counts += [(n + skip, of) for n, of, skip in zip(done, totals, left or [0] * len(done))]
    if counts:
        passed = all(done >= of > 0 for done, of in counts)
        cut = cut or not passed
    if FAILED.search(text) or TRACEBACK.search(text) and not passed or BAD_RESULT.search(text) or BAD_START.match(text) and not passed or BROKE.search(SCRIPT.sub("", text[first.start() if first else 0:])) \
            or re.search(r"^\W*Failed to compile\b|^\W*error during build\b", text, re.IGNORECASE | re.MULTILINE):
        return "failed"
    if status == "ok" and not cut:
        return "passed"
    if passed and ODD.search(text):
        return ""                           # a clean total, and words of trouble beside it
    if cut or re.match(r"\(.*,\s*-?[1-9]\d*\)\Z|\(\s*-?[1-9]\d*\s*,", text, re.DOTALL) or BAD_START.match(text) or NONE_RAN.search(text) and not passed:
        return ""                           # what was cut off may be the worse half
    return "passed" if passed or GOOD_RESULT.search(text) else ""


def judged(found: list[dict], block: dict, background: bool = False) -> list[dict]:
    """The checks of a command with how each came out: "passed", "failed", or "" when neither its exit nor its words say.

    A command that was refused ran no check, so none comes back."""
    whole = _text(block)
    if block.get("is_error") and REFUSED.match(whole):
        return []
    text, error = GOOD_LINE.sub("", whole[-20_000:]), bool(block.get("is_error"))
    unknown = background or bool(BACKGROUND.search(whole[:400] + "\n" + whole[-600:])) or bool(NOT_STARTED.search(text))
    of_tests = [c for c in found if c["tests"]]
    # Totals that a cut-off output may leave alone: vitest and jest say on another line that a whole file failed.
    cut = re.search(r"^[ \t]*Tests:?[ \t].{0,200}?\b\d{1,9} passed", text, re.MULTILINE) and not re.search(r"Test (?:Files|Suites)\b", text) \
        or whole.lstrip().startswith("<persisted-output>")      # the tool kept the rest in a file
    good, plain = PASSED.search(text), GO_PASSED.sub("ok", text)       # shop/errors 1.2s is a package, not an error
    bad, tests_bad = (_bad(words, plain, bool(good)) for words in (FAILED, TESTS_FAILED))
    bad = bad or not good and TRACEBACK.search(text)
    first = good or GO_PASSED.search(text) or DID.search(text)      # what stands above the first total is about something else
    after = text[first.start() if first else 0:]
    if any(c["tests"] and c["_next"] == ["git"] for c in found) and (spoke := GIT_SPOKE.search(after)):
        after = after[:spoke.start()]   # git runs only when the tests before && passed, and its trouble is its own
    trouble, played = TROUBLE.search(NO_TROUBLE.sub("", after)), PLAYED.search(text)
    none = NONE_RAN.search(text) or IDLE.search(text) and not DID.search(text)
    if of_tests and len(of_tests) < len(found):           # a lint beside the tests does not answer for them
        other_bad = FAILED.search(TESTS_FAILED.sub("", plain))
    else:
        other_bad = bad or not of_tests and BROKE.search(SCRIPT.sub("", re.sub(r"\A(?:Error: )?Exit code \d+", "", text)))       # nor the exit of the whole command, which may be grep's
    out = []
    for c in found:
        go = c["name"].startswith("go ")
        whole_run = go and GO_PASSED.search(text) or c["name"].startswith("gradle") and "BUILD SUCCESSFUL" in text and DID.search(text)     # they end with FAIL when one did
        passed_words = (good or whole_run) and not cut and not trouble and not c["_out"] and not c["_sifted"] and not (played and c["_tail"])
        if error and c["_own"] and c["_after"] == [""]:     # it ran alone and did not end well, whatever its total says
            passed_words = None
        if error and good and not (tests_bad or cut or c["_out"]) and c["tests"] and len(of_tests) == 1 and c["_after"][0] == "&&" and any(o["_at"] > c["_at"] for o in found) \
                and (HEADER.search(after) and any(o["_at"] > c["_at"] and o["name"].split()[0] in SCRIPTS for o in found) or LATER.search(after)) and not ((own := OWN_SCRIPT.search(text)) and own[1] == c["name"].split()[-1]):
            passed_words = True         # tests && lint: the lint ran, so the tests before it ended well, and the trouble is not theirs
        if error and c["_after"][0] == "&&" and HEADER.search(text) and not HEADER.search(after) and len(found) > 1 and all(o["name"].split()[0] in SCRIPTS for o in found):
            passed_words = None         # each script shows itself first, and the next one never did: this one ended badly after its total
        if passed_words and _hides(c, text):
            passed_words = None         # the last package passed, and what the ones above it said is cut off
        alone = len(of_tests) == 1 if c["tests"] else len(found) == 1       # whose words they are is known
        beside = False
        exit_told = re.search(r"(?:^|[ \t=:])(\d{1,3})[ \t\"'.)\]]*\s*\Z", text, re.MULTILINE) if c["_asks"] and len(found) == 1 and not c["tests"] else None
        if unknown:
            state = ""
        elif not c["tests"] and not c["_soft"] and first and of_tests and all(o["_at"] > c["_at"] and all(a == "&&" for a in c["_after"][:o["_at"] - c["_at"]]) for o in of_tests):
            state = "passed"            # lint && tests: the tests ran, so the lint before them ended well
        elif exit_told:
            state = "failed" if int(exit_told[1]) else "passed"
        elif c["_own"] and not error:
            empty = none and not good and not (go and GO_PASSED.search(text)) \
                or c["name"].startswith("dotnet") and not re.search(r"\bPassed[!:]|\bTotal(?: tests)?: [1-9]|\bsucceeded\b", text, re.IGNORECASE)
            state = "" if c["tests"] and (empty or tests_bad and alone) or c["_soft"] and not good else "passed"
        elif (tests_bad if c["tests"] and len(found) > 1 else bad if c["tests"] else other_bad) and not c["_out"]:
            state, beside = "failed", not alone
        elif c["tests"] and alone and passed_words or alone and c["name"] == "vite build" and not error and not c["_out"] and VITE_BUILT.search(whole):
            state = "passed"
        elif error and good and not bad and c["_own"] and alone and c["_next"]:
            state = ""                  # a clean total, and something after && that may be what failed
        elif error and not c["tests"] and c["_next"]:
            state = ""                  # tsc && git commit: no word of trouble from the first, so it may be the second that failed
        elif error and (c["_own"] or len(c["_after"]) == 1 or all(a == "&&" for a in c["_after"][:-1]) and c["_after"][-1] == ""):
            state, beside = "failed", len(found) > 1 or len(c["_after"]) > 1
        else:
            state = ""
        left = {"part": True, "only": c["only"] or "some were deselected", "doubt": False} if c["tests"] and state == "passed" and SOME_LEFT.search(text) \
            and (alone or c["name"] in ("pytest", "py.test") or not any(o["name"] in ("pytest", "py.test") for o in found)) else {}
        idle = SKIPPED.search(text) if c["tests"] and alone and state == "passed" else None
        out.append({k: v for k, v in c.items() if k[0] != "_"} | left | {"state": state, "beside": beside} | ({"skipped": int(idle[1] or idle[2])} if idle else {}))
    return out


def told(rows: list[dict]) -> str:
    """The one word for a whole command."""
    states = {r["state"] for r in rows}
    return "failed" if "failed" in states else "passed" if states == {"passed"} else ""


def doubtful(block: dict, command: str = "") -> bool:
    """A command that no check was seen in, and that failed with the words of failed tests. One that looks like tests need not end badly: its exit may be lost in a pipe."""
    text, error = _text(block), bool(block.get("is_error"))
    like = test_like(command)
    return (error or like) and not REFUSED.match(text) and bool(TESTS_FAILED.search(GOOD_LINE.sub("", text[-20_000:])) or error and like and TRACEBACK.search(text))


def last_words(command: str) -> bool:
    """Whether nothing after the first test run (or check) changes files, so that what the command changed was changed before it."""
    line, found = parts(command), checks(command)
    first = next((c for c in found if c["tests"]), found[0] if found else None)
    if first is None:
        return False
    known = {c["_at"]: c["_fixes"] for c in found if c["_at"] >= first["_at"]}
    if any(known.values()):
        return False
    for n in range(first["_at"] + 1, len(line)):
        words = _bare(line[n])[0]
        writes = any(not ASIDE.search(w) for w in line[n].into) or words[:1] == ["tee"] and any(re.search(r"\.(?:py|[cm]?[jt]sx?|go|rs|rb|java|kt|cs|php|swift|cpp|[ch]|sh|toml|ya?ml|cfg|ini)$", w) for w in words[1:]) or words[:1] in (["sed"], ["perl"], ["awk"]) and any(re.match(r"-\w*i|--in-place", w) for w in words)      # cat > cart.py, sed -i
        if not (n in known or line[n - 1].after == "|" and not writes or not words or words[0] in QUIET and not writes
                or words[0] == "git" and words[1:2] and words[1] in ("add", "commit", "push", "status", "diff", "log")):
            return False
    return True


def test_like(command: str) -> bool:
    """Whether a command that this does not know looks like it runs tests."""
    for p in parts(command):
        words = _bare(p)[0]
        if words and words[0] not in QUIET and words[0] not in ("git", "gh", "cd", "mkdir", "rm", "cp", "mv", "touch", "find", "chmod", "code", "test", "[", "export") \
                and any(re.fullmatch(r"(?:[\w./-]*[/:._-])?(?:tests?|specs?)(?:\.\w+|[:_-][\w:.-]+)?", w) for w in words[:6]):
            return True
    return False


def paths_removed(command: str) -> list[str]:
    """What `rm` and `git rm` were told to delete, and what `mv` took away, in the folder that a `cd` before it went to."""
    out, at, known = [], "", {"HOME": os.path.expanduser("~")}

    def filled(text: str) -> str:
        return re.sub(r"\$\{?(\w+)\}?", lambda m: known.get(m[1]) or ("/tmp/made" if TEMPORARY.search(m[1]) else m[0]), text)
    for p in parts(command):
        words = _bare(p)[0]
        words = words[1:] if words[:1] == ["export"] else words
        if words and all(re.match(r"\w+=", w) for w in words):
            known |= {w.split("=", 1)[0]: filled(w.split("=", 1)[1]) for w in words}
        if words[:1] == ["cd"]:         # to a folder nobody can know: named as if it had stayed, so that it is still told
            to = filled(words[1]) if len(words) == 2 and words[1] != "-" else ""
            at = os.path.join(at, to) if to and not re.search(r"[$`]", to) else ""
            continue
        words = words[1:] if words[:1] == ["git"] else words
        names = [os.path.normpath(os.path.join(at, w)) if at else w for w in words[1:] if not w.startswith("-")]
        if words[:1] == ["rm"]:
            out += names
        elif words[:1] == ["mv"] and len(names) > 1 and not re.search(r"(?:^|/)(?:tests?|specs?|__tests__)(?:/|$)|(?:^|/)test_|[._-](?:test|spec)\.", names[-1]):
            out += names[:-1]
    return out


# A command that leaves this machine or deletes.
SENDS = re.compile(r"(?:\w+=\S*\s+|(?:sudo|npx|env|time|command|exec)\s+)*(?:git\s+(?:-[cC]\s+\S+\s+)*push\b|gh\s+(?:pr\s+(?:create|merge)|release\s+(?:create|delete|edit|upload))\b|rm\s+-[a-z]*r"
                   r"|(?:npm|pnpm|yarn|twine|cargo|poetry|uv)\s+(?:publish|upload)\b|\S*\bdeploy(?:\.\w+)?(?:\s|$)"
                   r"|vercel\s+(?:\S+\s+)*?--prod\b|(?:docker|podman)\s+(?:image\s+)?push\b|(?:terraform|tofu)\s+(?:\S+\s+)*?(?:apply|destroy)\b|kubectl\s+(?:apply|delete)\b|helm\s+(?:install|upgrade|uninstall)\b"
                   r"|(?:npm|pnpm|yarn|bun|make|just|vercel|netlify|fly|flyctl|railway|firebase|wrangler|serverless|sls|cdk|sam|gcloud|heroku|eb|supabase|convex|kubectl|az|aws)\s+(?:\S+\s+){0,3}?\S*\bdeploy\b)", re.IGNORECASE)
AWAY = re.compile(r"\bgit\s+push\b|\brm\s+-[a-z]*r|\bdeploy\b|\bpublish\b|\bdrop\s+(?:table|database)\b", re.IGNORECASE)


def outward(command: str) -> bool:
    """Whether a shell command sends something out or deletes. Text it only carries, such as a file it writes, does not count."""
    for p in parts(command):
        words = _bare(p)[0]
        inside, text = _inner(words), " ".join(words)[:2000]
        if SENDS.match(text) or inside and outward(inside) or words[:1] and words[0] in ("ssh", "psql", "mysql", "sqlite3") and AWAY.search(text):
            return True
    return False


def edited(block: Any) -> list[tuple[str, list[str]]]:
    """The lines an edit call takes out and puts in, for when its result does not carry them."""
    args = block if isinstance(block, dict) else {}
    pairs = args.get("edits") if isinstance(args.get("edits"), list) else [args]
    lines = [m + x for p in pairs if isinstance(p, dict) for m, k in (("-", "old_string"), ("+", "new_string")) if isinstance(p.get(k), str) for x in p[k].split("\n")]
    return [(str(args.get("file_path") or ""), lines)]
