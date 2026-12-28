---
name: handoff
description: End this session's work cleanly and start the next PR in a fresh session from a short brief. Use when the user says "hand off", "new session", "start fresh", "this is getting long", or after a PR is opened and follow-up work remains.
---

# Handoff

Long sessions lose context at every compaction; that is where "I said" and "I don't get it" come from. One session
per PR: when the PR is open, the next piece starts fresh.

## After the third compaction

Write the brief of section 2 in the conversation, so the settled decisions survive, then carry on with the same PR in this
session. Do not stop, and do not ask whether to start a fresh one. The rest of this skill is for the next PR, or for when the user asks
for a new session.

BAD: "This session has compacted three times. Should I start a fresh session, or keep going here?"
GOOD: "Brief: finish the retry fix, tests left in `RetrySpec`, the cap stays at 5. Carrying on with the tests."

## 1. Close out what is here

- Commit and push this session's branch. Report the open PR's link, named by what it does.
- Anything unfinished in this branch: say it in one line. Do not start it.
- Docs are never the follow-up work: they wait in `## Docs to reconcile` for `reconcile-changes`.

## 2. Write the brief (under 15 lines)

```
Task: <one sentence, what done looks like>
Repo and base: <repo>, branch from <origin/main | the branch it stacks on>
Decided (do not reopen): <each settled decision, one line, with the user's own words when they gave a rule>
Files: <the files or area it touches>
Requirements: <IDs and the .specs path, or "none">
Open questions for the user: <or "none">
Done when: the PR is open with the pr-body sections, its link reported
```

Write decisions as facts, not history. Leave out everything the new session can read from the code or the specs.

## 3. Start it

Start the new session with `mcp__ccd_session__start_session` (`context: "fresh"`, the brief as its prompt, its own
worktree). In a plain terminal, give the user the brief to paste into `claude`.

A cloud session does not read `~/.claude`. Before starting one, the brief names the repo's `review` skill (the review
stage and its rules are committed under `<skills>/review/`, where `<skills>` is the repo's `.claude/skills`) and the pr-body sections.
BAD: a cloud brief ending "open the PR" with no review step, so the PR opens unreviewed.
GOOD: the same brief plus "PR text follows the pr-body skill; run the repo's review skill before `gh pr create`".

Then stop working on that task here. Answer the user in two lines: the PR link, and the new session's link.
