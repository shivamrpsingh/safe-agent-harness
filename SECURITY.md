# Security

## Reporting a vulnerability

Report it privately: open a [GitHub security advisory](https://github.com/shivamrpsingh/safe-agent-harness/security/advisories/new).
Do not open a public issue. Say what you found, how to reproduce it, and which version you used.

## What counts

A way to make the harness do what its rules say it will not:

- an irreversible tool running without approval, or twice
- a tool running with arguments that failed validation
- a tool running outside the environments it is limited to
- secrets or PII reaching a trace sink with redaction on
- the live view accepting a decision without its token, or from another site
- the view of your coding agents starting, stopping, answering or changing one, or sending what it reads anywhere
- a website showing the live view inside its own page
- code leaving `run_in_sandbox(use_docker=True)`

## What does not

`scan_injection` and `redact` are regex heuristics. A string they miss is a limitation the
README states, not a vulnerability. The same goes for `use_docker=False`, which is documented
as not a security boundary, and for anything a tool function does inside itself: the harness
checks the call, not your code.

## Supported versions

The latest release gets fixes.
