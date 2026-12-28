---
name: conflict-resolve
description: Merge a branch's updated base in and resolve the conflicts from both sides' intent. Use when a PR shows merge conflicts, `gh stack sync` or a rebase stops on a conflict, mergeStateStatus is DIRTY, or the user says "conflicts", "rebase", "fix the conflict".
---

# Conflict resolve

A conflict is two changes to the same lines. Keep both sides; tell the user only when two features conflict.

## 1. Check ownership first

- `gh pr view <n> --json state,headRefName,baseRefName,mergeStateStatus`. Only an OPEN PR on a branch this session
  owns. Another session's branch: message its owner with what changed on the base and which files conflict. Stop.
- Commit or set aside local work first. Never a bare `git stash`: the stash is shared with other worktrees.

## 2. Merge the moved base in

A pushed branch is never rebased and never force-pushed: a force-push rewrites the history other sessions and the
reviewer already read. Merge the base in and push plainly.

```bash
# BAD: rewrites the pushed history
git rebase origin/<base> && git push --force-with-lease
# GOOD: the branch only gains a commit
git fetch -q origin && git merge origin/<base> && git push
```

- In a stack: merge each layer's lower branch into it, bottom first.

## 3. Resolve each conflicted file

For every hunk, read what each side meant before editing:

```bash
git diff --name-only --diff-filter=U
git log --oneline -3 origin/<base> -- <file>      # what the base changed, and why
git log --oneline -3 ORIG_HEAD -- <file>          # what this branch changed, and why
```

- **Look at the scope of each side's work before deciding.** Read both PRs' titles and descriptions, not only the hunk:
  what is each one for?
- Both sides add different things (two methods, two imports, two rows), or their work is unrelated: keep both, without
  asking.
- The base renamed or moved code this branch edits: apply this branch's edit to the new name or place.
- The base deleted code this branch edits: check why it was deleted (its commit message). Usually this branch's
  edit is dropped or moved to the replacement.
- Generated or versioned files (jOOQ classes, `libs.versions.toml`, `CHANGELOG.md`, `gradle.properties`, Flyway
  version numbers): take the base's version, then re-apply this branch's bump on top; a Flyway file whose version the
  base already used gets the next free version.
- Both sides change the same behaviour for unrelated reasons: keep both changes, so the merged code does what each PR
  set out to do, and run both sides' tests. Do not ask.
- The two are conflicting features, so keeping both is impossible (one makes an order editable after payment, the
  other locks it): stop. Tell the user in two lines (what the base does, what this branch does) and one question.

BAD: "Both sides changed `sendInvoice`. Which one should I keep?" when one adds a log line and the other a retry.
GOOD: keep the log line and the retry, run both specs, push, and report what was kept.

Then `git add <file>` and `git commit` to finish the merge.

## 4. Verify and push

- Compile and run the tests of the touched modules (`./gradlew :<module>:test`) before pushing.
- A plain `git push`, after checking the PR is still open.
- Report in one line per PR: what was merged in, which files conflicted, what was kept.
