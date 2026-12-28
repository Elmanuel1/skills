
# SQL and transactions

House rules for database access. These are specific rules, not general advice. The
examples are jOOQ on Postgres; the rules are about the logic and apply to any SQL here:

| In jOOQ / Postgres | In SQLite in a Durable Object |
|---|---|
| `dsl.transaction(ctx -> …)`, writes on `tx` | `ctx.storage.transactionSync(() => …)`; a repository writes only through the handle it is given. Never `BEGIN` through `sql.exec` |
| `SELECT … FOR UPDATE` before a decision | The object runs one event at a time, but every `await` (RPC, `fetch`, crypto) lets other events in: a decision read before an `await` is written after it only as a compare-and-set (rule 7a) |
| No external call inside a transaction | No `await` between related writes; announce to sockets only after the write commits |
| Count statements (rule 1) | Count statements **and rows**: billing is per row read and written, and every index a write touches is another row written |

## 0. Rule of thumb: one transaction, one aggregate, one database

A transaction changes one aggregate, in one database, and nothing else. Anything beyond that is an
event. The test: if a transaction calls anything that is not a write to one aggregate's tables, or
anything that is not this database, it is two steps joined by an event.

| # | Rule | Detail |
|---|---|---|
| 1 | The aggregate's repository opens the transaction and writes its own tables; the service passes models | rules 2, 23 |
| 2 | Another entity's reaction is an outbox event written in that transaction, applied by its own handler | rule 15 |
| 3 | No transaction spans two systems (S3, SQS, HTTP, another database) | rules 13, 15 |
| 4 | Inside: the decision is made on the models before; the write repeats what was read as its guard | rules 7a, 14 |
| 5 | Concurrency: a guarded write or a constraint first, a lock only for a real race | rules 7a, 7b, 19 |
| 6 | Many rows: one statement, never ids fetched and written in a loop | rules 1, 7a, 13 |

One exception: rows another entity must gain in the same commit are written
in the aggregate's transaction, because apart they would leave a broken state. A label is the row for
one paid carrier label for a parcel; a shipment claims it by inserting that row, plus a link
row naming which of its parcels uses the label, before the job starts. The claim inserts the two together; a label without the link would be a paid
label no shipment reads. Anything that can happen later is an event.

The BAD shapes below use generic names; the GOOD ones are full examples.

**1, 4, 5, 6 in one place: `OrderRepositoryImpl.save`.** The service decides on the models and passes
both; the repository opens the transaction, writes only the order aggregate, guards the write with
the status it loaded, writes the lines as one statement and publishes the events.

```java
// BAD shape: the service holds the transaction and writes another aggregate's table in it
dsl.transaction(cfg -> {
    DSLContext tx = DSL.using(cfg);
    tx.update(ORDERS).set(ORDERS.STATUS, "submitted").where(ORDERS.ID.eq(id)).execute();
    tx.update(CUSTOMERS).set(CUSTOMERS.LAST_ORDER_AT, now).execute();   // another aggregate
});

// GOOD: OrderServiceImpl decides on the models, OrderRepositoryImpl writes the aggregate
OrderModel next = loaded.edited(requestMapper.toChanges(request), lines, now);
return read.withOrder(orderRepository.save(next, loaded));

// OrderRepositoryImpl.save
dsl.transaction(ctx -> {
    DSLContext tx = DSL.using(ctx);
    // Precondition: the status read is the guard, so a shop decision landing meanwhile makes this miss
    if (tx.update(ORDERS).set(mapper.toRecord(next)).where(ORDERS.ID.eq(next.id()))
            .and(ORDERS.STATUS.eq(loaded.status().getValue())).execute() == 0) {
        throw new InvalidStatusTransitionException(ApiErrorMessages.ORDER_STATUS_CHANGED_CODE,
                ApiErrorMessages.ORDER_STATUS_CHANGED);
    }
    orderLines.insertIgnoreDuplicates(tx, next.lines().stream().filter(line -> !had.contains(line.lineId()))
            .map(line -> mapper.toRecord(next.id(), line)).toList());   // one multi-row statement
    List<OutboxMessage<?>> messages = events.toMessages(tx, next.events());
    if (!messages.isEmpty()) {
        outbox.publishAll(messages);                          // commits or rolls back with the order
    }
});
```

**2. Another entity's reaction is an outbox event, applied by its own handler.**

```java
// BAD shape: a direct call after commit; a failure loses the reaction and the request waits on it
orderRepository.save(order);
customerService.recordOrder(order.customerId());
emailProvider.send(order.email(), "Order placed");

// GOOD: the event is written on tx (above); a handler bean applies it in its own transaction
@Bean
OutboxHandler<OrderEvents.OrderPlaced> orderPlacedHandler(CustomerService customers) {
    return new ConsumerOutboxHandler<>(OrderEvents.ORDER_PLACED, customers::recordOrder);
}
```

**3. Never one transaction across two systems.** Which side the external work goes on depends on
what losing it costs.

Repeatable or harmless to orphan (an S3 upload): do it first, under a deterministic key, so a retry
overwrites the same object; until the commit nothing points at it.

```java
// BAD shape: the upload inside the transaction; a rollback leaves the object, the upload holds the lock
dsl.transaction(cfg -> {
    reportRepository.markReady(DSL.using(cfg), reportId);
    storage.upload(key, bytes);
});

// GOOD: InvoiceServiceImpl.rendered uploads first, then InvoiceRepositoryImpl.updateFinished
// moves the invoice and writes its event in one short transaction, guarded on status = 'rendering'
streamingStorage.upload(key, "application/pdf", invoicePdf);
invoiceRepository.updateFinished(invoiceMapper.toRendered(key, now), INVOICES.ID.eq(invoice.id()));
```

Must not be lost or done twice (a paid carrier label, an email): write the intent first in a
transaction, call the system with that row's id as its key or tag, record the result with a guarded
update, and let a reaper, a scheduled job that moves rows stuck past a timeout, fail or re-drive them.

```java
// GOOD: ShipmentRunner claims the label, then starts the paid job tagged with the label id
labels = shipmentRepository.insertLabelClaims(shipment.getId(), claims,
                parcels.stream().collect(Collectors.toMap(ParcelModel::id, ParcelModel::barcode)))
        .stream().map(labelMapper::toModel).toList();   // the exception above: the label and its link commit together
labelService.start(buying, parcelByBarcode.get(buying.barcode()).address());   // JobTag = label id
// the completion finds the label by its tag and calls updateFinished (guarded on 'buying');
// the reaper moves a label stuck in 'buying' past its timeout to 'failed' and never calls the carrier again
```

A message to a broker is the same as rule 2: an outbox event whose handler publishes it, keyed by the
aggregate id, with consumers that deduplicate by the event id (rule 15). Never a send inside or right
after the transaction.

## 1. Count the queries before you ship

For any endpoint that writes, list every statement it issues and justify each one. A review can often
halve the queries with no behaviour change. The ones that go are usually the same
shape of waste:

| Waste | What it looked like |
|-------|---------------------|
| Same row read twice | `findById(source)` to resolve, then `findByIdForUpdate(source)` to lock |
| N+1 | `findByOrderId` then one `findById` per returned row |
| Re-reading what you already have | `findByShipmentIdForUpdate(source)` a second time to ask "is it empty now?" |
| Statements a constraint made unreachable | a `DELETE` for duplicates a unique index already forbids |
| A read that exists only to build a response body | a rollup aggregate on every write |
| A read that only picks the rows to write | `findByStatusAndExpiresAtBefore` for ids, then `updateStatusByIds(ids, …)` in a loop, where one `UPDATE … WHERE status = 'reserved' AND expires_at < ?` does it |

If two queries touch the same row in one transaction, one of them is usually wrong.

## 1a. Find the existing query before proposing a new one

Before suggesting a new read, join or ownership check, search for one that already returns the
same rows, and reuse or extend it. Grep the repositories for the tables you need
(`join(ORDERS)`, `REFUNDS`, `INVOICES`) and read how the nearest service does the same check.

```
Proposed: a new read joining refund + invoice + order for the customer edit endpoint.
Already there: RefundRepository.findById returns the refund as a model, and
OrderRepository.findByIds returns the orders with their return dates.
The right change: call those two, and check ownership as the nearest service does.
```

Also check what the controller already hands you. Every customer refund endpoint receives a
context header that `@PreAuthorize` has verified; re-deriving the caller's company from the JWT is
an extra query that answers a question already answered.

## 2. Never use the injected `dsl` inside a caller's transaction

A repository method that participates in a transaction **takes `DSLContext tx`**. A method with no
`DSLContext` parameter runs on the injected `dsl` field — a different connection, outside the
transaction, seeing none of its uncommitted writes and covered by none of its locks.

```java
// BAD — inside dsl.transactionResult(...), this is a different connection
Optional<ShipmentsRecord> findById(String id);

// GOOD
Optional<ShipmentsRecord> findById(DSLContext tx, String id);
```

This is silent: it works until the transaction writes something the read needs to see.

## 3. Ownership is checked in Java. Soft-deletes are filtered in SQL

Two different rules, often confused.

- **Ownership** (`company_id` matches the caller) belongs in the **service**. Repositories stay
  generic: `findByOrderId(tx, orderId)`, not `findByOrderIdAndCompanyId(...)`.
- **Soft-delete** (`deleted_at IS NULL`) belongs in the **query**, including across joins. A caller
  that forgets the check leaks a deleted row into a response.

```java
return tx.select(SHIPMENTS.fields())
        .from(SHIPMENT_LINES)
        .join(SHIPMENTS).on(SHIPMENTS.ID.eq(SHIPMENT_LINES.SHIPMENT_ID))
        .where(SHIPMENT_LINES.ORDER_ID.eq(orderId))
        .and(SHIPMENTS.DELETED_AT.isNull())     // in the query
        .fetchInto(ShipmentsRecord.class);
// service: .filter(shipment -> companyId.equals(shipment.getCompanyId()))   <- ownership, in Java
```

The one sanctioned exception to the soft-delete filter is a query explicitly *about* deleted rows
(admin, audit, restore). Say so in the javadoc. And see rule 8 before you write one.

## 4. Repositories are CRUD. Name them by their key

`find*ById`, `findBy<Column>`, `insert`, `update`, `deleteById`. No domain verbs.

```java
void deleteById(DSLContext tx, String id, String mergedIntoShipmentId);   // keys on id
void moveOrders(...);                                                      // a domain verb; prefer updateShipmentIdByOrderIds
```

A method named for a business operation is a service method that ended up in the wrong class. The
decision (what changed, whether to write, what to log) lives in the service.

## 5. Don't return what nobody reads

`RETURNING` costs a round trip of materialised rows. Use it only when the caller uses the result.

```java
// BAD — the only caller discards this
.returning(SHIPMENT_LINES.ORDER_ID).fetch(SHIPMENT_LINES.ORDER_ID);

// GOOD
.execute();
```

Same for the method's return type: `void` is a fine contract.

## 6. Scope bulk updates by the owning FK, not just the natural key

```java
.where(SHIPMENT_LINES.SHIPMENT_ID.eq(sourceShipmentId))   // required
.and(SHIPMENT_LINES.ORDER_ID.in(orderIds))
```

Dropping the first line would drag other shipments' rows for the same order into the update.

## 7. Lock a set in one statement, in a deterministic order

```java
tx.selectFrom(SHIPMENTS)
        .where(SHIPMENTS.ID.in(ids))
        .and(SHIPMENTS.DELETED_AT.isNull())
        .orderBy(SHIPMENTS.ID)
        .forUpdate()
        .fetch();
```

Two transactions naming the same pair in opposite directions send the same `IN` set, so they get
the same plan and the same lock order and cannot deadlock on each other. Locking row-by-row from
application-sorted ids is one query per row for the same guarantee. Keep a two-thread test.

## 7a. Read then update the same row: the UPDATE carries what you read

A plain read (no lock) followed by an `UPDATE ... WHERE id = ?` is a race. Whatever the service
decided from the read (status, pointer, version) must be repeated in the `UPDATE`'s `WHERE`, so a
change in between makes the write a no-op instead of an overwrite. 0 rows (or a null `RETURNING`)
is the `409`.

Rule 7a is for a read whose result the service decides on. When the read only chooses which rows to
write, there is nothing to decide: put its `WHERE` on the `UPDATE` and drop the read. The `WHERE` is
then also the concurrency gate. No ids, no batches, no loop.

```java
// BAD: two methods and a loop to do one statement's work
batch = repo.findByStatusAndExpiresAtBefore(RESERVED, now, 500);
while (!batch.isEmpty()) { repo.updateStatusByIds(tx, ids(batch), EXPIRED, RESERVED, now); ... }

// GOOD
int expired = repo.updateStatusByStatusAndExpiresAtBefore(tx, RESERVED, EXPIRED, now, now);
```

```java
// BAD — the customer read SUBMITTED; if the shop accepts in between, this reopens a final decision
tx.update(ORDERS).set(ORDERS.STATUS, "DRAFT").where(ORDERS.ID.eq(orderId)).execute();

// GOOD — compare-and-set on the status that was read
tx.update(ORDERS).set(ORDERS.STATUS, "DRAFT")
        .where(ORDERS.ID.eq(orderId))
        .and(ORDERS.STATUS.eq(statusRead))
        .returning().fetchOne();   // null -> 409 "changed while you were editing"
```

Before shipping, check every write that follows an unlocked read of the same row. It needs this
guard, a lock (rule 7), or an `If-Match` version. When 0 rows has more than one possible cause
(row gone vs state changed), tell them apart with a read on the failure path only.

### 7b. One lock order across every path: shipments → lines → suggestions → moves

Rule 7 orders locks *within* a table. Across tables, every transaction that writes more than one of
these must take them in the same order, or two different endpoints deadlock each other:

```
accept (old):  UPDATE shipment_suggestions ... (row locked)  -> UPDATE shipments ... FOR UPDATE   (waits)
merge:         UPDATE shipments ... FOR UPDATE (locked)      -> UPDATE shipment_suggestions ...   (waits)
               -> ERROR: deadlock detected -> 500 for whoever Postgres aborts
```

The fix is
order, not retries: read the row you need **without a lock**, take the parent locks, then write the
child row with its version compare-and-set (`WHERE version = :expected`), which catches anything that
changed since the read. Check the compare-and-set before any "moved?" result, so the loser of a
version race answers `412`, not `409`.

- A path that touches only the child (dismiss a suggestion) can lock it directly: it never waits on a parent.
- Any new writer (the suggestion engine, a backfill) follows the same order.
- Every path that locks across tables gets a two-thread race test that loops (one run proves nothing).

## 8. A mutation returns `204` and an `ETag`, not a re-read

Returning the changed entity means re-reading it — and if the response type carries aggregates
(counts, rollups, status derived from joins), that is a full aggregate query on every write, for a
body most callers discard. Answer `204` with the new `ETag`; a caller that wants the entity re-reads it.

Don't add a `Location` header that echoes the request path. `Location` has no defined meaning on
`204` (RFC 9110 gives it semantics for `201` and `3xx`), and if the value is derivable from the URL
the caller just sent, it carries no information.

## 9. No retry semantics. A soft-deleted row is a `404`

Do not read tombstones to recognise a repeated request. It makes the endpoint reason about deleted
rows and ties the API contract to how long tombstones are kept. A repeated destructive call is
`404`; the client re-reads the target. If genuine idempotency is needed, that is an
`Idempotency-Key`, not a bespoke branch per destructive operation.

## 10. Migrations: one statement chain, not a procedure

Prefer a single `WITH` chain over a temp table plus a sequence of near-identical `UPDATE`s. If you
find yourself writing `FIRST_VALUE(...) OVER w` only to carry a value into a second statement, the
two statements want to be one CTE.

## 11. Adding a constraint: check the UPDATE paths, not just INSERT

A unique index was added to enforce one row per product per customer. A migration that applies cleanly
against existing data says nothing about the paths that move a row *into* the constrained state
later:

```
claim() sets customer_id per email. If one customer could claim two emails,
the second claim would UPDATE a row into a duplicate key -> unique violation.
It cannot: opening an account requires the customer's email, so one customer account
is one email by design. That had to be checked, not assumed.
```

Before adding any constraint, enumerate:

1. **Every `INSERT`** that could now collide — including test fixtures.
2. **Every `UPDATE` that moves a row into the constrained key space.** A partial index
   (`WHERE col IS NOT NULL`) is exactly where this bites: rows are created outside the index and
   *updated into* it later.
3. **Whether an accepted risk or ADR depends on the state you are forbidding.** Grep `.specs/` for
   it. If a ledger row says ACCEPTED-RISK for that exact state, the constraint reverses a decision
   and the ledger and ADR must be updated, not just the schema.
4. **Existing test fixtures.** Constraints fail fixtures at *setup*, so the failure points at the
   `given:` block rather than the behaviour under test.

A green migration on real data proves nothing about the transitions into the constrained state.

## 12. Verify against a real database, not by argument

Claims about what a constraint or query does are cheap. Start a throwaway Postgres, seed the exact
fixture, run the statement, read the result. "The duplicate-dropping `DELETE` is dead code" became
credible only when the test written to exercise it could no longer build its own fixture.

Read the *build result*, not the test-result XML. A suite that OOMs mid-run leaves XMLs full of
passing tests and reports `BUILD FAILED`.

## 13. Keep transactions short; nothing external inside

A transaction holds its locks until commit. Inside it: reads and writes on `tx`, nothing else.

- No HTTP call, email, Redis or cache eviction inside a transaction that can still roll back. Do the
  slow, non-database work first, then lock, write and commit; send side effects as outbox events
  written on `tx` (rule 15), never as a direct call after commit.
- No per-row loop of single inserts while holding a parent lock: one multi-row insert (in chunks) so
  the lock is held for one round trip, not N.
- A user-facing write that should not queue behind a long job sets a bound for itself:
  `SET LOCAL lock_timeout = '3s'` inside the transaction (never globally). `NOWAIT` fails at once;
  `SKIP LOCKED` is for work queues only, where skipping a row is correct.
- `idle_in_transaction_session_timeout` on the application role is the backstop for a transaction
  left open by a bug; it rolls the session back instead of holding locks and blocking vacuum.

## 14. The read that decides is inside the transaction

Whatever decides what to write (status, backend, "was it declined", "is it switched yet") is read
**inside** the transaction, as its first statement, with the lock the decision needs (`FOR SHARE` to
keep it from changing, `FOR UPDATE` to change it). A check on a read taken before the transaction is
a race: the state can change between the check and the commit. Taking the parent lock first keeps
the lock order of rule 7b.

### 14a. Which reads go on `tx`

A read goes on the transaction's `tx` when its answer decides a write in that same transaction; a
read that only answers a question runs on `dsl`, with no transaction.

```java
// The accept decides from the refund's status, so it reads it on tx, after the order lock.
dsl.transactionResult(configuration -> {
    DSLContext tx = DSL.using(configuration);
    OrdersRecord order = refundRepository.findOrderByRefundIdForShare(tx, refundId); // 1. lock
    RefundsRecord refund = refundRepository.findByIdForUpdate(tx, refundId);          // 2. decide
    return refundRepository.updateWhereStatus(tx, answered(refund), current);         // 3. write
});

// A GET answers a question: no transaction.
List<ParcelsRecord> rows = parcelRepository.findByShipmentId(shipmentId);
```

- **On `tx`, the answer still holds at the write.** The read runs after the lock and before the
  write on one connection, so nothing that takes the same lock can change it in between.
- **On `dsl` inside a transaction it is a second connection** (rule 2): it sees none of the
  transaction's own writes and is covered by none of its locks.
- **On `dsl` inside a transaction it also holds a second pool connection** while the first stays
  open. Under load every in-flight write needs two connections, and the pool can run dry with
  transactions waiting on each other.
- **An ownership or existence check that decides the write is a deciding read too**: read the owner
  (the shipment, the order) on `tx` after the parent lock, not before the transaction on `dsl`.
- Do not open a transaction for a read that writes nothing, or for one write whose deciding read needs no lock.
- Lock only for a race on one user's path that can really happen. Two different users clicking in the same few milliseconds is not a reason to make one of them wait: run without the lock and record the race as an accepted risk.

## 15. Outbox events and their consumers

- **Publish in the same transaction as the change**, on `tx`. The event exists if and only if the
  change committed.
- **Delivery is at-least-once.** Every consumer is idempotent: the dedup marker (event id) and the
  effect are written in **one** transaction. A separate "check, then apply" lets two workers both
  apply it; a marker written before the work drops the event if the work fails.
- **Dedup by the event's id, not the entity's.** Keying on `order_id` collapses real transitions into one.
  Keep markers at least as long as the longest retry or replay window.
- **Order is per aggregate, never global.** A state event carries the time it describes and the
  consumer keeps the newest (`WHERE excluded.occurred_at > occurred_at`); a fact event carries the
  values as they were and is placed by its own time. Do not rely on claim order.
- Keep processed and failed rows for a retention period (replay, audit); failed rows are visible,
  not deleted.
- **The outbox is plumbing, not domain.** The outbox library stores, claims, retries and backs off events;
  it knows no domain status, recipient or provider. What an event means (mark a receipt `sent`, pick a
  retry priority) lives in the handler and the service it calls.

  ```java
  // BAD — the relay knows about email
  if (event.type() == EMAIL && response.status() == 429) { receipt.setStatus(FAILED); }

  // GOOD — the handler returns a generic result; the service owns the domain status
  if (response.canPass()) {
      return HandlerResult.retry(response.reason());
  }
  return response.isRefused() ? HandlerResult.fail(response.reason()) : HandlerResult.done();
  ```

- **An email is one event per recipient.** A failure that can pass (a rate limit, a payment or quota block, a provider
  5xx, no response) is `HandlerResult.retry` with exponential backoff over up to 2 days. A refusal that cannot pass, or
  the last attempt, is `HandlerResult.fail`, with the failure recorded. The event id goes to the provider with the
  message, and before a resend the handler asks whether that event's email was already accepted.

  ```java
  // BAD: called in the request; one failure marks the receipt FAILED and nothing retries it
  receipts.forEach(r -> emailProvider.send(r));
  // GOOD: one event per recipient, all written in the transaction by one call
  outboxPublisher.publishAll(receipts.stream().map(r -> toReceiptEmail(tx, r)).toList());
  ```

## 16. Online migrations

A migration runs against live traffic. A queued exclusive lock blocks every query behind it.

- Start DDL with a short `lock_timeout` (2–5 s) so a busy table fails the migration fast instead of
  freezing the app; rerun it.
- Indexes on populated tables: `CREATE INDEX CONCURRENTLY`. It cannot run inside a transaction (in
  Flyway, its own non-transactional migration), and a failed build leaves an `INVALID` index to drop.
- New constraints on existing rows: `ADD CONSTRAINT … NOT VALID`, then `VALIDATE CONSTRAINT` in a
  later step (it takes a lighter lock). Rule 11 still applies.
- `ADD COLUMN` with a constant default is metadata-only; a volatile default (`now()`,
  `gen_random_uuid()`) rewrites the table.
- Risky shape changes are expand → migrate → contract across separate PRs: add the new shape,
  move the code, remove the old shape last.
- A spec change only adds: what it replaces stays, marked `deprecated: true`. The code reads and writes both shapes until
  the data has moved, and falls back to the old one when the new is missing.
- A value every row starts with is never filled in on read or spend. The migration that adds it gives it to existing rows
  (a backfill or a seeded row). A column default, or the write that creates the row, gives it to new ones.
  BAD: `if (!ledger.hasWelcomePoints(customer)) ledger.insert(welcomePoints(customer));`
  GOOD: the migration inserts the welcome points for each existing customer, customer creation inserts them for a new one, and
  the spend path only reads the balance.

## 17. SQLite in Durable Objects: rows are the bill

- Every index on a table is another row written on each insert, and on each update of an indexed
  column. Index what is read on a hot path; keep frequently updated columns out of indexes. A
  compound index `(a, b)` also serves lookups on `a`; a partial index (`WHERE …`) costs nothing for
  rows outside it.
- A query's cost is the rows it scans, not the rows it returns: bound scans (a window, a cursor, a
  `LIMIT` the index can satisfy) and assert rows read and written in a test (rule 12) when a change
  claims to save them.
- No storage calls started in parallel (`Promise.all`) from one event; they are not covered by the
  input gate.

## 18. No subqueries: join, `DISTINCT ON`, `UPDATE … FROM`

A subquery (`EXISTS`/`IN (SELECT …)`, derived table, `asTable`, scalar subselect) hides a second query
inside the first and is the form AI-written SQL reaches for first. Use the flat form.

```java
// BAD — nested select to find each email's latest invitation
dsl.selectFrom(INVITATIONS)
   .where(INVITATIONS.ID.in(select(max(i2.ID)).from(i2).groupBy(i2.EMAIL)))

// GOOD — one plain query, newest row per email
dsl.selectDistinctOn(INVITATIONS.EMAIL).from(INVITATIONS)
   .orderBy(INVITATIONS.EMAIL, INVITATIONS.CREATED_AT.desc())
```

Expiring duplicates: `UPDATE … FROM` a self-join, not `WHERE id IN (SELECT …)`. Filter before picking the
latest row only when the filter cannot change which row is latest.

## 19. Locks: only for a race that can happen, the weakest one that works

No explicit lock by default. Under Read Committed, an `UPDATE` or `DELETE` that meets a row a
concurrent transaction changed waits for it, then re-evaluates its `WHERE` on the new row version
([PostgreSQL 13.2.1](https://www.postgresql.org/docs/current/transaction-iso.html)), so most
races are settled by the write itself. Reach for these first, in this order:

1. **A guarded write** (rule 7a): `UPDATE ... WHERE id = ? AND status = :read`. The loser writes 0
   rows and answers `409` or a no-op. No lock, no wait.
2. **A constraint**: a unique index with `INSERT ... ON CONFLICT DO NOTHING` (rule 11) for "only one".
3. **An explicit row lock** (`SELECT ... FOR ...`), only when:
   - the decision reads one row and writes another, a concurrent change to the read row would make
     the write wrong, and a real path produces that change (name its steps);
   - several rows must change together and no single guard can say it (claiming a shipment and its line);
   - a work queue: `FOR UPDATE SKIP LOCKED`, so workers skip each other's rows.

Not a reason to lock: two different people acting on the same thing within the same few
milliseconds, when the rare wrong order is acceptable. Run without the lock and record the race in
the PR as an accepted risk. A user's main action (the customer's Place order) never waits on a lock another
user's action holds.

**Which lock** ([PostgreSQL 13.3.2](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS)):
the weakest mode that blocks the change you fear.

| You need | Lock | Blocks |
|---|---|---|
| the row to keep existing | `FOR KEY SHARE` | `DELETE`, key changes |
| its values unchanged until commit | `FOR SHARE` | `UPDATE`, `DELETE` |
| to update it yourself | `FOR NO KEY UPDATE` | other updates and share locks, not inserts of child rows |
| to delete it or change a key column | `FOR UPDATE` | everything, including foreign-key inserts that reference it |

Prefer `FOR NO KEY UPDATE` over `FOR UPDATE` for a row you will only update: `FOR UPDATE` also makes
every insert of a row that references it (a payment on an order) wait.

When you do lock:
- **Strongest mode first.** "The first lock acquired on an object in a transaction is the most
  restrictive mode that will be needed for that object", so a share lock is never upgraded into a
  deadlock (PostgreSQL 13.3.4).
- **One order across paths** (rule 7b) and **short transactions** (rule 13), with
  `SET LOCAL lock_timeout` on user-facing writes.
- **The app runs Read Committed.** Under Repeatable Read or Serializable a lock taken after the snapshot
  can miss committed changes, and the docs say a `SELECT ... FOR UPDATE` alone does not stop a
  concurrent update there ([PostgreSQL 13.4](https://www.postgresql.org/docs/current/applevel-consistency.html)).

**A PR that adds a lock says** which race it closes (the steps), how often it can happen, what goes
wrong without it, and why a guarded write or a constraint cannot do it. A looped two-thread test
proves it (rule 7b).

## 20. Allowed values live in the enum, not in a CHECK

A status or enum column has no `CHECK (col IN (...))`. In an online migration (rule 16) that
changes a column's values, drop its CHECK instead of widening it.

## 21. Filter by the leading column of the index

Postgres 16 and 17 use a B-tree index well only when the filter includes its leading column. A filter on a later column
alone scans the whole index or table. When the caller holds the owning id, pass it in.

```java
// BAD: the unique index is (order_id, product_id, version), so this reads the whole table
.where(ORDER_VERSION_LINES.PRODUCT_ID.in(productIds))
// GOOD: the filter includes the leading column
.where(ORDER_VERSION_LINES.ORDER_ID.in(orderIds))
.and(ORDER_VERSION_LINES.PRODUCT_ID.in(productIds))
```

Check with `EXPLAIN (ANALYZE)` on a table of production size (rule 12).

## 22. A data migration touches only the rows that change

Time a data migration on production-sized data. Filter or copy a value in place instead of taking it apart and rebuilding
it, and guard the write with `IS DISTINCT FROM` so a rerun writes nothing.

```sql
-- BAD: explodes the items into rows and rebuilds each one
FROM order_groups g CROSS JOIN LATERAL jsonb_array_elements(g.items) WITH ORDINALITY e(item, ord)
-- GOOD: filters the stored array in place
jsonb_path_query_array(g.items, '$[*] ? (@.description like_regex "\\S")')
```

## 23. Access rows commit with the entity they open

The repository that creates an entity also writes its access rows, in the same transaction. A separate writer called after
the commit can fail on its own, and then nobody the entity was shared with can open it. Those rows belong to the entity's
own aggregate, so this is not a write to another one (rule 0). An order has no owner row: its owner is
`orders.customer_id`.

```java
// BAD: the participants are written after the orders committed
List<OrdersRecord> inserted = dsl.transactionResult(ctx -> orders.insertIgnoreDuplicates(ctx.dsl(), rows));
participantWriter.write(inserted);
// GOOD: both in one transaction
dsl.transaction(ctx -> {
    List<OrdersRecord> inserted = orders.insertIgnoreDuplicates(ctx.dsl(), rows);
    orders.insertParticipantsIgnoreDuplicates(ctx.dsl(), mapper.toParticipants(inserted, now));
});
```

## 24. A repository returns records, not pairs

No `Record2`, `Record3` or `Map.Entry` pairing a record with a column of another table. Read the second value from its own
entity's repository, by its key.

```java
// BAD
Result<Record2<RefundsRecord, OffsetDateTime>> findPageWithReturnDate(...);
// GOOD
List<RefundsRecord> findPage(...);
Map<String, OrdersRecord> orders = orderRepository.findByIds(orderIds, ORDERS.DELETED_AT.isNull());
```
