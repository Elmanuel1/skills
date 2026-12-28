
# Plan audit

A plan is finished when the code it touches is fully known, the code it will write is laid out, and that layout
already passes every check the review stage will run. Each step below records its result in the spec or plan, so the
next reader sees what was checked, not just that it was.

## 1. Inventory the current code

Audit all the code first, before designing anything, so the plan starts from every place the change touches.
Split the codebase by area (each module, the migrations, the OpenAPI spec, the web
app) and send several agents in parallel, one per area, each with the same brief: find
every place the change affects, with file and line, and the search patterns used. Merge their lists yourself; the
agents search, you own the result.

List everything the change touches on current `main`, by searching, not by memory:

- Endpoints (method, path, permission), service and model methods, repository queries, migrations, outbox events
  and handlers, schedulers and listeners, and the web app operations that call them.
- For each item: file and line, what it does today, and what the plan does with it (keep, change, remove).
- Record the search patterns and the count each returned.

## 2. Audit the inventory

Run a second, independent pass with different patterns (or a subagent that has not seen the first list) and
reconcile. Every hit of the second pass must already be in the inventory; add what is missing and record both
counts. An inventory without a reconciliation is not done.

## 3. Plan the code

Write the plan into the spec, per PR, in order:

- The PRs: spec, migrations and code are separate PRs; a feature's code is one PR, or a few split at a
  real boundary, never one per endpoint or layer. Stack them with `gh stack`; fewest PRs that each deploy on their own; performance changes in one PR.
- Split work bigger than 4 story points at those boundaries into tasks of at most 4, each one merged and deployed
  without changing what stage and prod do today. A table or column may land before the code that reads it. A new class
  lands with its production caller (`code-design.md`, "Nothing that no one uses").
  BAD: "Billing backend: gate, ledger, Stripe client and webhooks" as one task.
  GOOD: "Move the four payment-failure saves into one class (2 points, no behaviour change)", then "Add the
  refund ledger tables (3 points, nothing reads them yet)".
- For each PR: the files and classes it adds or changes (with the class's dependencies and expected size), the
  requirement IDs it implements, every SQL statement each operation issues (sql-transactions rule 1), the migration
  and backfill steps, the external dependencies it uses (each API, SDK, service, chart, CLI or platform feature),
  and the tests (unit and integration) that prove each requirement.
- What is removed: every capability a user or caller loses (a field, label, line of text, button, screen, endpoint,
  parameter, response field, enum value, event, job, notification, permission, flag, config key or documented
  step), each with the requirement or user decision behind it, and the ratchets that removal moves (PMD baseline,
  ArchUnit store, file sizes). A redesign, rewrite or move lists what the old code showed or did that the new code
  does not. Review fails a removal that no plan, requirement or PR text names (review `checks.md`, check 5).
- Only what changes. Check the implementation first and leave out every part the code already does; a plan or spec
  row that restates built behaviour is noise and hides the new work.
  BAD: a task "Checkout creates a Stripe session for an order" when `CheckoutService` already does.
  GOOD: "Checkout accepts any product on sale with a price" (the one thing that changes).

## 4. Audit the plan

Check the planned code, item by item, against each source. Name every source in the report with PASS, FAIL or
"not applicable, because …". A source left out of the report was not checked.

1. `~/.claude/CLAUDE.md` (your own global rules, when you have them) and the standing answers in [planning-questions](planning-questions.md).
2. The repo `CLAUDE.md`: every numbered rule, one by one, and "Pull Requests and Deploys".
3. The project memory: every standing rule, and the notes on what the change touches.
4. The skills that apply: this skill's `diagnose-before-patch.md` and `grill-me.md` (the dependency ledger); the
   repo's `review` skill (its `references/`: code-design, sql-transactions, architecture, system-design, and the
   reviewer checks in `checks.md`), `build` (migrations, dependencies) and `test`; `tech-writing-style`,
   `no-em-dashes`, `pr-body`, `stage-testing` (the repo's own stage test skill); `security` (every row its checklist applies to the planned
   connections, credentials, endpoints, uploads, dependencies, PII fields and data stores).
5. The review stage's script checks (`review/scripts/mechanical-checks.sh`) and the recurring findings in section 6.
6. Industry practice (`industry-practice.md`): the plan names the standard pattern with a source, follows it, and
   gives a reason for each departure. FAIL when the section is missing.
7. Dependency docs (`dependency-docs.md`): match every dependency the PRs in step 3 use against `dependencies.md`.
   FAIL when a dependency has no row citing its published documentation (URL and date read), when a checklist item
   (edge cases, failure modes, limits and quotas, scalability, retries and restarts) is neither covered nor marked
   not applicable with a reason, or when a row cites only memory, source code or our own spec.
8. The session transcripts ([transcript-audit](transcript-audit.md)): every transcript of the change, read in full
   (not the compaction summary), each user statement checked against the spec and plan. FAIL on any MISSING or
   WRONG item until it is written in, and when the report does not list the files read.
9. Reuse (`grill-me.md`, "Reuse audit"; [planning-questions](planning-questions.md)). Every new endpoint, resource, table, auth
   header, token or secret in the plan names the existing one it was compared with, in every OpenAPI file, and
   why extending it fails. FAIL when one has no such line, when the design issues any identity token other than
   the identity provider's, or when a user decision that adds a subsystem has no recorded smaller option and answer.

## 5. Clarify issues and conflicts

When an audit finds something the sources do not settle, or two sources disagree (a repo rule against a skill, a
memory against a decision, the plan against the review checks):

1. Look for a settled answer first: [planning-questions](planning-questions.md), the repo rules and memory, the
   ADRs and `decisions.md` files. If one settles it, apply it and cite it in one line.
2. Otherwise ask the user only what is theirs to decide: business rules, what users see, who may do what, money,
   and scope (a new table, column, migration, component or flow is scope). Ask one issue at a time: name both
   sides with their source (file and rule number), what each would mean for the plan, and a recommendation.
   An implementation detail, or a choice with only one workable answer, is not asked: decide it, record it as
   "Decided by Claude" with its reason, and list it in the end-of-day summary for the user to veto in one pass
   (`grill-me.md` rule 2a).

   BAD: "Should the worker put the parcel's tracking number on the event, or should the email handler read the
   shipments table?" when only the first is reasonable.
   GOOD: "Decided by Claude: the worker passes it (it already has the answer); listed for veto."
3. Record each answer and each "Decided by Claude" item in the spec's decisions. A standing answer the user
   gives goes in [planning-questions](planning-questions.md).

Never resolve a conflict silently, and never change behaviour the user did not approve: a behaviour change found
by the audit is a question, not a fix.

## 6. What review usually finds

From past PR reviews, by how often each source was cited. Check the plan
against every line before review does.

**PR text and docs (most common)**
- Docs and PR text state the current design as fact: no "reversed from", "supersedes", "corrects an earlier
  claim".
- The `## Requirements` table: one row per ID, where it is met (file:line), the proving test, PASS only when the
  code does exactly what the sentence says and a test passes. Code first, spec
  last: a detail the build changes is `PASS (spec follows: <new wording>)` and a `## Docs to reconcile` line;
  `reconcile-changes` updates the spec after the change's last PR merges.
- Every review skill named item by item with its result; a skill not named was not run.
- The PR description kept current after review changes; a stale body counts as unfinished.
- Stacked PRs created and linked with `gh stack`, never by hand-setting the base.
- No em dashes; every claim cites its source; terms defined on first use; docs open with a quickstart;
  cross-link instead of repeating (`tech-writing-style`, `no-em-dashes`).

**Scope**
- A change with no requirement behind it is removed or justified in one line.
- Nothing outside the task is modified, refactored, inlined or renamed.
- Existing behaviour keeps working; any behaviour change goes to the user first (`~/.claude/CLAUDE.md`).

**Code shape**
- DRY: grep for an existing implementation before writing one (`code-design`; the most cited code check).
- No comment that says what the code does; Javadoc only where the name is not enough, one sentence (the `review` skill's "Comment only when necessary").
- Each value computed into a named local, no calls nested inside arguments; a private method with one caller is
  inlined; no nested ifs, no else; one version of each repository method.
- No defensive fallback for a case validation rules out, no dead code, no code for hypothetical cases;
  a failure's log line names what failed, at the level that says who must act.
- At most 5 dependencies per class, files at most 200 lines and old files never grow.
- Time read once per operation and passed down; only mapper `apply*` methods mutate.
- No try-catch that adds nothing; error messages from constants; enums for fixed sets.

**Data**
- Repositories hold no business logic, in Java or SQL; one repository per aggregate.
- The statement list per operation is in the PR (sql-transactions rule 1).
- sql-transactions, most cited: rule 16 (online migrations), 1 (count the queries), 15 (outbox events and
  consumers), 3 (ownership in Java, soft deletes in SQL), 19 (locks only for a race that can happen), 18 (no
  subqueries), 2 (`tx` inside a transaction), 13 (short transactions, nothing external inside).
- A stored copy needs a measured need and one writer; otherwise derive it.
  A row's own status that lists filter, sort or page on is stored (`code-design.md`).
- Dependency versions only in `gradle/libs.versions.toml` (`gradle-deps`).

**Specs and design**
- EARS: each requirement names its system (the API, the web app, the Worker), uses "shall", fits one pattern.
- The spec folder has decisions, dependencies, requirements and `adr/`, with no `code-changes.md`; the requirements page has the pattern table, Systems, Terms, a
  Build order line and an Out of scope section.
- No `ASSUMED` row left in the dependency ledger (`grill-me`).
- New endpoints follow RFC 9110: nouns, `201` + `Location`, `PATCH` merge patch, `If-Match` only where
  collaboration can change what was read.
- Staging verification recorded on the PR before it is called ready.

Refresh this section when review findings shift: count the `Rule:` lines in the round reports under `<repo>/.claude/review/`.

## 7. Report

Fix every finding in the plan in one pass, then report in the plan or spec:

- The inventory totals from both passes and what the reconciliation added.
- Each source from step 4 with PASS, FAIL or not applicable, and what was changed for each FAIL.
- The transcript audit: files read, statements checked, and each MISSING or WRONG item with what was written.
- The questions asked under step 5 and their answers.
- Anything still open, named plainly.

## 8. Intention before each task

Building starts once the user agrees to the plan. Before each task from it, say what the task changes in plain words, why,
what done looks like and the risk, then start it. Wait only when the task has a high-stakes step (`sdlc`, "When to ask the
user"). Take the tasks one at a time.

BAD: starts the first cleanup task without saying what it changes.
GOOD: "Task 1 moves the four failure saves into one class so the refund change touches one place. Done: callers
compile and specs pass. Risk: five callers gain a dependency. Starting it now."
