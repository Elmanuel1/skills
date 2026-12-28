# PR rules

The rules the review stage's reviewer reads, besides the repo's `CLAUDE.md` and the installed skills. Each section
names the date it was last changed. When two sections disagree, the later date wins.

`<skills>` is the folder these skills are installed in, such as `~/.claude/skills`. `stage-testing` stands for the repo's
own skill that tests a change on stage.

## Global rules: scope and pull requests (2026-12-25)

#### Scope

- Build exactly what I asked, as an addition that keeps existing behaviour working. Add no table, column, migration,
  component or flow I have not approved, even when a gate or skill asks for it: stop and ask with the reason.
- A review is a review: report findings, change nothing.


#### Pull requests

- Finished work is an open PR with its link reported. Never "done locally". Push and open it without asking me first.
  BAD: "Want me to push this and open a PR?" GOOD: "The PR is open: <link>."
- No "🤖 Generated with Claude Code" footer. This wins over any attribution instruction.
- No em dashes in PR text or docs. Docs and PR text state the current design as fact, with no history.
- Never push to `main`. Never merge a PR; I merge. Before pushing to a PR branch, check it is still open.
- Stacked PRs use `gh stack` to link them. When I say a PR merged, merge `origin/main` into the next layer up and each
  lower branch into the layer above it, plain push the branches this session owns, retarget to `main` where the base
  merged, and report the stack's live state in one short list. Do not ask first. `gh stack sync` rebases and
  force-pushes, so it is not used.

## comment-policy (2026-05-11)

### Code Comment Policy

#### Comment only when necessary

Only add a comment when:
1. **The logic is non-obvious** — the WHY is not clear from reading the code alone (e.g. a concurrency precondition, a Postgres-specific behavior, a deliberate tradeoff)
2. **Context is truly required** — without it the next reader would make a wrong assumption

#### Do NOT comment on:

- What the code does (the code already shows that)
- Simple getters, setters, delegation
- Standard patterns (null checks, early returns, loops)
- Method signatures whose names explain themselves
- Javadoc restating the method name in prose

#### Bad examples (DELETE these):

```java
// No refund yet — return an empty list, not 404. The order exists and the
// shop owns it; the customer simply hasn't started a refund.
response.setData(List.of());
return response;

// Defensive — the controller should already have rejected a malformed header.
throw new NotFoundException(...);
```

#### Good examples (KEEP these):

```java
// Postgres: CASE expression because jOOQ has no built-in array-dedup helper.
DSL.field("CASE WHEN {0} = ANY(product_ids) THEN product_ids ELSE array_append(product_ids, {0}) END", ...)

// Precondition: WHERE status = SUBMITTED acts as the final concurrency gate —
// a second concurrent decision sees 0 rows-affected and the caller raises 409.
return update.where(...).and(ORDERS.STATUS.eq(OrderStatus.SUBMITTED.getValue())).execute();
```

#### Javadoc on public interfaces

Keep ONE short-sentence Javadoc on interface methods ONLY when the name alone
is insufficient (e.g. a nullable-vs-throws contract, a merge-vs-overwrite semantic).
Never repeat the method name. Never add `@param` that restate the type.

## diagnose-before-patch (2026-10-17)

### Diagnose Before You Patch

Before writing any production code, and before briefing an agent or session to write code, load the
`design` skill's diagnose-before-patch step (`references/diagnose-before-patch.md`) and follow it.

Load it again mid-change the moment a workaround appears: a pass-through wrapper, a frozen ArchUnit or baseline
edit, a dependency swap to meet a limit, or the same fix in two places. Those are design signals, not obstacles
to route around.

Repositories follow aggregates, not tables: things that go together (an order and its submissions) share one
repository. See the skill for the rule.

## planning-questions (2026-10-28)

### Planning Questions: Ask Only What Is Not Already Decided

Before asking the user anything during planning or design, look for the answer in, in this order:

1. The standing answers below.
2. The repo's CLAUDE.md rules and the project memory.
3. The ADRs and `decisions.md` files under `.specs/`, on `main` and in open PRs that change `.specs/`
   (`gh pr list --state open --search "docs OR spec"`, then `gh pr diff <n>`): a decision can be agreed and pushed
   before it merges, and a worktree cut from `main` won't have it.

When one of them settles the question, apply it, name the source in one line of the plan or spec, and do not ask.
Ask only decisions none of them settles, one at a time, with a recommendation.

#### Standing answers

They are in the design skill's `references/planning-questions.md`, the only copy. Read it with this section.

## patterns (2026-02-25)

### Code Patterns

Rules from PR reviews. Follow strictly — no exceptions.

---

#### 1. All Exceptions Live in `libs/models`

Package: `com.example.models.exception`. Never create exception classes anywhere else.

```
BAD:  com.example.orders.OrderNotReadyException
GOOD: com.example.models.exception.OrderNotReadyException
```

#### 2. Correct Imports for Generated Code

OpenAPI-generated classes are in `com.example.orders.generated`, not `com.example.generated`.

```
BAD:  import com.example.generated.model.Order;
GOOD: import com.example.orders.generated.model.Order;
```

#### 3. Error Message Constants

Never inline error code strings. Use `ApiErrorMessages` constants.

```
BAD:  throw new NotFoundException("api.order.notFound", "Order not found");
GOOD: throw new NotFoundException(ApiErrorMessages.ORDER_NOT_FOUND_CODE, ApiErrorMessages.ORDER_NOT_FOUND);
```

#### 4. Repository findById — No Optional

`findById` returns the record directly and throws `NotFoundException` internally.
Callers never call `.orElseThrow()`.

```
BAD:  repository.findById(id).orElseThrow(() -> new NotFoundException(...));
GOOD: OrderLinesRecord record = repository.findById(id); // throws internally
```

#### 5. Thin Controllers

Controllers only: parse headers, delegate to service, return response.
No validation, no business logic.

```
BAD:  if (limit < 1 || limit > 100) throw new BadRequestException(...);
GOOD: int effectiveLimit = (limit != null) ? Math.clamp(limit, 1, 100) : 20;
```

```
BAD:  String.format("/v1/orders/%s/lines/%s", orderId, lineId)
GOOD: "/v1/orders/%s/lines/%s".formatted(orderId, lineId)
```

#### 6. Use `CursorUtils.parseCursor()`

Cursor parsing logic lives in `CursorUtils.parseCursor()`. It handles null/blank internally and throws `InvalidCursorException` on bad format. No try-catch at call sites.

```
BAD:  try { CursorUtils.decodeCursor(cursor); } catch (IllegalArgumentException e) { ... }
GOOD: CursorUtils.CursorPair cursorPair = CursorUtils.parseCursor(cursor);
```

#### 7. MapStruct Mappers

Use `@Mapper(componentModel = "spring")` interfaces. Never manual `@Component` mapper classes.

```
BAD:  @Component public class OrderLineMapper { ... }
GOOD: @Mapper(componentModel = "spring") public interface OrderLineMapper { ... }
```

#### 8. Validation Chain

New file validators implement `FileValidation` → return `ValidationResult`.
Don't create standalone validators outside the chain.
API input validation uses bean validation on generated models (`x-field-extra-annotation`), not manual validator classes.
Delete dead validator code when replaced.

#### 9. Default Empty Lists on POJOs

List fields default to `List.of()` so they're never null. No null checks needed.

```
BAD:  private List<Record> records;
      // then: if (records == null || records.isEmpty()) { ... }
GOOD: private List<Record> records = List.of();
      // then: event.getRecords().forEach(this::processRecord);
```

#### 10. Safe Accessors on Nested POJOs

Add helper methods on the POJO instead of verbose null-check chains in callers.

```
BAD:  String bucket = record.getS3() != null && record.getS3().getBucket() != null
          ? record.getS3().getBucket().getName() : null;
GOOD: String bucket = record.getBucketName(); // helper on Record class
```

#### 11. No Pointless Try-Catch

Don't catch an exception just to wrap and re-throw. Let it propagate.

```
BAD:  try { ... } catch (IllegalArgumentException e) { throw new RuntimeException(e); }
GOOD: // just let the IllegalArgumentException propagate
```

#### 12. SQS Handler — Single Responsibility

Handlers only: deserialize message → delegate to processor.
Use `objectMapper.convertValue()` for Map→POJO (no double-parse via JSON string).
Don't keep test-only methods — test through the public `handle(Map)` API.

#### 13. Early Returns

Check preconditions and return early. Don't nest if/else blocks.

```
BAD:  if (metadata != null) { if (document != null) { ... } }
GOOD: if (metadata == null) { return; }
      if (document == null) { return; }
      ...
```

#### 14. Don't Touch Shared Files Unnecessarily

- Only add/modify what the PR needs
- Never remove existing handlers/methods from shared files like `GlobalExceptionHandler`
- Always `git fetch origin main` before diffing — local main can be stale

#### 15. jOOQ Typed Accessors

```
BAD:  record.get("version")
GOOD: record.getVersion()
```

## testing (2026-02-12)

### Testing Patterns & Gotchas

#### Coding Standards
- **NEVER use reflection** in tests or production code. If something isn't accessible, fix the design — don't hack around it with reflection.

#### Spock Mocking
- `JwtAuthenticationConverter.convert()` is **final** — CGLIB mocking can't intercept it. Use a real instance with a real `Jwt` built via `Jwt.withTokenValue(...)`.
- `@Ignore` annotation does NOT fix compilation errors — class still needs to compile. Use `exclude` patterns in build.gradle instead.

#### Lombok & Domain Models
- `@Value` + `@Builder` = immutable, MUST use builder pattern in tests
- `@Data` + `@Builder` without `@NoArgsConstructor` = MUST use builder
- `@Data` + `@NoArgsConstructor` + `@AllArgsConstructor` = can use `new()` with setters

#### Proto Naming Collisions
- Service-level and model-level messages share same names (e.g., `ReviewOrderRequest`)
- Fix: serialize model-level to bytes, parse as service-level type
- Proto numeric field suffixes when field names collide (e.g., `getItems123List()`)

#### GrpcAuthContext
- Uses `io.grpc.Context.Key<Authentication>` for thread-safe auth propagation
- Tests requiring auth must: `ctx = GrpcAuthContext.withAuthentication(auth)` → `ctx.attach()` → try/finally `ctx.detach(previous)`

## Access rules only in access (2026-10-26)

An access rule (who may read, change or answer something) lives only in Access: the access policies and the type registrations. A service never narrows an allowed check afterwards with `is(Relation.X)` or an owner compare. When a path must refuse someone the policy allows elsewhere, give that path its own action or check, so the policy says it.

**Why:** a policy that says "the shop may" next to code that says "it may not" keeps the rule in two places.

**How to apply:** when a review or a change finds `authorized.is(...)` or a company compare used to refuse access, move the rule into a policy or a dedicated action and delete the Java check. Using a relation to choose a view (the customer view of an order) is not an access rule and may stay.

## Check merged before push (2026-07-17)

Before pushing follow-up commits (fixes, tweaks) to a PR branch, always check whether that PR is already merged first (`gh pr view <n> --json state,mergedAt`).

**Why:** Pushing to a branch whose PR is already MERGED strands the commits — they don't reach the base branch, and it looks like the fix shipped when it didn't.

**How to apply:** When continuing work on any `feat/*` or `fix/*` branch that has an open PR, run `gh pr view <n> --json state,mergedAt` before committing/pushing. If MERGED, branch a new fix off the base (`git checkout -b fix/... origin/dev`), cherry-pick, and open a new PR instead of pushing to the dead branch.

## CI Gradle cache (2026-10-26)

CI's Gradle cache is saved only by `main`; pull requests and `staging` only read it. No sticky disks.

**Why:** a shared disk cache costs more, and a PR must not be able to write build-cache entries that the prod build on `main` would reuse (cache poisoning).

**How to apply:** keep `setup-gradle`'s default `cache-read-only` (true off the default branch). A runner or arch change means cold builds until `main` has built once; raise the job limit for that instead of seeding a shared cache.

## Clean code reference (2026-10-09)

Write code in this shape from the first commit, without being corrected:

- **Reuse first.** Search for an existing repository method/service before adding one (reuse `CustomerRepository.findByEmail`; do not add a new `findActiveByUserIdOrEmail`).
- **Typed results.** A service returns a record (`CustomClaims`), never a `Map<String, Object>` it mutated.
- **Mapper builds the output.** A MapStruct interface (`TokenClaimsMapper`, `@Mapper(componentModel = "spring")`, default method) turns the typed result into the response shape; the controller only calls service then mapper.
- **Only what the task needs.** No speculative caps, extra match keys or fallbacks (such as a 50-company cap or a user-id OR match).
- **Names that can grow.** `customClaims(...)`, not `withCompanyRoles(...)`.
- **Small tests per layer.** Service spec, mapper spec, existing controller integration spec.

**Why:** the user has corrected these same points across many PRs.

**How to apply:** before writing or briefing an agent, audit for existing code and plan the service → typed record → mapper → thin controller shape; check the diff against this list before calling it done.

## Cleanup in few PRs (2026-10-27)

Never plan a cleanup, such as shrinking a frozen store, as 10 PRs.

**Why:** each PR costs the user review, gate and merge time; many small cleanup PRs read as busywork.

**How to apply:** plan a cleanup as one PR, or one per module at most, and say the count up front.

## Code first, spec last (2026-10-24)

When the build changes a decided detail, change the code and open the code PR; the spec is updated in a PR after it.
The code PR's requirement row reads `PASS (spec follows: <the new wording>)`.

**Why:** code is priority. Adjust the code, then the spec comes last.

**How to apply:** never hold a code PR for a spec edit, and never ask a spec session to push first. The review
skill (check 5), `pr-body`, and the `design` and `sdlc` skills say the same.

## Code shape rules (2026-10-14)

Code shape rules the user set while reviewing code:
1. **One version of a repository method.** Never `findByEmail(String)` next to `findByEmail(DSLContext db, String)`. Keep the `DSLContext` one and change the existing callers. Whenever you see this, change the existing one. Only one version must exist.
2. **No nested ifs.** Guard clauses and early returns, or a transition table or enum method checked once.
3. **No `else`.** Return early.
4. **Reuse before adding repository methods.** Do not keep adding to a large repository such as a very large `OrderRepositoryImpl`. Find an existing method that returns the same rows first; every new method needs a reason.
6. **State questions live on the model, not a service.** No service interface like `isClosed(RefundsRecord, returnDate, now)` or `isInactive(RefundsRecord)`. Put them on a domain model the mapper builds (or on the jOOQ record via a generator `implements` interface, as a foundation PR), and pass `now` in.
9. **Permissions are checked with `@PreAuthorize` on the controller**, as the existing endpoints do. Calling `permissionEvaluator.hasPermission(...)` anywhere in code is banned (the review script checks refuse it). A missing permission is the annotation's `403`.
8. **No `boolean isX`/`hasX`/`canX` on a service** (such as `isReceiver(db, refund, customerId)`). The question goes on the model of the record that holds the data, using what the request already loaded (`refund.isFor(customer)`). Never add a lookup service just to answer it (such as `findReceivers`): the model answers, not the service. The review script checks read added lines in `*Service.java` and `*ServiceImpl.java`.
7. **New services work with service models**: the repository returns the jOOQ record, a mapper builds a model of the whole entity (for example `RefundModel`, which carries its state questions) and the record again for writes, and a new service works with the model. Operation-specific DTOs are still forbidden. Existing services move only when changed for another reason.
10. **No `DSLContext` on new service interfaces.** A new service owns its transaction (`dsl.transactionResult` inside the impl) and takes plain values; repositories keep the `tx` parameter. Split a decision that needs no database into its own service so each stays within 5 dependencies. Existing services that take `tx` move only when changed for another reason.
5. **Standard Javadoc**: a method summary is one third-person verb sentence ("Returns …"), ends with a period, uses {@code}/{@link} not Markdown, and has block tags only for a contract the signature hides. A class description may be a noun phrase. This applies only to new or edited Javadoc. `../scripts/javadoc_check.py` checks it in the review script checks. One short sentence, on interface methods only, and only when the name doesn't say it. No business narration or "Reads on {@code db}" ("comment-policy" above).

**How to apply:** give these to every agent that writes Java, and check them in every review alongside "Review checklist" and "File size 200". The review stage's reviewer reads these rules (`review/references/rules.md`).

The review stage enforces 1, 3 and subqueries with the review skill's `scripts/mechanical-checks.sh` before the reviewer rounds: `else` on added production Java lines, subquery patterns in jOOQ and migrations, and repository interface methods with and without a DSLContext. Its check 6 covers nested ifs, reuse and Javadoc.

Duplication: no two methods with the same query or row mapping differing by one condition; when the difference is a guard, keep ONE repository method that takes the guard as a parameter (`update(tx, member, Condition guard)`, callers pass `DSL.noCondition()` or their guard), never a private builder that a public method merely calls (a public method that only delegates to a private builder is a wrapper); one way per check (ownership by findById + model, not a company-filtered repo method beside it); no `*OrNull` twins. The review stage's check 7 enforces this; pre-existing duplicates are listed, not failed.

## Consolidate perf PRs (2026-07-03)

Performance work should land as a **single consolidated PR**, not multiple scattered ones. When several perf branches/PRs exist, combine them into one and close the originals (pointing each at the consolidated PR).

**Why:** many small perf PRs are harder to track and review than one.

**How to apply:** group perf changes by theme into one branch off `main`. Keep genuinely different concerns separate only when clearly unrelated — e.g. build/test-infrastructure perf is left as its own PR, while the *runtime* perf PRs are consolidated into one. Confirm scope (which PRs, close-vs-leave-open) before touching existing PRs.

## Derive in web app (2026-10-28)

The API does not compute what the web app can derive from data it already loads on that page (or in one call per
page). Derived read-time fields go on the API only when the client would need a call per row, or cannot read the
inputs. A field in the published spec is not a reason to build it.

**Why:** a list count of orders priced before the latest version
forces a cross-module lookup interface and two extra reads, while the web app already has each order's
priced version and the latest version. Comparison flags and document history are the same case.

**How to apply:** at planning, for every derived field ask "does the page already have the inputs?" and drop it
from the backend if yes. Standing answer in `<skills>/design/references/planning-questions.md`.

## Docs no backstory (2026-07-11)

Written design/architecture docs (decisions.md, current-design.md, ADRs, etc.) should state each decision as current fact, not narrate its history: no "reversing an earlier decision," "(final)", "(superseded)", "corrects an earlier claim," chat quotes, "not new capture" framing, or "ADR 0002 supersedes several rows below" type banners.

**Why:** Readers want focus. They were not in the planning session, so backstories are wasteful. A reader opening the doc cold has no context for "earlier draft said X, now corrected to Y", they only need the current, correct Y. Narrating the correction process (which was genuinely useful mid-session, to show verification work) becomes noise once it's committed to a doc meant for people who weren't there.

**How to apply:** When editing a design doc after a correction, resolve the row/section to read as if it were always true, drop the meta-narrative. Exception: ADRs' own "Status: Superseded by ADR X" header and inline flags marking a specific historical decision as no-longer-true are legitimate ADR convention (a reader of an intentionally-archival document needs to know not to act on stale text), don't strip those. But don't let that framing leak into docs meant to describe the current system (current-design.md, decisions.md's living rows, full-flow.md). Still keep every actual decision and its real technical rationale (a genuine constraint, a real cost comparison), only the "here's how we got here" wrapper is what to cut. Cutting backstory must never mean dropping a decision itself, verify nothing substantive was lost, not just that the prose got shorter.

## Done is requirements (2026-12-27)

"Done" is the spec and its requirements. Every PR states its scope as requirement IDs (from `.specs/<initiative>/requirements.md`) and is reviewed against exactly those.

**Why:** done is the specs and requirements, reviewed against the scope of the PR.

**How to apply:**
- Each PR description carries a `## Requirements` table: ID, short requirement, where it is met (file:line), the proving test, PASS / FAIL / NOT IN SCOPE. When the change calls for a deploy, Pending until its stage case passes.
- PASS needs both code and a passing test. Every in-scope ID must be PASS before I call the PR ready.
- Walk each EARS sentence against the code, including status and error codes.
- A change with no requirement behind it is removed or justified in one line.
- Runs alongside "Review checklist" (code-design, sql-transactions, architecture, complexity) and "File size 200". Give the same instruction to every agent that opens PRs.

The review stage's reviewer rounds enforce this as check 5: it verifies the Requirements table itself and refuses a missing table, a missing in-scope ID, or a false PASS.

## EARS requirements (2026-10-10)

Write the requirements of every spec in EARS (Easy Approach to Requirements Syntax), one requirement per row with an ID: Ubiquitous "The <system> shall ...", Event "When <trigger>, the <system> shall ...", State "While <state>, ...", Unwanted "If <condition>, then the <system> shall ...", Optional "Where <feature>, ...". Name the system (the API, the Worker, the web app). Use "shall" only.

**Why:** the aeronautics "shall" format reads easily as a spec.
**How to apply:** grill-me closes and SDD specs get a `requirements.md` in EARS next to `decisions.md`; example `.specs/<initiative>/requirements.md`.

## Code must be generic (2026-10-02)

Code, agent skills and model questions must be reusable across all orders. Never put a test order's names, product numbers, section names, trade terms or company names into rules, prompts or code paths (e.g. "blue mugs include navy mugs", "SKU 33-05", "ACME").

**Why:** it is supposed to be reusable. Hard-coded order knowledge makes the code pass one stage test and fail the next order.

**How to apply:** when a stage run gets something wrong, fix the general cause (e.g. read tables row by row, give the model fuller context), not the specific answer. Real documents may be test fixtures, but tests assert general behaviour. Add one differently formatted fixture to prove it generalises.

## File size 200 (2026-10-24)

Production source files are at most **200 lines, not counting `package`/`import` lines**. Test specs are exempt.

- New files (including extracted classes) must be ≤200.
- An existing file already over 200 must not grow in a PR: net lines ≤ main's count. The PR that touches it also splits it, in its own commits (always clean up as part of the PR).
- `ApiErrorMessages` is split by domain: new constants go in a per-area class in `com.example.models.exception` (e.g. `OrderErrorMessages`), never into `ApiErrorMessages`. A later cleanup PR moves the rest.

**Why:** files should not be more than 200 lines excluding imports: production only, only new code (no growth of old files), split constants by domain.

**How to apply:** count with `grep -v -E '^\s*(import|package) ' <file> | wc -l` on main and on the branch, in every review alongside "Review checklist", and give agents the rule. PR descriptions list edited over-limit files as before → after.

The review stage enforces this: the review skill's `scripts/mechanical-checks.sh` refuses new production files over 200 lines and over-limit files that grew.

Growing an over-limit file because later PRs delete more, or suggesting a small baseline exception: both wrong. Each PR on its own keeps every over-limit file at or below main; never raise the baseline, never compact or trim comments to fit; split first, in the same PR. Now also a standing answer in `<skills>/design/references/planning-questions.md` so planning agents stop proposing growth.

## A main action never waits (2026-10-14)

The customer's Place order must never block or fail because of a lock taken for a shop-side action. Locks I add for a race between two people clicking in the same few milliseconds are not wanted.

**Why:** a lock only for a same-instant race between two different users is code for a case that does not really happen, and it puts the customer's main action behind the shop's.

**How to apply:** before adding a lock, name the concrete steps that produce the race and how often two people would hit it. If it needs two users within milliseconds, do not lock: run the read and the write without a transaction when there is one write, and write the race into the PR as an accepted risk. Keep locks that protect a real invariant on one user's path (a final accept, a unique claim). Codified as sql-transactions rule 19.

## Gh stack (2026-12-25)

Use `gh stack` for stacked PRs: `gh stack link <bottom> … <top> --base main` once each PR is open (`gh stack submit` opens PRs with no checked description, so it is not used). After a lower PR merges, merge the base into each layer (see "Stack: merge, not force-push").

**Why:** all reviews must pass before opening the PR, so each PR opens with a checked description before it is linked. A squash-merged bottom PR leaves the rest of a hand-built stack on a stale base; `gh stack link` refuses merged PRs, so restack first.

There is no repo setting for stacking. "Stacked PRs are not enabled for this repository" comes from an old extension; `gh extension upgrade gh-stack` fixes it, and `gh api repos/<owner>/<repo>/stacks` lists stacks. Flow: the `review` skill passes, `gh pr create --base main`, then `gh stack link <lower> <upper> --base main` sets the base. Before the user merges the upper one, the lower must be merged and the upper updated by merging `main` into it and retargeted: an upper PR that merges into its stale base after the lower one merged never reaches `main`, and has to be reopened. In a merge-order list, put "tell me when the lower one merges" as a hard stop.

It happens when the repo has `delete_branch_on_merge=false` (GitHub retargets a dependent PR only when its base branch is deleted). The `after-merge` and `stack-status` skills now check that a merge reached `main` and retarget open upper PRs in the same turn the lower one merges.

**Every PR targets main** and uses `gh stack`. The review skill's `scripts/mechanical-checks.sh` refuses any base but `main`, and a branch whose diff against main mixes Flyway files with code. While stacking is off, open the upper PR only after the lower merges, or keep it on main with a hard stop in its text.

**How to apply:** when a lower PR is squash-merged, merge `origin/main` into the next layer and each lower branch into the one above, retarget the new bottom to `main`, plain push, then `gh stack link` the open ones.

## Impl suffix (2026-10-15)

Only service and repository implementations end in `Impl` (`OrderServiceImpl`, `OrderRepositoryImpl`). A publisher,
calculator, processor, workflow or any other implementation is named for what it does (`RedisStreamPublisher`).

**Why:** `Impl` is only for service and repository classes. Where the repo has an ArchUnit rule for it, the classes that
broke it are frozen (Lombok-generated builders excluded), so new ones fail the build.

**How to apply:** never name a new non-service, non-repository class `*Impl`, including workflow classes and
activities (they are not exempt and get renamed like the rest).

## Keep audit history (2026-10-11)

Keep the old record for audit: a re-send, cancel or state change adds a row or changes a status in the **same** table; never overwrite the row, never hard-delete, never add a separate history table. One open row is enforced with a partial unique index (`WHERE status = 'reserved'`), not a primary key that allows one row per pair.

**Why:** always keep the old record for audit purposes, with no extra table. A repeated request must not overwrite the old row through an `(order_id, email)` primary key.

**How to apply:** grill-me asks about audit history first (its "Audit history" mandatory branch); in reviews flag any `UPDATE` that replaces a value someone may need later, any `DELETE`, and any one-row-per-pair key.

## Keep decision docs (2026-09-30)

Never delete a decision doc (ADR, `*-decisions.md`) when the code it describes is removed or replaced. Keep the file and add a `**Status:** Superseded by [new doc](...)` line under the title.

**Why:** decision docs are not deleted, they are superseded. The evidence behind past decisions stays useful.

**How to apply:** When removing a component, check `git diff --diff-filter=D` for docs. Restore any decision doc and mark it superseded instead. A status header is the allowed exception to the no-history rule ("Docs no backstory").

## Merge before split (2026-10-17)

When resolving classes with too many dependencies (code-design's 5, or 10), first look for related small classes to merge into one cohesive class. Split only when it is really needed.

**Why:** many small helper components created to dodge dependency and size limits are worse than fewer, cohesive classes.

**How to apply:** before adding another @Component to shed a dependency, ask whether two related pieces (e.g. an approver and its saving transaction, or address lookup and delivery) belong in one class.

## Never blank, flag instead (2026-10-02)

Never set an imported value to null or empty once it is set. A value that fails a check is kept and flagged; it can be corrected later, never dropped.

**Why:** setting a set value to null drops it.

**How to apply:** any new check ends in a flag, not a clear.

## Never push main (2026-08-13)

Never push directly to `main` in any repo (frontend or backend), even for trivial, no-op "trigger a build/deploy" commits (e.g. cosmetic import-order swaps used to satisfy a `java_changed`-style path filter).

**Why:** the instruction is unconditional: never push to main, full stop, regardless of how trivial the change is or what workaround it's serving.

**How to apply:** Even a one-line, purely cosmetic change meant only to satisfy a CI trigger condition must go through a PR and get merged normally — not a direct push. Default to opening a PR for the empty-commit deploy-trigger pattern too.

**Exception:** When the user explicitly says "push directly to main" after being shown the PR alternative (e.g. rejects an already-opened trigger-deploy PR and says push directly instead), treat that as clear, informed override for that action and do it — this default is a starting posture, not a hard block against explicit, direct instruction.

## No deploy before PR (2026-10-11)

No deploy until the PR exists.

**Why:** each review round changes the head commit, so a deploy before the PR exists is redone after every round to keep the staging record on the exact head.

The order for every deploy, backend and web app: fix till all reviews pass, then push and deploy. Then test all features completely and note all failures. Then fix, review till pass and deploy again.

**How to apply:**
- Codified in `<skills>/sdlc/references/stage-testing.md` ("Order" section).

## No interface for helpers (2026-10-15)

Only give a class an interface + `Impl` when it is a real seam: a service the controller or another module calls, or an external integration behind a swappable interface. Internal helpers (deciders, response builders, file checks, tx-joining writers, editors) are concrete `@Component` classes.

**Why:** not everything should have an `Impl`, such as `OrderLines`/`Impl`, `RefundDecider`/`Impl`, `RefundResponses`/`Impl` and `RefundWriter`/`Impl` pairs with one implementation each.

**How to apply:** default to a concrete class; add an interface only for a service boundary or a second implementation. A helper should also expose only its core method(s).

## No layout pattern matching (2026-10-02)

Don't parse values out of a PDF's text by shape (e.g. "the first cell of the row is the item number"). PDFs come in every layout. Models are bad at IDs: match by the cited snippet, or refuse the value (flag it).

**Why:** pattern matching won't work because PDFs come in different shapes. Models are terrible at IDs: use the snippet to match, or refuse the value.

**How to apply:** check a value against the text it was read from, never against its position or shape.

## No legacy complexity (2026-10-11)

Don't add design complexity (a column, flag, field, backfill or special branch) only so that old rows, or a soon-to-be-removed path, read differently from new ones. Pick the simplest rule for new data and accept how it reads for old data, as long as the result is harmless.

**Why:** an `approved_automatically` column that exists only so legacy approved refunds (with no approver) aren't mistaken for automatic approvals adds complexity because of a past change. If who approved is null, it is not needed: "approved with no approver" means automatic, and how old rows then read is harmless.

**How to apply:** when a design element exists only to separate past from present, propose dropping it and name the consequence for old data in one line.

## No "live" word (2026-10-23)

The user does not want the word "live" for the shop's editable data ("live order", "live tables", "live data").

**How to apply:** in specs, docs, PR text and chat, name it "the shop's order" (what the shop edits) or "current" ("the current documents"), versus "the latest version" / "what customers were sent".

## No many-layer stacks (2026-10-28)

Don't split a feature's PRs into many layers, one endpoint per PR. The remaining layers go into one code PR on top of the stack.

**Why:** each layer costs a session, a review, a rebase cascade and CI runs; with ~10 layers open the user spends days
relaying restacks and gate fixes instead of shipping.

**How to apply:** for a feature's code, plan one code PR (spec and migration still separate), or a few by real
boundary, not one per endpoint. Don't ask packaging questions.


## No migration specs (2026-10-26)

Do not commit a test for a migration (no new `*MigrationSpec` under `src/test`). Verify the migration locally on a real Postgres and write what was run and the result in the PR description.

**Why:** committed tests for migrations increase the CI time.

**How to apply:** in every migration PR and every brief for one, ask for local verification recorded on the PR instead of a committed spec. This overrides the `build` skill's flyway-migration reference and the `test` skill where they ask for a migration spec.

## No optional params (2026-10-15)

Never declare `Optional<…>` as a method parameter, a record component or a field. Optional is only a return type (a lookup that may miss).

**Why:** the use of Optional as a parameter is banned, as in `record RefundDecision(RefundResult result, Optional<RefundDraft> draft)`.

**How to apply:** split the decision instead: a method returning `Optional<Refusal>` (return value is fine) plus a separate method that builds the draft; or two lists. Check new records and signatures for `Optional<` before opening a PR.

## No query count tests (2026-10-09)

Don't write query-count test code (e.g. `QueryCounter.count(dsl) { ... }` asserting `q.size() == 2`).

**Why:** no query count test code, not even to pin a 2/3-statement budget.
**How to apply:** Keep the 2-3 query budget from `sql-transactions.md` as a review step: count the statements by reading the code and state them in the PR, but don't encode the count in a test. Existing QueryCounter specs are not mine to remove unless asked.

## No subqueries (2026-10-11)

No subqueries in SQL: no `EXISTS (SELECT …)`, `IN (SELECT …)`, derived tables or jOOQ `asTable()`, and no scalar subselects. This applies to repositories and to Flyway migrations.

**Why:** AI is fond of subqueries (an `EXISTS` duplicate check, a list's `DISTINCT ON` wrapped in `asTable`).

**How to apply:** use plain statements, joins, `DISTINCT ON`, `UPDATE … FROM`, window functions in a single statement, or a second simple query decided in the service. Review every diff for it alongside "SQL review: count queries", and tell every agent writing SQL. If one is truly unavoidable, report it with the reason before shipping.

## No wording-only PRs (2026-10-14)

Never open a PR whose only change is rewording a requirement or doc (e.g. narrowing ORD-027 in `.specs/<initiative>/requirements.md`). Carry the wording in the next PR that already touches that file or initiative, and quote the intended wording in the PR that depends on it.

**Why:** merging a PR for a word change is not worth it.

**How to apply:** when a gate or review wants a requirement reworded, note the new wording in the dependent PR's Requirements table and stage it for the next real `.specs/` PR.

## One code PR, no asking (2026-10-15)

All code changes in a working session go into ONE code PR (e.g. order state + undo cancel + log-level fix + return date fix). Only spec PRs (and migrations) stay separate.

**Why:** only 1 PR, except when the change is a spec. Unrelated fixes join it, without asking.

Lint/build tooling for specs is not a spec change: it rides in the one PR.

**How to apply:** fold new code fixes into the open code PR instead of opening new ones; don't ask about PR packaging or other small scope choices — pick the sensible default and state it.

## PR preferences (2026-09-05)

### PR structure
- A feature's code is one PR (see "No many-layer stacks"). Spec changes, migrations, and code are ALWAYS separate PRs, all targeting main.
- Stacked PRs: each code PR based on the previous branch. When a base branch is deleted on merge, GitHub auto-closes the dependent PR — recreate it against main rather than trying to reopen.
- Never merge PRs — the user merges. Deploy to staging one PR at a time, and post verified evidence (tables of cases + DB reads) as a comment on each PR.
- Keep the PR body updated when the design evolves during review — a stale body is treated as undone work.
- No "🤖 Generated with Claude Code" footer in PR descriptions (see "PR footer").

### Code-review preferences (repeatedly enforced)
- Repositories strictly CRUD: find*/insert/update/delete. findById throws NotFound; expected-absence lookups return Optional (never *OrNull). One guarded status-transition method taking the record — not one method per target status, not loose scalar params.
- Failure reasons must come from the failing component (e.g. FileValidation.failureCode()), never hardcoded at the call site.
- Reuse existing components; no parallel implementations and no settings/adapter translation classes (FileValidationSettings.fromProperties is needless). One config type; wire a per-use instance with the right properties in a @Configuration.
- Mappers build records AND responses — no field-by-field construction in services.
- Required/positive fields enforced in the spec via x-field-extra-annotation (@NotNull @Positive), not service checks; remove checks made unreachable by validation.
- A log line's level says who must act (the log level answer in `planning-questions.md`), so a rejection is not `log.error` by default; log messages must name what actually failed (generic "content validation", not one validator).
- OffsetDateTime.now(ZoneOffset.UTC) over injected Clock.
- Delete dead/unreachable code when pointed out; no defensive fallbacks that validation already precludes.

**Why:** the user reviews line-by-line and interrupts immediately on pattern violations; matching these up front avoids multi-round rework and stack-wide rebases.

**How to apply:** before pushing any PR in this repo, self-check against this list; when review feedback changes a lower PR in a stack, merge each lower branch into the layer above (plain push), then test again as the "Order: the PR exists before any deploy" section of `<skills>/sdlc/references/stage-testing.md` says.

## Removal ratchets (2026-10-23)

Deleting code fails the rule checks in three ways, where the repo has these checks:
- `pmdRatchet` fails on **fewer** violations than `config/pmd/baseline.txt` records. Run `./gradlew pmdRatchet -PupdatePmdBaseline` and commit the lowered baseline.
- `ArchitectureRulesSpec` fails when a removed caller leaves a private helper with one caller ("a private method called from one place is inlined"). Inline it.
- The ArchUnit freeze store under `src/test/resources/archunit_store/` shrinks; commit it after checking the diff only removes entries (`+` lines are reordered existing entries).
- PMD `SwallowedExceptionInService` refuses a catch in a service that neither rethrows nor throws; let the exception propagate instead of adding a catch-and-log.

**Why:** each of these costs a test round after the code is "done"; the full `--continue` run catches them together.

**How to apply:** run `./gradlew --continue <affected specs> :test --tests '*ArchitectureRulesSpec' pmdRatchet fileSizeRatchet spotlessCheck` before the first `gh pr create`, so every rule failure shows in one pass.

## Repository no business logic (2026-10-11)

Repositories are persistence only: `find*`, `insert`, `insertIgnoreDuplicates`, `update(record)`, `delete`. No business logic, and that includes logic hidden in SQL.

**Why:** take `ShipmentLineRepository.insertWithNewShipments`, one CTE that creates a shipment per line, copies name/address/owner from the order, and binds the `auto` source. A repository must not have business logic: creating related rows, choosing a source value and copying order fields are decisions, not persistence.

**How to apply:**
- A repository method must not create rows in another aggregate's table (its own aggregate's rows are fine, sql-transactions rule 23), choose enum/wire values, copy fields between entities, or decide whether to write. It takes records and returns records.
- The service orchestrates (which rows, in what order, what to do with the result). The mapper builds and mutates the records, including copying order fields into a shipment and setting the source.
- Duplicate handling: use a plain `ON CONFLICT ... DO NOTHING` insert (`insertIgnoreDuplicates`) and let the service react to what came back, rather than a read-then-write check or a lock.
- No company filter used as ownership in a fetch: never `findLatestByCompanyIdAndEmail`. The companyId is not used for a fetch; it is validated in the service to match the current context. Fetch by the row's own key (id, or email), and check `companyId` against the company in the request's context (or the company the code names) in the service; a mismatch is a 404. A list scoped by its parent key, like `findByOrderId`, is fine. This is sql-transactions rule 3.
- If a write needs a parent row first (FK), the service inserts the parent, then the child with insert-ignore, and deletes parents whose child was ignored.

## Repository per aggregate (2026-10-17)

One repository per aggregate, not one per table. Tables that are created, changed and read together share one
repository, owned by the aggregate root. Example: an order and its submissions. A submission is created only by
submitting the order, its decision changes with the order's status, and nothing else creates it, so
`OrderRepository` loads an order with its latest submission and saves the two together.

A table gets its own repository only when it has its own lifecycle: it is created or changed independently of
any parent, or other features read it on its own. The same query still never lives in two repositories
(the "Code shape rules" duplication rule), and repositories stay persistence-only
("Repository no business logic").

**Why:** things that go together are allowed to stay together. "One repository per table" is written in no rule.

**How to apply:** do not fail or flag a PR for keeping a child table's queries in its aggregate root's
repository. Do flag a per-table repository for a child table with no lifecycle of its own, and the same query
in two repositories. Gate verdicts that say "one repository per table" are superseded. The same rule is in
the `design` skill's diagnose-before-patch step (`../../design/references/diagnose-before-patch.md`).

## Review checklist (2026-10-13)

Every review of a change, before a PR opens, runs:
- code changed → the review skill's `references/code-design.md`, every rule;
- SQL or database access changed → the review skill's `references/sql-transactions.md` rule by rule, with the statement list;
- always → an architecture review (engineering:architecture / system-design: fits existing components, no parallel path, failure modes, trade-offs);
- always → a complexity check: name the simpler form for any extra class, layer, wrapper, flag or speculative code.

**Why:** if it has SQL use the SQL skill, if code always code-design. Always use the architecture review skill too, and complexity.
A request to run one skill never narrows the set: every review runs ALL of the above. Auditing SQL only and skipping code-design misses a 10-dependency service, a hand-mapped endpoint, dead code and a service-side enum parse. Read `sql-transactions.md`.

**How to apply:** the `review` skill runs these in every reviewer round before `gh pr create`; do the same checks in any review I run myself.

**Ask with context:** it's important to give context before asking the user questions. Every question gives: where we are (decisions it builds on), what the code does today (file and method), why it matters (which rule or outcome is at stake), and a concrete example. Only then come the options.

Agent briefs too: every brief that ends in a PR names the full set, not just /code-review: code-design, sql-transactions with the statement list, the architecture review (review/references/architecture.md + system-design.md), complexity, and `stage-testing` for stage (cases from requirements, regression flows, the record on the PR).

## RFC compliant REST (2026-10-12)

Every new endpoint must follow HTTP semantics per RFC (9110, 7396 merge patch, 6585), not copy existing patterns blindly.

**Why:** it has to be RFC compliant for HTTP REST. Mistakes not to repeat: verb paths (`/respond`, `/request-access`, `/accept`), POST that creates a resource returning 200 instead of 201 + Location (`submitOrder`), a GET endpoint for a value derivable from the resource (`share-link`), and responses that leak whether an email has an account (`request-access` redirect vs check_email).

**If-Match scope:** no If-Match on answering a refund request. The rule: If-Match where collaboration could alter previous information.

**No `canX` ability flags in API responses:** no `canRespond` in a refund response. The client derives what a user can do from their role (the roles in the token, the permissions endpoint) and the resource's state. Computing it server-side needs a permission check in code, which is banned. The review script checks flag added `canX:` properties in specs.

**How to apply:** resources are nouns; creates are POST → 201 + Location; state changes are PATCH with `application/merge-patch+json` → 204. Require If-Match (412 stale, 428 missing; return ETag) only where collaboration could alter previous information: two people editing the same fields, where a later write would silently overwrite what someone else changed (a product's name, a member's chosen role, an order's chosen carrier). Skip it for a status move whose rules already settle every race in the UPDATE's own guard (answering a refund request: accept is final → 409, a second accept changes nothing); there it only adds a read and a header for the client; async work → 202; a resource the caller may not see is 404, not 403. Call out any existing mistake being avoided in the spec PR.

**An unpaginated list is a JSON array:** a response returning every item has `type: array` of the item schema; no `XList {data: [...]}` wrapper and no generated `XList` Java type. Wrappers only for paginated lists (`PaginatedXList`, carrying the cursor). Rule in the review skill's `references/code-design.md`.

## Service boundaries (2026-07-15)

Two related rules for service methods, both about not hiding decisions from the caller:

1. **Don't hardcode a discriminator/source field inside a service.** E.g. do NOT
   `record.setSource("signup")` inside `SubscriptionService.create`. Accept it from the caller as
   an enum param (`create(..., SubscriptionSource source)`), so other callers (backfill,
   re-subscribe) set their own. Fixed value sets are enums with `getValue()`.

2. **Don't swallow exceptions inside a service.** E.g. do NOT catch `DuplicateKeyException` inside
   `create` and log it. Let it propagate; the caller (the webhook handler, or any caller) decides
   how to treat it. In the checkout handler, a concurrent-insert duplicate is caught there and
   treated as a benign redelivery (still publishes activation); a different caller might treat it
   differently.

**Why:** the caller holds the context to make the decision. A service that hardcodes a value or
swallows an exception removes that choice and hides behavior.

**How to apply:** pass caller-context as enum params; for expected-but-caller-dependent failures,
throw and document the contract in the interface Javadoc.

## Set values never cleared (2026-10-06)

A value already on an order is never cleared to empty, by PATCH or by an import. Users change it to the correct value instead. In order PATCH a `null` is ignored. In an import override, `null` means "don't apply this field". Only an explicit `[]` replaces a list.

**Why:** what's already set is not cleared; the user changes it to the correct info. Same idea as "Never blank, flag instead".

**How to apply:** don't propose "null clears" semantics, `clear` lists, or a "clear field" control in the UI. When a design needs "remove this value", raise it with the user first.

## Ship first (2026-10-12)

Get the feature working on stage and prod by the shortest path using what is already merged. Cleanup, flag removal, refactors and design fixes come after, as a short list, never mixed in. The one exception is a file over 200 lines the change must touch: the same PR splits it, in its own commits.

**Why:** easiest path to production. Mini PRs, flag-removal and legacy-deletion detours, jargon-heavy explanations and asking the user to run commands delay production.

**How to apply:** load the `ship-first` skill (../../ship-first) whenever the ask is "get it working / deploy / live". Ask "does prod work without this?" before every step. Fold fixes into the open PR.

**One frontend PR per feature:** when the web app needs several screens for one feature (e.g. order + refund accept screens), they ship in ONE PR, even if agents build parts in parallel; merge their branches into one before opening it.

## Spec format per feature folder (2026-10-23)

Write design docs in one format: one sibling folder per feature, each with `decisions.md`, `dependencies.md`, `requirements.md` (full EARS page: pattern table, Systems, Terms, Build order line, area-prefixed IDs, Rollout and Out of scope) and `adr/0001-*.md`. **No `code-changes.md`**, for all specs. Older folders that still have one are left as they are. "Share per feature" means one folder per feature, linked by a Build order line.

**Why:** one folder with a dated spec/plan and feature files does not follow the format of the others. Auditing code-changes against main also surfaced real design gaps.

**How to apply:** Before writing any spec, open the newest sibling initiative on main and copy its file set and headings, minus code-changes.md.

## Spec migration combine on request (2026-10-11)

Spec and Flyway migration PRs stay separate by default (CLAUDE.md). The user can ask for one PR as an exception, with the spec and the migration in it.

**Why:** an explicit, one-time exception. It is not a new default.

**How to apply:** keep them separate unless the user asks again. When combined, the PR still bumps both packages (the OpenAPI stubs and the jOOQ classes) with both CHANGELOGs, and its description says it is a user-approved exception. Code always stays in its own PR.
When the user wants as few PRs as possible and the code merged right after the spec and DB change, the shape is:
- PR 1 = spec + migration together;
- PR 2 = all the code in one PR, merged right after PR 1, once PR 1 publishes the packages.

## Split summarised into enum (2026-10-02)

Rule of thumb from the user: when a model's answer summarises several distinct things into one entry, type or field, split each into its own enum value or field.

Examples:
- gift wrap folded into the shipping conditions → `gift_wrap`;
- the insurance fee folded into the handling fee → `insurance_fee`;
- many delivery duties merged into one obligation → one entry per duty.

**Why:** real gaps hide inside summaries. A summary can't be checked item by item.

**How to apply:**
- Prefer a granular schema: each distinct requirement, policy or duty is its own entry, with its own type.
- When designing a schema or a prompt, look for "covers A, B and C" wording and split it.


## SQL review: count queries (2026-10-12)

For any change that touches queries, read the `review` skill's `references/sql-transactions.md` myself, then list every statement that one operation runs, including the ones made through a repository. Check each against rule 1 (same row read twice), rule 2 (a write in a transaction takes `tx`), and rule 6 (UPDATE keyed by the owning row). Give the same instruction to a review agent, and require its statement list in its report.

**Why:** Three lapses are easy to miss, in my own writing and an agent review that reads the skill file but skips query counting:
- a column written outside its transaction;
- the order's line row read twice;
- the UPDATE keyed by customer+product instead of the row's order.

Never relay an agent's "PRs open, gate passed" without reviewing it myself. My own pass finds duplicate helpers, an ignored compare-and-set result and copies of email lower-casing. Before reporting any agent's DB PR as ready, read its diff against `sql-transactions` (rules 1, 1a, 7a, 14) and grep for existing helpers it re-implements. Read `sql-transactions.md`.

**How to apply:** Put the statement list in the PR text, not in tests ("No query count tests"). For atomicity, write a real-DB test in which the second write fails and the first rolls back.

**A read that only picks the rows to write is waste:** for example an expiry job reading ids in batches then updating them by id in a loop. When nothing is decided from the read, put its WHERE on one UPDATE and drop the read, the ids, the batches and the loop. sql-transactions rule 1 table + rule 7a paragraph.

## Stack: merge, not force-push (2026-10-28)

When a lower PR in a stack moves, each upper branch merges the lower branch into itself and pushes with a plain `git push`. Never rebase and force-push, not even with `--force-with-lease`.

**Why:** Auto mode refuses every force-push, so each one has to go to the user. A long restack means one command for each layer.

**How to apply:** for an update from below, `git merge origin/<lower-branch>`, resolve the conflicts, run the affected specs, then `git push`. If a local branch was already rebased, merge the remote head into it, so the push is a fast-forward and no local work is lost. This applies to any session working in a `gh stack` stack.

## Staging verification record (2026-12-18)

After deploying a PR to stage and testing it, put the test cases in the PR description under `## Staging verification`: the deployed sha, the migrations applied, and a table of test case, how it was verified (the exact request, SQL query or log grep), expected, actual, and a Result of PASS, FAIL or `NOT EXERCISED: <reason>`, with Scenario and Approved by human columns. A case that could not be run goes to the user to decide (see "No cannot exercise").

**Why:** the user asked that the `stage-testing` skill always do it. A test that is not written on the PR is not visible to reviewers, and "how did you verify" must be answerable from the PR.

**How to apply:**
- The skill (`<skills>/sdlc/references/stage-testing.md`, "Record the verification on the PR") requires it; follow it on every staging run.
- **Stage cases come from requirements.md**: every in-scope ID and each clause of it gets a stage case with a `Req` column; one that cannot be run goes to the user.
- **Every case carries an image of its test**: a screenshot of the request/response, SQL result or UI state, uploaded to the PR and linked in the case's row.
- Verify state, not just HTTP codes: query the database and grep the container logs for exceptions.
- PASS only when the actual output matched. A case that could not be run goes to the user first, then is recorded `NOT EXERCISED: <reason>` with Approved by human set only from the user's own words.
- Never call a PR "ready to merge" while its `## Staging verification` is missing or a case waits on the user; green CI is not enough. A spec PR that the app consumes only through a published, pinned artifact cannot run on stage alone: put that to the user with the consuming PR named, and say so in status.
- Deploy to stage by merging the PR branch into `staging` (normal push) when stage carries staging-only commits, instead of `reset --hard`; note the old staging sha.

## Terraform no destroy (2026-10-09)

Terraform restructuring must not destroy anything: use `moved` and `removed { destroy = false }`, prove it with read-only plans for every environment against a `main` baseline.

**Why:** a destroy in production can't be undone.

**How to apply:** for any Terraform change, show baseline-vs-branch plans per root and environment before opening the PR; flag any destroy as needing the user's explicit OK.

## Top level imports (2026-07-17)

Always use top-level imports. Do not use inline `import('module').Type` type references in a type annotation, even when the surrounding file already does it.

**Why:** The user's standing style preference. Top-level `import type { X } from 'module'` reads cleaner, is greppable, and compiles identically (inline type imports are fully erased — zero runtime/bundle difference). Consistency with a file's existing inline usage does NOT justify adding more inline imports.

**How to apply:** For a type-only reference, add `import type { X } from 'module'` at the top of the file and reference `X` bare. For runtime values, a normal top-level `import { X }`. When a file mixes both styles, prefer the top-level form regardless.

## Validate once at entry (2026-10-10)

Validate an input once, at the point it enters the application: an API request (OpenAPI/bean validation), a webhook, an event or message from another service (e.g. Java → Worker events, a browser socket frame). Everything after that point is trusted: values passed between our own services, mappers and repositories, and rows read back from our own database (Postgres or a Durable Object's SQLite). No re-checking types, ranges, enums, JSON shape or nulls on rows we wrote ourselves.

**Why:** Re-validation duplicates the entry rules, adds dead branches and error paths that can't happen, and costs code to review.
**How to apply:** in a review, flag a decoder/guard that validates our own stored rows or an internal call's arguments, and point to where the value was already validated on entry. Mapping a row to a typed object is fine; refusing or re-checking it is not.

## Corrections from a large feature review (2026-09-21)

- **Don't bundle unrelated changes:** a feature's code is one PR ("No many-layer stacks"). Every PR is reviewed with /code-review before being called ready.
- **Repositories:** plain CRUD, except an approved rollup read query (document it in the ADR). Single-entity finds take no company id: `findById` filters `deleted_at IS NULL` in SQL, the service validates ownership afterward from the row (`requireOwner`). Never name things 'live'. Status sets are plain named listings (`paidOrderStatuses` = paid/shipped/delivered, `closedOrderStatuses` = delivered/refunded/cancelled), not 'filters'.
- **No merged-id redirects:** merged/deleted/other's id = 404, no hop loop, pointer written never read. Do not write code for hypothetical cases (e.g. lost-response retry of a shipment merge).
- **Decisions:** keep `OffsetDateTime.now(ZoneOffset.UTC)` over injected Clock; keyset paging for a list; empty allowlist = nobody.
- **How to work with the user:** explain in plain words with one concrete example (named people, amounts); ask one question at a time; when they say 'grill me' use the `design` skill's grill-me step; no jargon and no hypothetical edge cases; never bundle unrelated changes; show what each PR contains.

**Why:** a large diff hides bundled scope, invented abstractions and hypothetical handling.
**How to apply:** re-read this before any large feature PR.

## Work lands in a PR (2026-09-25)

When a change is written and tested, open the PR and report the link. Do not report "done and tested locally" or "pushed to a branch, shall I open the PR?".

**Why:** what is not in a PR cannot be reviewed.

**How to apply:** Opening a PR for work the user asked for is part of finishing it; put the local/stage verification in the PR body. PR creation for requested work needs no extra ask, and nor do CI reruns and workflow runs on stage: no approval loop unless the case is critical or high stake. `gh secret set` and anything on production still do. Claude never merges a PR, whatever the change: the user does.

## PR footer (2026-05-16)

Never include the "🤖 Generated with [Claude Code](https://claude.com/claude-code)" footer line in PR descriptions.

**Why:** The user does not want it in any PR.

**How to apply:** When creating PRs with `gh pr create`, do not include the footer line in the body. Strip it if present in any template.

## Batch remaining work (2026-10-21)

All work not yet started goes in 1 PR for the backend, to optimize time and stop cycling.

**Why:** splitting the work into many stacked PRs and new sessions, each with its own question or card, costs the user more time than reviewing one larger PR. Every new card or "start it?" reads to them as cycling.

**How to apply:** once the remaining scope is known, give all not-yet-started backend work to the one session that already has the context, as one PR. Split only what CI forces out (a migration or spec artifact that code consumes). Give a finite done-list once, and don't add new items to it. Do not propose new sessions or cards for pieces of that work. Overrides the per-change PR split in "Stage each PR" for that initiative.

## Cross entity through service (2026-10-19)

Across entities, call the other entity's **service**. A service reads or writes only its own entity's repository;
for anything about another entity (its rows, its rules, its writes) it calls that entity's service.

**Why:** cross service must use the entity service class, with no direct repository read in cross service.

**How to apply:** in a design, list for each service which other services it calls; a service injecting another
entity's repository is a finding. Example: `OrderService` reads customers through
`CustomerService`, the invoice download reads order lines through `OrderLineService`, refunds read
payments through `PaymentService`. Same-commit writes that belong to an aggregate's repository
(through the other repository with `tx`) are the only repository-to-repository exception.

## Dedup is the goal (2026-10-20)

Deduplication is the goal. Before proposing or writing anything, search for every place
that already does the same job, and design so there is one place per purpose: one way to add order participants
whoever invites whom (customer to shop, shop to customer), one upload path, one price cache. A second copy of existing
logic is a defect, even a small one.

**Why:** nobody should maintain code for the same purpose in two different places. Search first before you propose anything.

**How to apply:** start every design with a search table (who does this today, where); propose extending the
existing piece; never borrow a class from another feature just because it fits (it creates cycles), move it to
the shared place instead.

## DSLContext only for transactions (2026-10-18)

A transaction is needed only when one operation writes to more than one store (table/repository) and the writes must commit together. A repository method takes `DSLContext tx` only when a caller actually runs it inside such a transaction: a write that commits with other writes, or a read that locks. A plain read, even one made during a transaction, uses the injected `dsl`; a standalone read or single write uses the repository's injected `dsl`, and the service does not hold `dsl` just to pass it through.

**Why:** `findLinesByOrderId(DSLContext, …)` and an ArchUnit rule "repository writes take a DSLContext" enforce transactions where there are none. sql-transactions rule 2 already says it this way ("a method that participates in a transaction takes tx"); the ArchUnit rule over-reaches.

**How to apply:** don't add a `DSLContext` parameter "in case a caller joins a transaction later" (that is code for a hypothetical). Add it when the transaction exists. Don't cite the ArchUnit write rule or the code-design "keep the DSLContext version" line as a reason on their own.

## Insert conflict, case by case (2026-10-19)

There is no default form for an insert that can hit a unique key. Choose per case:
- `ON CONFLICT DO NOTHING` when the caller doesn't need the existing row (the duplicate is just skipped).
- `ON CONFLICT (...) DO UPDATE SET <key> = EXCLUDED.<key> RETURNING *` when the caller needs the row either way. The
  caller compares the returned id with the id it generated to know whether it inserted. The conflicting row stays
  locked until commit, which can also close a race (a `shipping_labels` claim: a link isn't missed by a label finishing
  at the same moment).

**Why:** no default. It's a case by case basis.

**How to apply:** in a repository design, state for each insert which form it uses and why. Don't call either one the
default, and don't propose rewriting this rule into a single default.

## No DB check for statuses (2026-10-18)

Status and enum columns get no `CHECK (col IN (...))` in migrations. The Java enum is the one definition of the
allowed values; the column is plain TEXT (NOT NULL and a DEFAULT are fine).

**Why:** a CHECK is a second copy of the enum. Adding a value (e.g. `orders.status = 'pending'`) then needs a migration ordered before the code that writes it, and old/new code and schema must be
sequenced around it.

**How to apply:** new status columns: no CHECK. When changing an existing status column's values, drop its CHECK in
the migration instead of widening it.

## No unapproved additions (2026-10-20)

Add nothing to a design, migration or PR that the user has not approved. When a review gate, a skill rule or my
own judgement calls for something new (a table, a column, a migration, a component, a changed flow), stop and ask
the user with the reason and options before writing it.

**Why:** an unplanned table and its migration get added because the PR gate asked for them. The user wants the
root cause fixed (for example, an outbox relay that marks a row processed in a
separate commit) as its own work, not a new table.

**How to apply:** a gate finding is input to the user's decision, not an instruction. Fix wording, citations and
evidence directly; anything that changes what gets built goes to the user first. Prefer the root-cause fix over a
new mechanism, and offer it as a separate session when it is outside the current work.

## One service per entity (2026-10-19)

When adding code for an entity, create only that entity's service (with its repository, model/state types and
mapper). Don't add in-between classes between a service and its repository: no `…Claimer`, `…Resolver`,
`…Decider`, `…Drafts`, `…Helper` or split-off collaborators.

**Why:** you are only allowed to create the corresponding service for the entity. No in-between classes.

**How to apply:** for each new entity (for example `refunds`), plan `RefundService` + `RefundRepository`
+ the sealed `Refund` states + a mapper, and put rules on the state types. If a class would only exist to fit a
size or dependency limit, stop and diagnose (diagnose-before-patch) instead of adding a helper.

## Repository per aggregate (2026-10-18)

One repository per aggregate, not one per table: tables created, changed and read together share the root's
repository. An order submission is its own entity:
`OrderSubmissionService` and `OrderSubmissionRepository`; submit uses both repositories in one
transaction, with no service calling another service. An order's file is its own entity too: `order_files` keeps
`OrderFileRepository`, never folded into `OrderRepository`. One service per entity. The same query never lives in two
repositories. A refund is a different entity from the order: never join it into the order's
read or write its tables from the order's repository; the service loads each model from its own repository and asks
each its own question.

**Why:** things that go together are allowed to stay together. The per-table rule is written nowhere.

**How to apply:** When a change splits or merges repositories, group them by aggregate. Expect PR-gate
verdicts that say "one repository per table" and treat them as superseded. The rule also lives in the
diagnose-before-patch step of the `design` skill (`../../design/references/diagnose-before-patch.md`).

## Scope and compat (2026-10-18)

Build exactly the change asked for, as an addition that keeps every existing endpoint, field and behaviour working.
Deprecated paths stay as they are until the UI moves; they are removed later, not reworked now.

**Why:** a backend change must not grow from "add/list/remove an order's files, freeze on submit" into
rewriting the legacy upload, mirroring key columns, row locking and repository reshuffles to satisfy gate
findings. Backward compatibility always. Don't add a parallel endpoint for something an existing field already does.

**How to apply:** Before adding any step, ask "did the user ask for this?". When a review or gate pushes for a
wider redesign, report it and ask; do not expand scope. Leave other PRs' fields (e.g. PATCH `fileIds`) alone.
Before adding an endpoint, check whether an existing field or the files API already does the job.

## Stage each PR (2026-10-21)

One PR per change, so each stays reviewable by a human, stacked on each other. Deploy the top of the stack to stage
and test every PR in it there: each PR's requirements, every edge case (repeats, races, missing rows, wrong owner,
deleted rows, limits) and a regression pass over the flows it touches. Record each PR's cases on that PR under
`## Staging verification`.

**Why:** a PR per change, to make sure it's reviewable for a human. Stack them on top of each other, then deploy the top one and test the rest.

**How to apply:** use the `stage-testing` skill on the top branch; merge it into `staging` (note the previous
staging sha); apply any migration on stage first; verify state in the database and logs, not only status codes;
write each PR's own cases on that PR.

## No cannot exercise (2026-12-18)

A test case that cannot be run is never recorded as `CANNOT_EXERCISE` or `NOT TESTED`. Stop and put it to the user: the case, what blocks it, what running it would cost or send and to whom, and a recommendation. The user decides whether it runs. A case the user decides not to run is recorded as `NOT EXERCISED: <reason>` with `Approved by human` `true`, set only from the user's own message; the scenario status gate fails CI on any `FAIL` and on any `NOT EXERCISED` row not approved. The PR is not verified while such a case waits for the user.

**Why:** "cannot exercise" is not an acceptable option for testing. If you can't exercise a case, you must bring it to the user's attention, and the user can veto it. A not-exercised case states why, carries an "approved by human" true or false, and the gate checks it before failing.

A case that spends credits or sends a real email runs without asking. It uses the test companies and team inboxes only. An email to anyone outside the team, or test runs that pass $20 in total on one task, still go to the user.

**How to apply:** codified in `<skills>/sdlc/references/stage-testing.md` ("Record the verification on the PR").

## Stack not wait (2026-12-18)

Work that depends on an open PR is built now, in its own PR stacked on it with `gh stack`. It never waits for the merge.

BAD: "Moves wait for the spec PR to merge." GOOD: "Moves are a PR stacked on the spec PR."

## Both versions (2026-12-18)

A change that two services depend on works with the old and the new version of the other, so either one can be rolled back
alone. The reader accepts both formats, and the PR names the rollback step and the release order.

BAD: the API writes only the new order format and the shipping service reads only that one.
GOOD: the shipping service reads both, and a setting on the API switches the format it writes.

## Stack threads (2026-12-18)

A stack is verified only after the review threads of every PR in it are read and answered, not just the top one's. Auto-fix
can miss the user's own comments.

## Web app repo (2026-12-26)

The web app can have its own repo. An API change that needs a web app change names its PR there.

BAD: "The web app change is out of this repo." GOOD: "The web app change: <link to its PR>."
