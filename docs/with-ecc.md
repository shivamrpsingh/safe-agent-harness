# See ECC's steps happen

[ECC](https://github.com/affaan-m/ECC) gives Claude Code a routine: plan, write a failing test, make it pass,
review, verify. This shows, from outside, which of those steps ran and how the checks came out. The two do not
touch each other: ECC guides the agent, and this only reads the session files that Claude Code writes.

> Written from ECC's commands and skills as published on 30 December 2026. It has not yet been tried on a
> machine with ECC installed.

## Set up

Install ECC the way its own README says. Then, in the same folder and a second terminal:

```bash
safe-agent-harness watch
```

## What to look for

| ECC step | In the live view | On the proof card |
|---|---|---|
| `/plan` | The agent stands at the library shelf and changes nothing. It waits for your yes | "No changed files were seen" |
| `tdd-workflow`: a test that fails first | A red lamp in the lab before the code changes | The number of runs of the test command |
| The same test passes | A green lamp and a tick on the file; an amber tick if only that test ran | "Only part of the tests passed" until the whole suite runs |
| `/code-review` | Reading, with no change. Any helper it starts is a second agent | |
| `verification-loop`: build, types, lint, tests | One lamp for each command | One line for each check |

ECC's verification step asks the agent to record which tests ran, failed or were skipped. The card is the same
question answered by what ran instead of by the agent. When the two differ, look at the task again.

## Put it in the pull request

```bash
safe-agent-harness proof
```

Paste the result under the agent's own summary. A reviewer then sees the claim and the evidence together.

## Good to know

- A test you delete because the plan says so also gives "Passed, but the tests were changed". It is a fact to
  look at, not an accusation.
- Checks that ran in an earlier prompt are on that prompt's card: `safe-agent-harness proof --back 1`.
