---
description: Check that an agent is ready for an environment (dev, staging, production) and list what blocks it. Use before a release or a deploy.
argument-hint: "<path to the agent code> [dev|staging|production]"
disallowed-tools: Edit Write NotebookEdit
---
What I typed after the command: "$ARGUMENTS"

If those quotes are empty, do not start. Show me the usage block below as it is, then ask me for the path of the agent code and the environment.

Usage: `/sarathi-deploy <path to the agent code> [dev|staging|production]`

Use it when an agent is about to go to staging or production. It changes nothing unless I ask.

Examples:
- `/sarathi-deploy agents/support_agent.py production`
- `/sarathi-deploy src/agents/ staging`

Otherwise, do this:

Use the sarathi skill, routes O1, O2, O3, O5, and P-all.

Check for deployment: $ARGUMENTS

If no environment is named, use production and say so in one line.

1. Find out which environment the code itself believes it is in: where `AGENT_ENV` is set
   (deploy config, container, CI), and whether `Harness(env=...)` is passed. Report a mismatch
   with what I asked for.
2. Run `safe-agent-harness audit <path> --env <environment>` and use its findings as evidence.
   In production the agent runs this same audit at start and refuses to run on a blocking finding.
3. Read what the audit cannot see: where credentials come from, which hosts each tool can
   reach and whether fetch tools call `check_url`, where traces and the failure log go, what
   state is kept in the process (rate limits, session memory, idempotency keys) and how many
   instances will run, and how the kill switch is flipped.
4. Report: ready or not ready, the blocking items first, each with file and line and the fix.
   Then the open items that are accepted risks, for me to confirm.

5. Check the data boundary: which address each model calls, the backup and the judge included, and
   whether `model_hosts=` holds it in code. Say which region or retention rule you assumed.
6. If it is ready, offer the handover page: `safe-agent-harness handoff <path> -o HANDOFF.md` writes
   what the configuration knows. Then ask me for each line still marked TO FILL. In CI,
   `safe-agent-harness handoff <path> --check` fails when the page and the agent no longer match.

Read `references/professional.md` sections 1.6, 5.5 and 6 of the sarathi skill for these two.
Follow `docs/production.md` if this repo has it.
