---
name: ci-triage
description: Find out why a CI run failed, rerun infra failures at once, and fix or report the rest. Use when CI is red, a check failed, a ci-monitor event reports a failure, or the user asks "why did CI fail", "why is it red", "fix CI".
---

# CI triage

Sort every failure into one of five kinds before doing anything. Two of them are yours to fix: code, and the PR's description.

## 1. Read the failure

```bash
gh run list --repo <repo> --branch <branch> --limit 3 --json databaseId,name,conclusion,headSha
gh run view <runId> --repo <repo> --json jobs \
  --jq '.jobs[] | select(.conclusion=="failure") | .name + " | " + ([.steps[] | select(.conclusion=="failure") | .name] | join(","))'
gh run view <runId> --repo <repo> --log-failed | grep -E -A6 "What went wrong|FAILED|ENOSPC|no space|payments|shutdown signal|Connection reset|timed out|Error:" | head -40
```

Check the run's `headSha` is the PR's current head. A failure on an older commit is already superseded.

## 2. Sort

| Kind | Signal in the log | Action |
|---|---|---|
| Infra | `ENOSPC` / `no space left on device`, `recent account payments have failed`, `Could not add file '*.jar' to ZIP`, `Connection reset` or a timeout while downloading, `Runner has received a shutdown signal` | `gh run rerun <runId> --repo <repo> --failed`, no question. A second `ENOSPC` after a rerun: free the runner's disk, then rerun. |
| Waits on another PR | `unresolved dependencies: com.example:<module>:<version>` for a version a lower PR publishes | Nothing to fix. Report "waits for <what the lower PR does> to merge and publish". Rerun after it does. |
| Code | Compile error, test failure, a ratchet (`pmdRatchet`, `fileSizeRatchet`, coverage floor), Spotless, schema validation, any stack trace from the code | Fix it on this session's branch (see 3). |
| Description | The `ai-checks` job is red | Fix what it names (see 4). Most fixes change only the description, with no push. |
| Not this PR | The same job fails on `main`'s latest run (`gh run list --repo <repo> --branch main --limit 1`) | Report it in one line; do not fix it on this branch. |

## 3. Fix a code failure

- Bring the branch up to date first: `git pull origin main` (a merge, no rebase), resolve any conflict, then fix. A
  failure often comes from a branch that is behind `main`, and a fix pushed on a stale base fails again.

  BAD: edit the failing spec on a branch 30 commits behind `main`, push, and wait for the same job to fail again.
  GOOD: `git pull origin main`, reproduce, fix, push once.
- Reproduce locally with the exact task (`./gradlew :module:test --tests '<Spec>'`, `./gradlew pmdRatchet`).
- Fix the cause, not the check: never raise a baseline, a coverage floor or a frozen rule to make it pass
  (the `design` skill's diagnose-before-patch step).
- Only on a branch this session owns, and only after `gh pr view <n> --json state` says OPEN. Another session's
  branch: message its owner with the failing task and the cause.
- Commit, push, and let CI rerun.

## 4. Fix a failed `ai-checks`

It checks the PR's description, not the code. Each problem is one error line that names the skill or check and says what is
missing. The status page, the PR link with `/artifacts` at the end, shows the same list.

```bash
gh run view <runId> --repo <repo> --log-failed | grep "##\[error\]"
```

| The error | Fix |
|---|---|
| A row, table, section, link or proof is missing | Add it with real proof (`pr-body`) |
| A requirement, journey, test or stage case did not pass or was not verified | Fix the cause, run it again, and record the real result. A failed stage case follows this order: fix every failure, pass a review round, then push and deploy. Never change the word to `PASS` without running it. One that cannot be run goes to the user |
| A finding is still open | Fix it, and let a new round verify it (`review`) |
| A plan has no numbered requirement or decision record | Add it to the plan's folder (`design`), and push |
| The last review round is not of the latest commit | Run a new review round on that commit (`review`), then add its row and tables |
| The reviewer has not said why it passes, or says anything but `PASS` | The reviewer decides. Fix the cause and run a new round. Never write or reword a verdict yourself |
| A skill is still pending | Do it, record the proof and pass a round on it (step 3 of "A deploy comes after the PR opens" in `pr-body`). Until then turn the PR back into a draft (`gh pr ready <n> --undo`; the cloud call is in `pr-body`) |
| Skipping this needs the user | Do the skipped step if you can. Otherwise ask the user, and add `(user OK YYYY-MM-DD)` only when they agree |
| Two kinds of change in one PR | Split it, or ask the user |
| Anything else | The error line says what it expects. Meet it with real proof, or report it to the user |
| The step "Test the check" failed | A code failure in the check itself (see 3) |

- Save the description with `gh pr edit <n> --body-file <file>`. That runs `ai-checks` again, so no push is needed.
- A push makes the last review round out of date. Fix every open failure in one push, then run a new round.
  When a failed stage case or a review comment is open too, fix them all together and pass a round before
  that one push.
- A draft fails like a ready PR. One that waits only for its stage test is red until that test is recorded: run the test, never reword the row.

BAD: `ai-checks` is red because CUS-2 is pending, so change the row to `PASS`.
GOOD: search for a symbol on stage, record the case, then change the row.

BAD: `ai-checks` says the last round is of an older commit, so change the commit in the table.
GOOD: run a new round on the latest commit, and copy in the reviewer's tables.

## 5. Report

One line per failure: what failed, which kind, what was done. Never add a docs suggestion.

```
Build on the order-files change: runner disk full, rerun started.
Build on the dual-write change: waits for the V3.2 migration to merge and publish jooq-classes 0.1.3.
```
