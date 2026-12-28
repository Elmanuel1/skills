# What the repo's stage test skill must do

`stage-testing` stands for the repo's own skill that tests a change on stage. How to deploy, sign in and read the database differs in
every company, so write that part yourself. These parts are the same everywhere, and the other skills rely on them. "This skill" below is your stage test skill.

## Start: which PRs, and which need a test

- List the work's open PRs in every repo it touches, and say which gets which test.
- A new value for an encrypted secret, and a Terraform change that is not for billing, need no stage test. `ai-checks` does not ask for one.
  Every other backend change to production code, and every migration, is tested on stage.

## Order: the PR exists before any deploy

**No deploy until the PR is created.** This skill takes a PR number because the PR comes first:

1. Tests pass locally, and the repo's `review` skill has passed: script checks clean and a reviewer round says
   `VERDICT: PASS` (code design, SQL and transactions, architecture, complexity, requirements).
2. When a review round fails, fix **every** finding it lists in one pass, and every
   other place in the diff with the same pattern (a finding names one file; the next round flags its siblings), commit
   once, and run the next round. Fixes between rounds stay local: no push and no deploy until a round passes. Each
   fix changes the head commit, and a deploy per round costs ~15 minutes for nothing.
3. A round passes: push, open the PR as a draft if it is not open yet, with this skill's row `Pending` (`pr-body`), then deploy the
   PR branch to stage. A passing round on new code deploys
   without asking the user. With a backend and a web app PR, deploy once both have passed, backend first.
4. On the deployed sha, test every feature the change touches and run the regression pass. Record every case, failures included, in `## Staging verification`
   before fixing any. The section's top line names what is
   open: `FAIL:` and the failing case IDs, then
   `Waiting on the user:` and the cases put to the user, each on its own line.
5. Fix all the failures together, then pass steps 1 and 2 again (tests locally, then review rounds on local commits,
   numbered on from the last round with the findings table carried over, until one passes), then push and deploy
   again. Repeat from step 4 until a full test pass has no failure and no case waits on the user:
   each one has run, or the user approved it as `NOT EXERCISED`. Then change the row from `Pending` to `Used: <proof>` and each requirement that passed to `PASS`,
   and run one last round on them and the recorded results (`review`, section 4). It deploys nothing, because the tested commit is already deployed. Once it passes, mark
   the PR ready (`gh pr ready <n>`), and the work is done.
6. A later code change to the PR first turns it back into a draft (`gh pr ready <n> --undo`; the cloud call is in `pr-body`) with the row and each requirement to test again `Pending`,
   and starts the section with `Retest pending:` and what changed, so the script checks read the old sha as a record. Fixes for review comments go through steps 1 and 2, then push. A merge of
   `main` or of the layer below, and a CI fix, are pushed as `after-merge`, `conflict-resolve` and `ci-triage` say,
   then review rounds run on what changed. When a CI fix and review comments are open together, fix both, pass a
   round, and push once. Once a round passes, deploy and run step 4 again; the section is rewritten
   at the new sha.

The PR opens with `## Staging verification` saying "Not deployed yet." (a web app PR: the local production build's
screenshots, `pr-body`).
A fix found in testing never goes out alone: it waits for the other failures of that pass and a passing review.

## Record the verification on the PR (always, required)

A staging test that is not written on the PR did not happen. After every staging run, put the test
cases and how each was verified into the PR description, in one section named `## Staging verification`
(replace that section if it already exists; keep the rest of the body). Use this layout; the `test` skill's `status.py` reads the
columns by name:

```markdown
## Staging verification
- **Build:** stage @ `<sha>`, PR branch @ `<sha>`. Previous staging sha: `<sha>`.
- **Migrations:** each migration this PR needs, and the query that shows it applied.

| ID | Req | Scenario | Test case | How it was verified | Expected | Actual | Result | Approved by human |
|----|-----|----------|-----------|---------------------|----------|--------|--------|-------------------|
| S-1 | ORD-010 | <scenario IDs from test-scenarios.md; empty when none> | <what behaviour> | <the exact request, SQL query or log grep> | <expected> | <what came back> | PASS / FAIL / NOT EXERCISED: <reason> | <true / false, NOT EXERCISED rows only> |

**Put to the user:** each case that could not be run, what blocks it, what running it would cost or send and to whom, the recommendation, and the user's decision with its date.
**Test data:** what was created on stage and how it was cleaned up.
**Failures:** for each FAIL, the evidence and the follow-up.
```

- **The test is the deployed PR on stage, with real requests,** and the state read back from the database and logs. A local build or a green
  spec is not the test. If stage can't be used, report that; never substitute a local run.
- **Name the build:** the deployed sha, the previous staging sha, and each migration this PR needs with the query that shows it applied.
- **Stage cases come from the requirements:** every requirement in scope, and each clause of it, gets a case.
- **"How it was verified" is mandatory on every row** and is the exact command, request or query, never just "checked". Someone else must be able to repeat it.
- **PASS only when the actual output matched the expectation.**
- **A case that cannot be run goes to the user before it is recorded.** There is no `NOT TESTED` or
  `CANNOT_EXERCISE` result. Remove the blocker first and run it. When it still cannot run, stop and put it to the user: the case, what
  blocks it, and a recommendation. The user decides whether it runs. One not run is `NOT EXERCISED: <reason>`;
  `Approved by human` is `true` only from the user's own chat message, else `false`.
- **Verify state, not just status codes.** A 200 proves the endpoint answered. For behaviour that writes data, also query the database and read the row. Also grep the container logs for exceptions during the run.
- **Include the negative and edge cases the change is about** (duplicates, validation errors), not only the happy path.
- **Test what the web app sends, and what already exists.** A change to how data is identified or read (an id
  format, a field, a lookup) is verified with the exact value the web app puts in the request, and against rows written before the change.
- If any row is FAIL, start the section with `FAIL:` and the failing IDs (the top line rule in Order step 4), and do not describe the PR as verified.
