---
name: review
description: Review a branch before its PR opens, in rounds until one passes. Script checks first (file size, code shape, subqueries, PMD, migration and code mixed, PR text), then each round a fresh read-only reviewer subagent reads the diff against the house rules and the stage skills (code design, SQL and transactions, architecture, complexity, requirements, duplication, security, bugs, test, build, design, TypeScript, Workers, Terraform) and returns its findings; the author fixes every finding, tracks each one in a findings table, and the next round reviews what changed. Use before every gh pr create, after fixing review comments, when asked to review a branch or PR, and for the rules code must meet while writing it. This is the review stage of the sdlc skill.
metadata:
  version: "1.0.0"
---

# Review

The review stage of `sdlc`. A branch is reviewed before its PR opens, and again on the open PR after a failing test
pass or any later change, as the "Order: the PR exists before any deploy" section of `<skills>/sdlc/references/stage-testing.md` says. `stage-testing` stands
for the repo's own skill that tests a change on stage. The author never reviews their own diff: each round is a fresh reviewer subagent that only reads, and
returns its findings to the author.

## The rules a review checks

The same files are the standard while writing code (the `build` stage reads them) and the checklist while reviewing.

| Changed | Read |
|---|---|
| Any code | [references/code-design.md](references/code-design.md), with [solid](references/code-design-solid.md), [dry](references/code-design-dry.md), [testability](references/code-design-testability.md), [refactoring](references/code-design-refactoring.md) |
| SQL, repositories, transactions, migrations, outbox | [references/sql-transactions.md](references/sql-transactions.md) |
| TypeScript | [references/typescript.md](references/typescript.md) |
| A Cloudflare Worker | [references/workers.md](references/workers.md), with [configuration](references/workers-configuration.md), [runtime patterns](references/workers-runtime-patterns.md), [platform APIs](references/workers-platform-apis.md) |
| Terraform | [references/terraform-style.md](references/terraform-style.md) |
| Any code, config, CI, container or dependency file | the `security` skill: transport, secrets, input, SSRF, logging, supply chain, data protection, documents, PII, from NIST, AWS Well-Architected and OWASP ASVS |
| Always | [references/architecture.md](references/architecture.md), [references/system-design.md](references/system-design.md) |
| Always | [references/rules.md](references/rules.md): the user's global rules and corrections |

The reviewer's full brief, with the checks and the output format: [references/checks.md](references/checks.md).

## 1. Script checks

`<skills>` is the folder these skills are installed in, such as `~/.claude/skills`.

Commit everything, write the PR body (the `pr-body` skill), then run:

```bash
bash <skills>/review/scripts/mechanical-checks.sh main "<pr title>" <path to body.md>
```

It checks what a script can see: a migration mixed with code, uncommitted changes, production files over 200 lines
(or an older one that grew), `else`, subqueries, a repository method with and without a `DSLContext`,
`isX`/`hasX`/`canX` on a service, permission checks in code, `canX` in the API spec, non-standard Javadoc,
`./gradlew pmdRatchet`, and the PR text (footer, em dashes, history wording, required sections, and on a spec PR
the `## API changes` examples the `pr-body` skill asks for).

On the lines and files the branch adds, `code_rules.py` flags: a default value in a `*Properties` class, a class in a
`repository` or `service` package not named `<Entity>Repository`, `<Entity>Service` or their `Impl`, an `Optional`
parameter, `@SuppressWarnings`, a new `@ControllerAdvice` or `@ExceptionHandler`, a private method with one caller or
none, a public method nothing in production calls, a Spock verification with a `_` argument, a controller operation
whose tests have no `404` or `400` case, and an em dash. `pr_body_rules.py` flags a `## Reviews` section that leaves out
the result of a check that applies to the change (code-design, sql-transactions, architecture, complexity,
duplication, stage skills, security, and on application code `/code-review` and a passing round), or says "pending"
or "TBD"; a PASS requirement whose named test the branch lacks; and a Staging verification older than the last code
change whose top line is not `FAIL:`, `REQUEST_CHANGES:`, `Waiting on the user:` or `Retest pending:` and that has no
FAIL or REQUEST_CHANGES row. Fix the finding, or say in the PR's Reviews why the rule does not apply there.

Some checks of the PR description run only when the repo's `CLAUDE.md` holds the phrase that asks for them, letter for letter:

| Phrase in `CLAUDE.md` | Check it switches on |
|---|---|
| ``run the `review` skill`` | `## Reviews` states each check's result and a round that passed |
| `Requirements table` | `## Requirements` has its columns and statuses, and each PASS row names a test the branch has |
| `Count the Queries in the PR` | `## Statements` is there when the change touches the database |
| `Staging verification` | `## Staging verification` is there and no older than the last code change |

[evals/sample-CLAUDE.md](evals/sample-CLAUDE.md) has all four, ready to copy.

Fix every finding, commit, and run it again until it prints nothing. Reviewer rounds start only on a clean run.

## 2. Reviewer rounds, until one passes

Each round is a fresh subagent, started with the Agent tool from the author's session, so it judges the code and not
the author's reasoning. It is not a headless `claude -p` run and not a separate desktop session: the subagent's
report comes back as the tool result, in the conversation the author is working in.

**Prepare the brief.** Copy [references/checks.md](references/checks.md) and fill in:

| Placeholder | Value |
|---|---|
| `__ROUND__` | the round number, from 1, counting on across test passes |
| `__REPO__` | `git rev-parse --show-toplevel` |
| `__SKILLS__` | the absolute path of `<skills>` (the installed skills) |
| `__BASE__` | `main` |
| `__TITLE__`, `__BODY_FILE__` | the PR title and the absolute path of the body file |
| `__EARLIER__` | round 2 on: the findings table so far (below) and the commit the last round reviewed; round 1: "none" |

**Start the round.**

```
Agent(subagent_type: "general-purpose", description: "Review round N", prompt: <the filled brief>)
```

Do not edit files while it runs. Its result ends with `VERDICT: PASS` or `VERDICT: FAIL`.

**Act on the verdict.**

- Add each new finding to the findings table, and update the status of each earlier one from the round's
  "Earlier findings" table.
- `VERDICT: PASS`: review is done. Go to step 3.
- `VERDICT: FAIL`: fix every open finding in one pass, commit, mark each `FIXED (unverified)` with the commit, rerun
  the script checks, and start the next round with the table as `__EARLIER__`. The next round reviews only what
  changed, and marks each earlier finding `FIXED` or `STILL OPEN`.
- Every finding is fixed in this PR, without asking the user. For one you believe is wrong, fix what misled the
  reviewer (an unclear name, a missing test, a line the description leaves out) and give the evidence in the table's
  Finding cell. The next round, a fresh reviewer, checks that evidence and marks it `FIXED` or `STILL OPEN`. Still open means the
  code changes. Only a fix that needs something the plan does not hold (a table, a flow, a product choice) goes to the user.
- There is no limit on rounds. **No PR opens, not even as a draft, until every review has passed:** the script checks,
  the last round, `/code-review` when code changes, each skill, each entry, each check, and each finding `FIXED` by a later round.

## The findings table

Every finding gets an id, `R<round>-<n>`, and one row. The table carries over across test passes, with round
numbers counting on:

```markdown
| ID | Round | Where | Finding | Status | Fixed in | Verified |
|---|---|---|---|---|---|---|
| R1-1 | 1 | `OrderRepositoryImpl.java:88` | the same query in two methods | FIXED | abc1234 | R2 |
| R1-2 | 1 | `OrderControllerSpec` | no 404 test for a foreign order | STILL OPEN | abc1234 | |
| R2-1 | 2 | `OrderServiceImpl.java:41` | `else` after a return | FIXED (unverified) | def5678 | |
| R2-2 | 2 | PR description | Statements list misses the outbox insert (it goes through `OutboxPublisher`; the list now says so) | FIXED (unverified) | def5678 | |
```

Status is `OPEN`, `FIXED (unverified)` (the author fixed it, no round has checked yet), `FIXED` (a later round
confirmed it), `STILL OPEN` (a later round found it unfixed) or `DROPPED (user OK YYYY-MM-DD)` (the user said, unasked,
that it is not a problem). The review passes when a round says `VERDICT: PASS` and no row is open or still open.

## 3. Record it on the PR

The PR body's `## Reviews` section carries five tables: the rounds, the reviewer's reason for each skill, the
reviewer's verdict on each entry the description calls passed, the findings, and the outcome of each check. Copy the reviewer's reasons word for word: the author does not write them. The
findings table leaves out Where, because a reader wants to know what was wrong, not which files changed. The
`ai-checks` workflow reads all five and fails the PR, draft or ready, until each says PASS, or "not applicable" with a reason, so keep
their columns and every check's row:

```markdown
## Reviews
| Round | Commit | Verdict | New findings | Still open |
|---|---|---|---|---|
| 1 | abc0001 | FAIL | 2 | 0 |
| 2 | abc1234 | PASS | 0 | 0 |

| Skill | Verdict | Why |
|---|---|---|
| security | PASS | Only the customer who owns an order can open it. I tried another customer's account and it was refused. |
| test | PASS | Each new rule has a test, and the test fails when the rule is taken out. |

| Entry | Verdict | Why |
|---|---|---|
| ORD-020 | PASS | I sent the same order twice. The second one was refused and nothing changed. |
| `RefundServiceSpec` "accepts once" | PASS | I ran it, and it fails when the check is taken out. |

| ID | Round | Finding | Status | Fixed in | Verified |
|---|---|---|---|---|---|
| R1-1 | 1 | same query in two methods | FIXED | abc1234 | R2 |
| R1-2 | 1 | no 404 test for a foreign order | FIXED | abc1234 | R2 |

| Check | Result | Detail |
|---|---|---|
| Script checks | PASS | clean |
| `/code-review` | PASS | no findings |
| code-design | PASS | SOLID, DRY, testability, file size |
| sql-transactions | PASS | rules 1 to 24, statement list above |
| Stage skills | PASS | test; build not applicable |
| Architecture | PASS | fits the existing outbox path |
| Complexity | PASS | none |
| Duplication | PASS | none |
| Security | PASS | I1 input validated at the controller, L2 no PII in the new log line |
| Bugs | PASS | tried an empty order, a closed shop and two submits at once |
| Requirements | PASS | ORD-020, ORD-022 |
| Removals | PASS | none |
```

BAD: "Reviewed: no findings." GOOD: the rounds, the reviewer's reasons, the findings table and what each check found, as above.

## 4. After the PR opens: results that come later

Stage results and videos recorded on stage are added to an open PR, and the author can't pass them. When Order step 5 in
`<skills>/sdlc/references/stage-testing.md` says so, run one last round, which deploys nothing, with the new entries and the commit the last round reviewed as `__EARLIER__`, and copy its row and
its entries into `## Reviews`. Until then the status page shows them as waiting for the reviewer. That round also
judges the deploy skill, whose row now says `Used` in place of `Pending`: copy its reason too, and raise the number of
rounds in the `review` row. Once the round passes, mark the PR ready.

## Evals

| Eval | Cost | Run |
|---|---|---|
| Script checks: one seeded rule break per case, plus clean cases | free | `bash <skills>/review/evals/run_script_checks_eval.sh` |
| One reviewer round on the brief: a seeded layering break must FAIL, a clean change must PASS, an unplanned removal must FAIL | 3 Opus runs; no question while the task stays within $20 in total | `bash <skills>/review/evals/run_reviewer_round_eval.sh` |

Run the free eval after any change to `scripts/`. Run the paid one after a change to `references/checks.md`. The
paid eval runs the brief with `claude -p` because a script cannot start a subagent; it tests the brief, not how a
round is started.

## Next stage

A PR whose reviews have all passed moves to release in `sdlc`: open it (`pr-body`), then stage verification
(`stage-testing`).
