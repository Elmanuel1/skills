---
name: after-merge
description: Restack and report after the user merges a PR. Use when the user says "merged", "I merged", "it's in", or a PR this session owns shows as merged.
---

# After merge

When the user says a PR merged, do this without asking.

## 1. Confirm

`gh pr view <n> --json state,mergedAt,baseRefName,mergeCommit`. If it is not MERGED, say so in one line and stop.

Then check it reached `main`. A PR whose `baseRefName` is not `main` merged into the lower PR's branch, not into
`main`: GitHub retargets an upper PR only when its base branch is deleted on merge, so check the repo's
`delete_branch_on_merge` setting and whether it has `gh stack` stacking. Check with
`git fetch origin main && git merge-base --is-ancestor <mergeCommit.oid> origin/main`, or by looking for its files on
`origin/main`. If it is not on `main`, re-land it at once, without asking: a new branch from `origin/main` (named as
the repo's rules want, not the merged branch's name), cherry-pick the PR's own commits, a new PR to `main` with the
same text (the bot footer and "stacked on" lines removed), and stack this session's other layers on it. Tell the user
in one line which PR missed `main` and the new link.

## 2. Restack this session's stack only

On a repo without `gh stack` stacking, every open PR whose base is the merged branch must have
`origin/main` merged in and be retargeted (`gh pr edit <n> --base main`) in this same turn, before the user can merge it into
the stale base. Do it first, then report.

Update each layer by merging its lower branch in and a plain `git push`; never rebase and never force-push.
`gh stack sync` rebases and force-pushes, so it is not used. First check each layer is this session's: a layer
another session owns is not touched; send its owner a message saying what
merged and what its PR now needs.

On a merge conflict, run the `conflict-resolve` skill. Never push to `main`.

## 3. Check

- Each restacked PR: `gh pr view <n> --json state,mergeStateStatus,baseRefName`. CI reruns on its own; a red run goes to the `ci-triage` skill.
- A merged PR with a migration: remind the user of the Flyway step the PR's deploy notes name, in one line.

## 4. Report

Then run the `stack-status` skill and give its short report. Nothing else, with one exception: when the merged PR
was the last open PR of its change and that change's PRs list anything under `## Docs to reconcile`, say so in one line
and run `reconcile-changes` without asking. Never after a fix or incident PR, or while a PR of the change is open.
