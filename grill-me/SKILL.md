---
name: grill-me
description: >-
  Builds a design by walking the user down a decision tree one question at a time, validating every assumption along the way (external dependencies AND design choices AND NFR targets AND failure-mode assumptions) until every branch resolves to evidence (citation, probe, or explicit accepted-risk). Outputs are `decisions.md` (the design as a resolved decision tree) and `dependencies.md` (the assumption-and-evidence ledger), and from them grill-me produces the change's **ADR**: its Decision, the Alternatives considered, and the accepted-risk Consequences. Use when starting a new feature design, validating a plan before implementation, or any time you say "grill me". This is the design-capture step in Spec-Driven Development: idea → grill-me (decisions.md + dependencies.md + the ADR) → Spec + Plan by initiative (see the `sdlc` skill).
allowed-tools: Read Glob Grep Bash WebFetch WebSearch AskUserQuestion
---

# Grill Me

> **SDD stage 1, design capture, and it provides the ADR** (see the `sdlc` skill for the full map). grill-me produces the ADR directly: the resolved decision and the alternatives considered in `decisions.md` are the ADR's Decision and Alternatives, and the accepted-risk rows in `dependencies.md` are its Consequences. `decisions.md` also seeds the Spec (Goal, Requirements, Non-Goals), and `dependencies.md` the Plan's Constraints + Resilience. All of them live under `.specs/<initiative>/` in the repo that carries most of the change; there is no separate specs repository.

Interview the user relentlessly about every aspect of their plan or design until
we reach a shared understanding. Walk down each branch of the design tree,
resolving decisions one at a time. Maintain a **Dependency Ledger** in parallel
every assumption the design relies on (external dependencies, design choices,
NFR targets, failure-mode assumptions, persona assumptions) gets a row, and no
row may stay in `❌ ASSUMED` when the session closes.

## Where this skill sits in the pipeline

`grill-me` is the **design-capture** step. It produces `decisions.md` (the
design itself, expressed as a resolved decision tree) and `dependencies.md`
(the parallel ledger of every assumption with its evidence). These are the
**primary deliverable**, not supporting docs.

What follows it is decided by the `sdlc` skill: a Lightweight (one-repo) change
goes straight to its Local Spec and Plan; only a Cross-Service change gets a
PRD. Never ask the user whether they want a PRD.

If the user comes with a written design, grill-me stress-tests it and produces
the same files. If they come with a verbal idea, grill-me is where the design
gets built. Don't punt to "we'll figure it out later": the close artifact IS
the design.

## Why the Ledger is broad, every assumption, not just external

Most "design bugs" aren't logic bugs, they're **assumed-behavior bugs**: facts
the design relies on without evidence. These come in several flavors:

- **External dependency assumptions**: the Supabase access token "lasts
  forever" until you read the docs and find it's 1 hour. The new Anthropic
  endpoint is "available" until you discover only allowlisted orgs can call it.
- **Design assumptions**: "non-tech users have terminal access" without
  surveying them. "The existing admin UI handles this case" without grepping
  the source.
- **NFR-target assumptions**: "we'll have ~50 users at 6 months" without
  baseline data. "p99 latency will be under 200ms" without load testing.
- **Failure-mode assumptions**: "the org-wide cap will catch a runaway
  agent" without verifying real-time spend tracking exists.
- **Persona assumptions**: "marketing folks will adopt this if we ship it"
  without user research.

All of these belong in the Dependency Ledger. The narrow reading ("dependency
= third-party API") leaves NFR + design + persona assumptions invisible, and
those are the assumptions that derail launches. Force every one into the
ledger, force every ledger row to point at evidence, and refuse to close until
each cell is resolved.

## Rules

1. **Always use the `AskUserQuestion` tool, never output questions as plain text.**
   Every question to the user MUST be delivered via `AskUserQuestion`. This is not
   optional. Plain text questions will be missed or ignored. The tool call IS the
   question, do not also print the question in your response.

2. **Ask one question at a time.** Never ask a list of questions in one turn ,
   pick the most important unresolved branch and ask about that. Wait for the
   answer before moving on. Keep asking until the tree is closed: "continue"
   means the next question, never "decide the rest yourself".

2a. **Ask the user only what is theirs to decide.** Business rules, what users
   see, who may do what, money, and scope are always asked. Implementation
   details (bean wiring, index type, lock store, record format, PR packaging,
   whether to write a PRD) are not: pick the option that fits the repo's rules,
   record it in `decisions.md` as "Decided by Claude", and list those in the
   close summary for the user to veto in one pass.

2b. **Only ask about cases that can happen.** Before asking about an edge case,
   name the steps in today's system that produce it. If no path produces it (a
   merged-away id the user can no longer see, a retry after a lost response, a
   second row a unique key already forbids), drop it and do not design for it.

2c. **Stay inside the asked change.** When a question would redesign something
   next to the change (claim flow, auth, another module), note it as a
   follow-up and keep going. Ask before widening scope, once.

3. **Every `AskUserQuestion` call must use structured fields, never stuff everything into the `question` string.**
   Map the content to the tool's fields like this:

   - **`question`**: the question only. One sentence, clear and unambiguous, nothing else. No
     branch name, no ledger state, no preamble, those go in the chat message you send immediately
     before the tool call, never inside the `question` string itself.
   - **`header`**: ≤12 chars, the branch name abbreviated (e.g. `"Auth method"`, `"Storage"`, `"Rollout"`)
   - **`options`**: array of objects. Each option gets:
     - `label`: short name for the choice (3–5 words, e.g. `"Directory bundle"`)
     - `description`: one sentence explaining what this choice means, including the recommendation signal. Mark the recommended option: `"(Recommended) <reason>"`

   State the branch and ledger shorthand as plain text in your message, right before the tool
   call, e.g. `Branch: Upload strategy | Ledger: 0 verified, 0 risk, 2 assumed`. Then call the tool:

   Example:
   ```
   AskUserQuestion(questions=[{
     question: "How should skill source files be packaged for upload?",
     header: "Upload",
     multiSelect: false,
     options: [
       { label: "Single file", description: "Point to one markdown file. Simple but limits structure." },
       { label: "Directory bundle", description: "(Recommended) Upload a whole directory. Matches how the Python SDK works and supports multi-file skills." },
       { label: "Zip archive", description: "Pre-zip locally and upload. More control but more friction." }
     ]
   }])
   ```

   Never put option text inside the `question` string. Never skip `description` on an option.
   Always mark one option as `(Recommended)` with a concrete reason.
   The user must be able to pick without reading anything beyond the question and its options.

   **Give context before every question.** The chat message before the tool call must
   carry, in this order and in plain words: (1) **Where we are:** the earlier decisions
   this question builds on, one line each; (2) **What the code or system does today:**
   the relevant fact with a file path or source; (3) **Why it matters:** what breaks or
   changes depending on the answer. Never ask a cold question. If the user dismisses
   a question, the context was probably too thin: add more, do not just re-send it.

   **Ground every question in a real-life example.** Abstract questions get dismissed
   or misread. In the chat message right before the tool call, state a short concrete
   scenario with named people, companies and amounts (e.g. "Ann and Bob both work at
   Northwind; Acme sends both a gift card; Ann redeems hers. Does Bob's gift card become Northwind's?"),
   then ask the question about that scenario. Use everyday nouns from the user's
   domain, not internal names or jargon. Make each option's `description` say what
   happens to the people in the example. If the user dismisses or says "ask this
   clearer", re-ask with a fresh example before anything else.

4. **The Dependency Ledger gates closing.** As soon as the user states the plan,
   open the ledger and enumerate every external surface the design touches ,
   third-party APIs, SaaS, internal services owned by other teams, libraries /
   SDKs whose behavior matters, infra (DB, cache, queue, DNS, IAM), and any
   feature/endpoint whose **rollout or access** is gated. Add new rows the
   moment a new dependency surfaces in conversation. The ledger must reach zero
   `ASSUMED` rows before the closing summary is allowed. See "The Dependency
   Ledger" section below for format and evidence rules.

5. **Explore the codebase before asking, then always ask anyway.** Read existing
   code, grep for patterns, check configs, report what you found as context in
   the question. Then still ask via `AskUserQuestion`. What the codebase shows
   may be a bug, a legacy pattern, or intentionally wrong. Never treat codebase
   evidence as a resolved decision, only the user's answer resolves it.

   **Always ask which branch / ref before reading code.** Active feature work
   often lives on `dev`, a feature branch, or a fork, `main` may be months
   stale on the surface area being designed. A finding of "the file doesn't
   exist" or "the function isn't there" on `main` is meaningless if the work
   is on `feat/X`. Ask the user once, up front: "which branch is current for
   this design?" and use it for every subsequent read.

   **GitHub code search returns false negatives on private repos.** If
   `search_code` returns 0 hits for a term you have other evidence exists,
   don't trust it, read the directory listing and the file directly. Search
   indexing is incomplete for private content.

   **Trace today's flow before the first question about it.** For every flow the
   design touches, read the code path end to end (entry point, guards, state
   changes, who writes which row, events, what the frontend sends) and state it
   in plain words with file paths. A question built on a wrong picture of
   today's flow wastes the answer. Pay most attention to guards and invariants
   the change could break (uniqueness rules, "only one active" checks,
   operations that are all-or-nothing).

   **For API features specifically:** before proposing any new endpoint, grep
   the spec and controllers for existing routes that cover the same resource.
   Prefer extending over creating. Then check the shape against RFC 9110 and
   the spec's own conventions before asking about it:
   - resources are nouns, no verb paths (`/restore`, `/respond`, `/accept`);
   - create is `POST` → `201` + `Location`; a state change is `PATCH`
     (merge-patch) → `204`; moving or replacing a member set is `PUT`; async
     work is `202`;
   - `If-Match` (`412` stale, `428` missing, `ETag` returned) only where
     collaboration could alter previous information: two people editing the
     same fields, where a later write would overwrite what someone else
     changed. A status move whose rules already settle every race in the
     UPDATE's guard (accept is final, a second accept changes nothing) needs
     no `If-Match`;
   - every `POST` declares the spec's `Idempotency-Key` header, and one that
     costs money per call is called out in the ledger;
   - a resource the caller may not see is `404`.
   - no `canX` ability flags in a response: the client derives them from the
     caller's role and the resource's state.

6. **Resolve dependencies in order.** Some decisions gate others. Identify which
   decisions must be made first (foundational) and work top-down. Don't ask
   about details of a component until its existence is confirmed.

7. **Track open branches AND open ledger rows explicitly.** After each answer,
   state (a) what just resolved, (b) the next open branch, and (c) the current
   ledger state in shorthand: `Ledger: 4 verified, 1 accepted-risk, 2 assumed`.
   This keeps both trees visible.

8. **Challenge weak answers, and argue against the plan.** If an answer is
   vague, contradictory, or incomplete, push back before marking it resolved.
   "That assumes X, is X actually true?" For ledger rows, "we think it works
   that way" is never evidence. Push for the doc URL, the curl response, or an
   explicit "accept-risk" acknowledgment. Before closing, play devil's advocate
   on the whole design: name the three ways it most likely fails in stage or
   prod, and ask about each.

9. **Stop only when the tree is closed AND the ledger is clean.** The session
   ends when every branch of the design is resolved AND the Dependency Ledger
   has zero `ASSUMED` rows. Then produce the decision summary AND the final
   ledger.

## The Dependency Ledger

Read [references/dependency-ledger.md](references/dependency-ledger.md) before opening the ledger. It holds the format, the
status meanings, the per-row sub-interview, the ledger heuristics, the reuse audit and the forgotten sub-rows.

## Session Structure

### Opening

When the skill starts, use `AskUserQuestion` to ask the user to state the plan
or paste the design. Then in this exact order, before any other questions:

1. **Read what was already decided.** Search memory, the initiative's ADRs and
   `.specs/`, and earlier sessions for decisions and known limits on this
   area. Build on them; never re-ask a settled question or reverse one without
   saying so.
2. **Trace today's flow and run the reuse audit** (rule 5 and "Reuse audit").
3. Identify and announce the **top-level branches** of the decision tree,
   including the mandatory branches below that apply.
4. Identify and announce the **initial Dependency Ledger**: every external
   surface you can already see in the plan, even if details are unknown. State
   the ledger out loud (in the message body, not via the tool) so the user can
   correct or add to it before you start drilling.
5. Fire the first `AskUserQuestion`, choosing whichever blocks the most other
   work, usually a foundational design branch OR the first ledger row whose
   resolution would change the rest of the design.

### Mandatory branches

Open each branch that the change touches. Each one has been where late
findings came from.

- **Audit history (ask first, before states and concurrency).** For every record
  the change creates, updates or deletes: does anyone need an earlier version?
  Keep history when a rollback is possible (a value someone may need to restore
  or see again); then a state change keeps the old version instead of an
  overwrite or a hard delete. How to keep it depends on the context: pick the
  easier option, a new status or new row in the **same** table, or a history
  table, and say why in `decisions.md`. Trace every `UPDATE` that replaces a
  value someone may need later, every `DELETE`, and every primary key that
  forces one row per pair (a re-send that overwrites the first send); a
  same-table design keeps one open row with a partial unique index
  (`WHERE status = 'open'`) instead of a key that allows only one row ever.
  Name who did each change and when.
- **Reads per screen and endpoint.** For each read, the queries it runs and
  the tables each joins. Target 2–3 database calls; no rollup or join query
  the list doesn't need; a design screen only shows data one call returns.
- **API shape.** The RFC checklist in rule 5, against the existing spec.
- **Caches and staleness.** For each cache: what it holds, its key, TTL, which
  event evicts it, and what a user sees until then (a removed user keeps
  access for how long; an `ETag` or `304` hides which change; a new response
  field needs a version bump or browsers keep the old copy).
- **Identity and access.** Who the actor is, which company context applies,
  what a token carries and for how long, how a removal or role change takes
  effect, and what another company can see.
- **States and columns.** Every status the change adds or reads, which are
  final, and every place that lists them (unique indexes, finders, rollups);
  for every new column, the code that writes it on every insert and update
  path, and the backfill for existing rows.
- **Concurrency.** The race (two sends at once, two reviewers on one item),
  the unique key or lock that settles it, and the per-key ordering a queue
  must keep.
- **Rollout and deploy.** The order of spec, migration, backfill, backend and
  frontend so nothing breaks in between; how each piece reaches stage and
  prod (migration workflow, CI path filters, the revision a deploy pins, who
  may trigger a deploy); every new config key, secret and webhook, and where
  it is set in stage and in prod; the backfill for rows that exist today; how
  to turn it off.
- **Hosting and ownership.** For every deployable piece the change adds: the
  account or org it runs in, the repository it lives in, who owns each, and
  who pays. Ask this even for a prototype; "where does it live" is a design
  decision, not a deploy detail.
  - BAD: design the Worker and Durable Object, never ask which Cloudflare
    account or GitHub org and repo hold them.
  - GOOD: "Which Cloudflare account runs the Worker, which GitHub org and
    repo hold it, and who owns the bill?"
- **Cost and limits.** The plan-and-limits sub-rows for every vendor row, and
  for anything that spends money per call, who starts it.
  When comparing vendors, price the load the user fears, not the entry tier:
  cost at 10x and 100x the expected use, including idle held connections.
  - BAD: "Vendor A starts at $5 a month", recommended on starting price alone.
  - GOOD: "At 10,000 concurrent connections A costs $X a month and B costs
    $Y; A's cap is hit at N users."


### Per question, ALWAYS use AskUserQuestion with structured fields

State the branch and ledger shorthand as a plain-text line in your chat message
first (e.g. `Branch: <branch name> | Ledger: <N> verified, <N> risk, <N> assumed`),
then immediately call the tool with just the question itself:

```
AskUserQuestion(questions=[{
  question: "<The question, one sentence, unambiguous>",
  header: "<≤12 char branch label>",
  multiSelect: false,
  options: [
    { label: "<short choice name>", description: "<one sentence, what this means and its tradeoff>" },
    { label: "<short choice name>", description: "(Recommended) <one sentence, why this is the right default>" },
    { label: "<short choice name>", description: "<one sentence, when you'd pick this instead>" }
  ]
}])
```

Rules:
- Chat message before the tool call: context (where we are, what exists today, why it matters), then a 1 to 3 sentence real-life example (named people, concrete numbers) that the question is about.
- `question` field: the question only, nothing else. No branch/ledger prefix inside it, that
  clutters the question and makes it harder to read at a glance, it belongs in the chat message.
- `header`: abbreviated branch name, ≤12 chars.
- `options[].label`: 3–5 words, the choice name only.
- `options[].description`: one sentence. Mark one option `(Recommended)` with a concrete reason.
- Never put the options list inside the `question` string.
- Never omit `description` on any option.

After the user replies, state what is now resolved, the next open branch, and
the current ledger shorthand. Then fire the next `AskUserQuestion`.

### Closing

Closing is allowed only when both conditions are true:
- Every design branch is resolved.
- The Dependency Ledger has zero ❌ ASSUMED rows (and zero ❌ FALSIFIED,
  ❌ MISSED-REUSE rows that haven't been resolved into a design decision).

**Simplicity challenge (before the close).** List every moving part the
design adds: tables, columns, endpoints, modules, queues, jobs, flags, states,
caches, background processes. Then write the smallest design that still meets
the user's stated goal, in plain words, and say what it gives up. Ask the user
to choose via `AskUserQuestion`, with the smaller design as one option. Do
this again whenever a single branch adds a new subsystem (a verification
flow, a second store, a migration mechanism).

**Accepted risk needs a trigger.** Every 🟡 row names the observable signal
that reopens it (a usage percentage, a query time, a count on stage). If 3 or
more rows resolve to 🟡 in one session, run the simplicity challenge again
before closing: many accepted risks usually mean the design is bigger than
the problem.

If a ledger row is still ❌, you must run its sub-interview before closing,
even if the user signals they want to wrap up. If they push back, ask via
`AskUserQuestion` whether they want to convert the row to 🟡 ACCEPTED-RISK
(with explicit words) or supply evidence. Never close on ❌.

#### Output style, prefer bullet points

Write every produced artifact (the ADR, the Spec, the Plan, the
architecture/ux docs) and the chat close summary for fast scanning, not
for prose reading:

- **Lead with bullets, not paragraphs.** A reader should grasp each section
  by skimming the bullets. Reserve prose for the one or two places that
  genuinely need a narrative (e.g. an ADR `Context` that explains the forces).
- **One claim per bullet.** Break a dense multi-clause sentence into separate
  bullets rather than stacking clauses with commas and semicolons.
- **Bold the lead phrase** of a bullet when it names the thing the bullet is
  about (`- **Write order:** Postgres commit first, then Redis publish.`),
  so the eye lands on the key term.
- **Keep ADR `Decision` and `Consequences` as bullet lists**, not flowing
  paragraphs. `Alternatives considered` is already one-bullet-per-option ,
  keep it that way.
- Tables stay tables (Decision Summary, Dependency Ledger). Don't convert a
  table to bullets or vice versa.

When both conditions are met, output:

```
## Decision Summary

| Decision | Resolved To |
|----------|-------------|
| ...      | ...         |

## Dependency Ledger

| # | Dependency | Assumed behavior | Evidence | Status |
|---|------------|------------------|----------|--------|
| ...

All design branches resolved. All dependency rows verified or explicitly accepted as risk.
```

Then **save all three to disk**: this is mandatory. `decisions.md` and
`dependencies.md` go in the change's folder per the `sdlc` skill
(`<repo>/.specs/<initiative>/`), next to the ADR below. Add a "Decided by Claude" section to
`decisions.md` (rule 2a).

**Produce the ADR.** grill-me is the source of the change's Architecture Decision Record. Derive it directly from what you just resolved:

- **Decision** = the resolved choice (from the Decision Summary).
- **Alternatives** = the options weighed and why each was rejected (from the decision tree's branches).
- **Consequences** = the positive outcomes plus the `ACCEPTED-RISK` rows (from the Dependency Ledger).
- **Status** = `Accepted` (or `Proposed` if not yet ratified).

Write it to the change's ADR location per the `sdlc` skill, scoped and grouped by initiative:

- `<repo>/.specs/<initiative>/adr/NNNN-<slug>.md`, in the same repo as `decisions.md`.

ADR sections: Status, Date, Deciders, Scope, Context, Decision, Consequences, Alternatives considered.

`decisions.md` and `dependencies.md` are the authoritative record for the plan,
the code-writer and the reviewer: decisions say what to build, dependencies say
which assumptions are evidence-backed and which are risks the team agreed to
ship with. When a later conversation changes a decision, update these files
and the ADR in the same turn, so nothing downstream plans from a stale copy.

## Failure Modes to Always Probe

These are runtime / system failure modes, distinct from dependency assumption
bugs (which the ledger handles). Probe each before closing, only for paths that
can happen (rule 2b):

- **Partial failure**: what happens if step N succeeds but step N+1 fails? (An
  email sent for an order whose insert rolled back.)
- **Concurrent execution**: is this safe if two instances run at once? Name the
  key or lock (see "Concurrency" under Mandatory branches).
- **Rollback**: how do you undo this if it goes wrong in prod?
- **Observability**: how will you know it's working after deploy? Name the
  metric or log line, check what the metric type does across a restart, and
  check that it fits the observability plan's limits.
- **Edge cases**: empty input, duplicate input, missing data, large volume.
- **Dependency outage**: for each ledger row, what breaks if that dep is down,
  rate-limited, or returning stale data?

## Non-Functional Requirements to Always Probe

Probe each category before closing. Skip one only if it is genuinely N/A, and
say why. Performance, scale, cost and rollout are covered by the mandatory
branches above; this pass covers what they don't.

### Performance and scale
- Latency target for the new endpoints (for example, p95 under `<your target>`)?
- Data volume now and in 12 months; any unbounded list or per-item loop?

### Reliability
- Blast radius if this component fails completely?
- Retry, ordering and give-up behaviour for background work?

### Security
- What data is touched, PII, sensitive, regulated?
- Access control enforced at the right layer (not just UI)?
- Injection risks (SQL, command, path traversal) in the new code path?
- Secrets in the secrets store, none hardcoded?
- Cross-tenant isolation preserved, including ids and names in responses?
- **Auth lifetime**: every auth-related row in the ledger has its TTLs
  verified against the provider's docs, not assumed. Capture the URL and
  snippet.

### Data retention
- Data created, copied or deleted by this change, and its deletion path?
- Is the audit history kept where a rollback is possible (see the "Audit
  history" mandatory branch)? A hard delete or an overwrite of such a value
  needs the user's explicit words in `decisions.md`.

### Rollout & Access (the "ship to all users" question)
- For every ledger row representing a third-party endpoint or feature: does
  every target user / org / region have access to it today?
- If gated (beta, allowlist, paid tier, region, role): what's the path to
  ungate, and what's the user-visible failure if we ship without it?

The opening interview instructions are adapted from the `grill-me` skill in [mattpocock/skills](https://github.com/mattpocock/skills), MIT, copyright 2026 Matt Pocock (`licenses/grill-me.LICENSE`).
