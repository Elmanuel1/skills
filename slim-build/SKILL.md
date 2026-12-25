---
name: slim-build
description: Write the code and its tests for an approved small plan, one working slice at a time, in any language. Holds the code design, testing, data and SQL rules to follow while writing. Use when building or fixing a slice of a small or timed task, or when writing its tests.
---

# Slim build

For each slice: write a test for the requirement, write the least code that passes it, run the tests, clean the design,
commit. Do not start the next slice on a red test.

**Code quality comes before more features.** Read [code quality](references/code-quality.md) before the first slice:
the structure for the problem and SOLID as checks. Answer its "After each slice" questions before every commit. When
time is short, drop an optional slice, not the clean-up.

A new Spring Boot project in Java starts with the `springboot-setup` skill, which turns the build checks
on. Report it when it says that the commit hook is not active.

Run only the slice's own tests while writing it. Before the commit, and after the clean-up, the whole test suite runs
once: by the commit hook when it runs the full build, otherwise by you. Plan the next slice while it runs.

## Code

1. **Search first.** Use what the starter code or standard library already has before writing a helper.
2. **Names say what a thing means**, and one concept keeps one name in every layer. No `data`, `info` or `process`. A
   stranger follows a method from its names alone: see "Write it to be read" in
   [code quality](references/code-quality.md).
3. **Flat control flow.** Return early. No nested `if`, and no `else` after a return.
4. **Rules live with the data they read.** `invoice.isOverdue(today)`, not a helper that takes an invoice apart.
5. **Pure core, thin edges.** Reading files, printing, HTTP and the clock stay at the edge. Logic takes values and
   returns values, and does not change its inputs.
6. **Make wrong states hard to build.** Group values that travel together. Use an enum or a tagged union, not strings
   and nullable fields that must agree. When some moves between states are illegal, give each state its own
   [type](references/typed-states.md).
7. **No method that is used just once in its own class**, whatever its visibility. Write its lines in the caller, and
   extract it when a second caller appears. Do not make it public, or move it to a new class, only to get past this.
   Methods that an interface or a framework needs are fine.
8. **Small files, one reason to change.** Every service and repository is an interface with a hidden implementation.
   Add any other interface only for a second implementation or an outside system.
9. **A service uses exactly one repository, its own entity's.** `TransferService` takes `TransferRepository` and
   `AccountService`, never `AccountRepository`. Its public methods are whole actions, not steps.
10. **Comment only the why** that the code cannot show.

## Data

- Parse and validate once, at the edge, into typed values. The core never sees raw input.
- Bad input is reported with the record and the reason. Never swallow an error or silently skip a record.
- Money is a decimal type (`BigDecimal`), never a float. Use integer minor units when the task sends them. Keep the
  currency with the amount, as an enum that knows its number of decimals (USD 2, JPY 0, KWD 3), never as text. The
  currency sets the decimals where an amount enters, is read or is rounded, because `equals` sees 10.5 and 10.50 as
  different; compare with `compareTo`. Refuse an amount with too many decimals. Size the column for the currency with
  the most: `DECIMAL(19, 3)`.
- When the system holds or moves money, follow the [ledger rules](references/ledger.md): balanced entries, never
  edited, holds included. For transfers and payments, also follow the [transfer standards](references/transfers.md).
- Times carry a zone. Pass "now" in as a value.
- Build a map once instead of scanning a list inside a loop. Give sorted output a tie-breaker so runs are repeatable.

## SQL, when there is a database

- No query inside a loop. Bind parameters; never build SQL from strings.
- One transaction per business change, short, with no network call inside. Open it as a visible block, and make every
  method that locks or writes take the [open transaction](references/typed-states.md) as a parameter. A single
  insert that nothing else must be saved with needs no block: one statement is already saved whole or not at all.
- An `UPDATE` that follows a read repeats what was read in its `WHERE`; 0 matched rows means someone else changed it. A
  row locked by that read needs no repeat.
- An idempotency key is unique per caller and operation: two callers can pick the same one. Take the caller from its
  login, or from the account it acts on when there is no login. The task's own words win: when it refuses the same key
  with any other body, and the account is in the body, the key is unique for the whole operation. When the lock does
  not cover every request with that key, catch the duplicate-key error from the insert and answer with the refusal, not
  `500`. Compare the amount, currency and the rest of the body, and refuse a mismatch; do not put them in the key, or a
  changed retry acts twice. Example: `acc_1` and `acc_2` both send key `inv-7` to `POST /transfers`: two transfers.
  `acc_1` sends `inv-7` to `POST /refunds`: a refund, not a replay of the transfer. `acc_1` repeats `inv-7` on `POST
  /transfers`: the first transfer comes back. In SQL, without a login: `UNIQUE (account_id, idempotency_key)` on
  `transfers`, and the same on `refunds`. With a login: `UNIQUE (caller_id, idempotency_key)`, because two people can
  share an account.
- A repository has a `find` that returns the record, never an `exists` that says yes or no: the rule that reads the
  record then stays in the model, not hidden in the SQL.
- Save a new record with a plain `insert`. The unique constraint refuses a duplicate, and the repository turns that
  error into a named exception. When a repeat must get the first answer, find the record before the insert, under a
  lock that both requests take: PostgreSQL refuses every other statement of a transaction after a failed insert.
  - BAD: `if (!events.insertIfNew(tx, event) && !events.exists(event)) { throw ... }`, with `ON CONFLICT DO NOTHING`.
  - GOOD: lock the transfer, `events.findByBankAndEventId(bank, id)`. Found: the model checks that it is the same
    event, and the service skips it. Not found: `events.insert(tx, event)`, which throws when another transfer just
    used the id.
- Let constraints hold the invariants: unique, foreign key, not null. Index what is filtered and joined on.

## Tests

- Test behaviour through the public function, one requirement per test, named for what it proves: `reports a
  transaction whose account is unknown`.
- Cover the normal case, each branch, the boundary (empty, one, tie, exact limit) and the bad input from the plan.
- Use small hand-written data whose right answer is obvious. Assert the whole result, not only that it exists.
- Mock only what leaves the process. No sleeps, no real clock, no network.
- Check at least one answer on the real data against a value worked out separately, with `jq` or a short script over
  the raw data. `curl` gets the service's answer; it is not the second value.

## When the code resists

Stop if a change needs a pass-through wrapper (a service between a controller and a repository is not one), the same
fix in two places, or a special case per type. Say what the
root cause is in one line, fix the design if it is quick, and otherwise tell the user before working around it.
