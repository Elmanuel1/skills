# The Dependency Ledger

The ledger is a table the skill maintains throughout the session. It is the
single most important artifact this skill produces, because it captures the
class of bug that surprises teams in production, assumed third-party behavior.

### Format

```
| # | Dependency | Assumed behavior we're relying on | Evidence | Status |
|---|------------|-----------------------------------|----------|--------|
| 1 | Supabase access token | Session valid for 1 hour, refresh token rotates | https://supabase.com/docs/guides/auth/sessions, quoted: "Access tokens are JWTs with a default expiry of 3600 seconds" | ✅ VERIFIED |
| 2 | Anthropic /v1/agents API | Available to all paid orgs in production | NONE, user accepted risk: "we'll discover at rollout" | 🟡 ACCEPTED-RISK |
| 3 | Internal user-svc /v2/profile | Returns 200 within 50ms p99 | NONE | ❌ ASSUMED, BLOCKS CLOSE |
```

### Status meanings

- **✅ VERIFIED**: Evidence cell points at a doc URL with a quoted snippet, a
  probe (curl / WebFetch / script) actually run during the session with the
  output captured, or both. Inferred-from-other-docs is not VERIFIED.
- **🟡 ACCEPTED-RISK**: User has knowingly accepted shipping on assumption.
  The Evidence cell records the concrete acknowledgment words verbatim. Two
  acceptable input modes:
  1. **User types the words.** Free-text via `AskUserQuestion`'s "Other"
     option. Most direct, useful when you want the user to put it in their
     own framing.
  2. **User click-confirms a prepared concrete sentence.** You draft a
     plain-language acknowledgment (no jargon, no shorthand, dated, named,
     each risk spelled out in user-visible terms), present it in the
     question body, not buried in option text, and the user picks
     "Confirm draft as-is." The prepared sentence becomes the Evidence
     cell verbatim. This is the common path because typing long
     acknowledgments is high friction; the audit trail stays intact
     because the click captured a fully-specified sentence the user read
     and accepted.
  Either way, the row appears in the final summary so the team can
  revisit it later.
- **❌ ASSUMED**: Default state for any newly-added row. Blocks the close.

**There are exactly three statuses. Do not invent intermediate statuses.**
Common drift patterns to refuse:

- ❌ "PLANNED", masquerades as resolution. "We'll build this later" is
  still ❌. A row about work this change itself builds is ✅ once it names the
  plan task that builds it and the test that proves it; don't ask the user
  who or when.
- ❌ "TBD", same pattern. Either it's evidence-backed (✅), an explicit
  accepted risk (🟡), or unresolved (❌).
- ❌ "PARTIAL" / "PARTIALLY VERIFIED", split the row into sub-rows
  (use the `Nx` numbering convention from "Forgotten sub-rows" below).
  Each sub-row is independently ✅ / 🟡 / ❌.

A row whose evidence cell would say "we'll figure it out during implementation"
is a row that should still be open. Close discipline depends on this.

### Per-row sub-interview

When a new dependency surfaces, run this mini-flow before returning to the
main design tree:

1. **Identify the assumed behaviors.** Don't ask "does this dependency work?"
   Ask the specific contract bits the design relies on. Examples:
   - **Behavior**: TTLs, rate limits, response shape, error semantics,
     idempotency, ordering guarantees, retry behavior, transaction semantics.
   - **Access / rollout**: Who can call this today? Is it gated by tier,
     region, beta flag, role, allowlist, paid plan? What's the path to roll
     out to all target users?
   - **Plan, limits and price**: which plan the account is on today (Free,
     Hobby, Paid), each cap that plan sets (requests a day, calls per
     request, rows written, metric series, log lines, runner minutes) and
     the price per unit past it. Multiply by the expected use (say 1,000
     active users) and write down the number of users at which the first
     cap is hit. Quote the vendor's limits page; never use remembered
     numbers.
   - **Platform mechanics**: how the change reaches stage and prod through
     this vendor: which identity a push or deploy must come from, which
     events start which workflows, what a migration tool can and cannot run
     inside its transaction, which revision or version a deploy pins.
   - **Failure mode**: What does the API return on 5xx, on timeout, on 429?
     What's the blast radius when this dep is fully down?
   - **Version**: What version are we coding against? Deprecation timeline?
2. **Pick a verification method** via `AskUserQuestion`:
   - A) **Cite**: paste a doc URL and quoted snippet. The skill should
     `WebFetch` the URL during the session to confirm the quote actually
     appears at that URL.
   - B) **Probe**: the skill proposes the exact curl / one-line script /
     WebFetch / Grep and runs it now. Output goes into Evidence.
   - C) **Accept risk**: user types the explicit acknowledgment. Status
     becomes 🟡, not ❌. Cell records the user's exact words and the date.
   - D) Other (describe).
3. **Update the ledger** before returning to the main tree.

### Worked examples (the kinds of misses to catch)

**Example 1, Session lifetime.**
Plan mentions "the user signs in, then they're in." Add a row for the auth
provider's session. Assumed behavior: "the session lasts until logout". Don't
accept it. Fetch the provider's docs and quote the actual access-token and
refresh-token lifetimes. The row resolves to VERIFIED with the URL and quote,
and the design now has to handle silent refresh, which becomes its own branch.

**Example 2, The plan the account is on.**
Plan moves a feature onto a managed platform. Add rows for the plan the
account is on today, each cap it sets (requests a day, writes, calls per
request) and the price past it. Multiply by the expected use and find the
number of users at which the first cap stops the feature. Do the same for
every other paid service the change leans on (metrics, logs, CI minutes).
Resolve with the numbers, an upgrade trigger, or ACCEPTED-RISK in the user's
words.

**Example 3, A guard in our own code.**
Plan adds a new kind of record that existing code already checks for. Add a
row for every existing check that reads that record type and trace each path
the change touches: a guard written for the old shape can refuse the new one.
Our own code is a dependency like any vendor's.

### Ledger heuristics, when to add a row

The Ledger covers every assumption, not just external surface area. Add a row
whenever the design references any of:

**External-surface assumptions** (the easy ones to spot):
- A vendor name (Stripe, Supabase, OpenAI, Anthropic, Slack, Twilio, etc.)
- A protocol/spec the team didn't author (OAuth, OIDC, SAML, WebRTC, gRPC)
- A managed infra component (RDS, Aurora, ElastiCache, S3, SQS, SNS,
  CloudFront, Lambda concurrency, IAM permissions)
- A library whose semantics matter to correctness (HTTP retry behavior, ORM
  lazy-loading, concurrency primitives, JSON parsers, date/time libs)
- An internal service owned by another team
- A feature flag, beta program, allowlist, paid tier, or region gate

**Linguistic tells** (assumptions hiding behind hand-waves):
- "The X just works that way", "X handles that for us", "we pass it through
  to X"
- "No new UI work required", "the existing X already handles this", "we just
  reuse Y", *internal-dependency* assumptions hiding scope creep. Grep the
  named component on the current branch.

**Design assumptions** (the harder, easier-to-miss class):
- A target user persona ("non-tech users will be comfortable with terminal")
- A scale or volume target ("we'll have ~50 users at 6 months")
- A latency or throughput target ("p99 < 200ms")
- A failure-mode assertion ("the org-wide cap will catch a runaway agent")
- A behavioral claim about a downstream system ("Sentinel can express this
  policy", "TF Cloud's run triggers fire fast enough")
- A claim about your own org's capabilities ("the platform team has Go
  expertise to write a custom TF provider")
- **An invariant** ("one X per Y", "a record has exactly one owner"). The row
  resolves only when it names the unique key, foreign key or check that
  enforces it, existing or added by this change.
- **What a field means** (whether we may generate an id, whether a value is
  a fixed set). Read real rows on stage or prod (read-only) before choosing a
  type or who fills it.
- **A stored value that can be derived** (a total, a count). Default to
  computing it on read; storing it needs a reason in `decisions.md`.
- **Who owns a row** (which account creates it, which account it belongs to
  after a transfer or a signup). Trace the insert, not the name.

If you're unsure whether something is an assumption worth a row, add it.
Removing a verified row is cheap; missing one is expensive.

### Reuse audit (run at opening, before the first design question)

Grep for what already does part of the job, on the current branch and in
shared modules and published packages: repositories and finders, validators,
HTTP clients, the outbox, locking and scheduling, idempotency, rate limiters,
caches, domain and email helpers, mappers, generated API clients (Java and
npm). List what you found in the opening message with paths. A design that
names a new class, table, module or endpoint must say which existing one it
looked at and why that one doesn't fit.

When the design describes behavior that would be more reliable, cheaper or
more observable on existing infrastructure than on the path it chose, add a
**missed-reuse row**:

```
| 15 | Workflow engine (existing) | PRD chose log-and-forget for order-update fan-out; existing infra would give retries + observability for free | Source: backend /temporal/ dir + build.gradle | ❌ MISSED-REUSE, design decision needed |
```

These are not dependency-assumption bugs (the team isn't depending on
something they assumed); they are scope-and-architecture misses. They still
gate close because the choice of "build new vs. reuse existing" is a
first-class design decision. Resolve by either: (a) PRD updates to use the
existing infra, (b) explicit decision documented in `decisions.md` for why
the new path is right despite the existing option, or (c) ACCEPTED-RISK with
typed words.

### Forgotten sub-rows

When a probe falsifies a row, it often opens new sub-rows (e.g. probing
"refresh-token never expires" surfaces a separate "max-lifetime time-box
setting" sub-row that the original PRD didn't mention). These sub-rows are
easy to lose because they weren't on the initial enumeration. Two rules
prevent this:

1. **Number every sub-row immediately.** When a probe surfaces a new
   contract bit, add it to the ledger as `Nx` (e.g. 2a, 2b, 2c) before
   asking the next question, even if its resolution will come later.
2. **At every status update, scan for `❌ ASSUMED` rows and name them.**
   Don't just say "ledger: 5 verified, 2 assumed", enumerate which two.
   This forces visibility on rows that have drifted out of focus.
