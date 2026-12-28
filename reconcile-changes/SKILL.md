---
name: reconcile-changes
description: Bring the docs in line with a finished change in one docs PR. Reads the `## Docs to reconcile` section of every PR the change merged, checks each entry against `main`, and updates the specs, ADRs, engineering docs and help articles together. Use when the user says "reconcile changes", "reconcile docs", "update the docs for this change", or when `after-merge` starts it because a change's last PR merged. Never during a production incident or a bug fix.
---

# Reconcile changes

Docs are not critical. During implementation nobody writes, opens or suggests a docs PR: each code PR records the
doc it makes stale in its own `## Docs to reconcile` section (see `pr-body`), and this skill turns those entries into
one docs PR when the change is finished.

## When it runs

- The user asks for it.
- `after-merge` starts it, without asking, when the merged PR was the last open PR of its change and its PRs list docs
  to reconcile.
- Never while an incident is open or a bug fix is in flight, and never started by a fix PR. A fix PR's doc drift is
  picked up here later, from its diff.

## 1. Collect

Find the change's merged PRs. An initiative's PRs name it or its requirement IDs:

```bash
gh pr list --repo <repo> --state merged --search "<initiative or IDs>" --limit 100 --json number,title,mergedAt,body
```

Without an initiative (a run of fixes), take every PR merged since the last docs PR:

```bash
LAST=$(gh pr list --repo <repo> --state merged --search "Reconcile docs in:title" --limit 1 --json mergedAt --jq '.[0].mergedAt // "1970-01-01"')
gh pr list --repo <repo> --state merged --search "merged:>$LAST" --limit 100 --json number,title,mergedAt,body
```

From each body, take the lines under `## Docs to reconcile`. A merged PR with no such section, a fix PR included,
gets its diff read (`gh pr diff <n>`) for a behaviour, field, endpoint, config or rule a doc describes.

## 2. Check each entry against `main`

`git fetch origin main` and read the named doc on `origin/main`. Drop an entry when:

- a later PR changed the same thing again: keep only the latest behaviour;
- the doc already says it;
- the code it names was removed.

What is left is the list to write. Each line: the doc, what it says now, what it must say, the PR it comes from.

## 3. Write one docs PR

- One branch from `origin/main`, title `Reconcile docs: <initiative or "fixes to <date>">`.
- Specs and ADRs: `requirements.md`, `decisions.md`, `dependencies.md` (the `PASS (spec follows: ...)` rows), and an
  ADR moved to `Superseded` when a decision changed, never deleted.
- Engineering docs with `synthesize-tech-docs`; help-center articles with `customer-docs`. `tech-writing-style` and
  `no-em-dashes` on every text.
- Docs state the current design as fact, with no history.
- No code, migration or OpenAPI contract (`specs/**/*.yaml`) in this PR. The contract is not docs: it stays its own
  PR in the change's stack, as `build` says.
- The body lists each reconciled PR with the doc lines it settled, and each dropped entry with its reason. Then
  `pr-body`, `review`, open the PR and report its link.

## Rules

- Never open a docs PR, or ask about one, while code PRs of the same change are still open; wait for the last merge.
- One docs PR per change, not one per code PR.
- Never suggest docs during an incident, a CI fix or a bug fix, not even as a follow-up.
