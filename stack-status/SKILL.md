---
name: stack-status
description: Report the live state of the user's open PRs, grouped by feature. Use when the user asks "status", "where are we", "what's left", "what needs me", "what's open", or before any status report.
---

# Stack status

A status comes from live PR state, never from memory or earlier turns.

## 1. Read

```bash
gh pr list --repo <owner>/<repo> --author @me --state open \
  --json number,title,headRefName,baseRefName,isDraft,mergeStateStatus,reviewDecision,statusCheckRollup,url
gh pr list --repo <owner>/<repo> --author @me --state merged --limit 10 --json number,title,mergedAt,url
gh stack view 2>/dev/null
```

Add the web app's repo when frontend work is in play. CI is red when any `statusCheckRollup` entry
has `conclusion` FAILURE; a red check that is infra only (see the `ci-triage` skill) is rerun, not
reported as needing the user.

Then read each open PR's review state. The review stage records its rounds in the PR body's `## Reviews` section
("round 3 PASS"). Compare the commit the passing round reviewed with the PR's head:

```bash
gh pr view <n> --repo <repo> --json body,headRefOid,commits \
  --jq '{head: .headRefOid[0:9], reviews: (.body | capture("(?s)## Reviews(?<r>.*?)(\n## |$)").r)}'
```

A PR is **reviewed** only when its last round says PASS and no code commit landed after that round: a fix, a merge
that changed code, or a design change sent to its session. When the body doesn't name the reviewed commit, ask the
owning session or read its last report before calling it reviewed.

**Kick off a missing review before reporting.** For each open PR that is not reviewed on its current code and has
no review round running, send its owning session a message to run the `review` skill on the current head: a fresh
reviewer, every finding fixed in one pass, each round recorded in the PR's Reviews section with the commit it
reviewed. Don't do this for a PR under rework or waiting on a decision; its session reviews once the rework lands.
Report it under "In progress" as "review started". When this session owns the PR, run the review here instead.

A PR is **ready** only when all five hold: reviewed, CI green, `mergeStateStatus` CLEAN, no pending decision or
rework for it, and, when the change needs a stage test, step 3 of "A deploy comes after the PR opens" in `pr-body` is complete. A
test record that says "Not deployed yet." or starts with `FAIL:`, `REQUEST_CHANGES:`, `Waiting on the user:` or
`Retest pending:` is not complete. Anything less is not ready, whatever CI says.

## 2. Report

A status asked inside a session covers the PRs and branches that session owns (its worktree branch and the PRs opened
from it). Other sessions' PRs appear only when the user asks for all of them ("status of everything", "the whole stack").

BAD: "Status" answered with every open PR the user authored across all sessions.
GOOD: "Your own status" answered with the PR this session opened and what it still needs.


Group by feature, name each PR by what it does with its link after the name. Four buckets, empty ones left out:

```
Merged since last time: <feature>: <what> (link)
Ready to merge: <what> (link): reviewed (round N PASS), CI green, merges cleanly, tested on stage (or needs no test)
Needs you: <a decision or an answer a session waits on, in plain words>
In progress: <what>: <not reviewed / review round N running / reworking after review or a design change / waiting for a stage test>, <CI red/green/running>, <conflicts or waiting on the PR below it>
```

Every open PR line states its review state. Never put a PR under "Ready to merge" or say "merge it" before it is
reviewed on its current code.

BAD: "Monthly job: CI green, ready to merge" when its passing review predates a design change being built.
GOOD: "Monthly job: reworking for close-then-send, review reruns after; CI green on the old code."

An open PR whose base is not `main` and whose base PR has merged is a stale base: merging it lands nowhere on `main`.
Merge `origin/main` into it and retarget it to `main` before reporting (as `after-merge` step 2 does); if another session owns it, put it
under "Needs you" as "don't merge <what> yet: its base merged, <owner session> retargets it first".

One line per PR. No tables, no PR numbers on their own, no recap of how it got here.
