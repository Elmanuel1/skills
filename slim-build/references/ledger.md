# Money goes through a ledger

Use this when the system holds, moves, refunds or returns money. A report that only adds up amounts does not need it.

## Rules

1. **Every change is a ledger transaction, holds included.** No code changes a balance without writing one.
2. **Its entries add up to zero.** Money that leaves one account arrives in another. The other side of a bank transfer
   is an account of our own, such as `bank_clearing`. One currency per ledger transaction.
3. **Nothing is edited or deleted.** A mistake, a return or a refund is a new ledger transaction that points at the
   first.
4. **A hold has two phases.** `HOLD` reserves the money. Later, one `POST` or one `CANCEL` resolves it, never both.
   It has the accounts and the currency of its hold, and never a larger amount. Build it from the stored hold, not from
   the bank's event.
5. **Available = posted - held.** Check it when the hold is made, under the account's lock. Held counts only the money
   that leaves: money on its way to an account changes nothing there before the `POST`.
6. **A stored balance is a copy.** `LedgerService` alone changes it, in the same database transaction as the entries:
   it calls `AccountService.save(tx, account)`, and nothing else does. A test adds up the entries and compares. Do not
   store or lock a balance for a shared account such as `bank_clearing`: every transfer would queue on it. Add up its
   entries when it is needed. "Which accounts store a balance" below has the choice.
7. **One database transaction covers the business record and the ledger.** Open it as a visible block in the service
   method that does both, and pass the open transaction (`references/typed-states.md`) to each write. Test that a
   failure in the second write leaves nothing of the first.

## Tables

```sql
ledger_transactions (id, transfer_id, kind, resolves_id REFERENCES ledger_transactions,
                     settled_hold_id UNIQUE REFERENCES ledger_transactions, created_at)
ledger_entries      (id, ledger_transaction_id, account_id, amount NOT NULL, currency NOT NULL)   -- insert only
```

`resolves_id` names what a transaction settles or undoes. A `POST` or `CANCEL` writes the hold in `settled_hold_id`
too, so the database refuses a second one. A post can have several refunds: keep their sum within it under the
transfer's lock. Fees, conversion, partial amounts and the other transfer features are in `references/transfers.md`.

## Example: a 10.00 transfer from `acc_1`

| Step | Kind | Resolves | Entries | Posted | Held | Available |
|---|---|---|---|---|---|---|
| Start | | | | 100.00 | 0 | 100.00 |
| Created | `HOLD` | | `acc_1` -10.00, `bank_clearing` +10.00 | 100.00 | 10.00 | 90.00 |
| Bank settles | `POST` | the hold | `acc_1` -10.00, `bank_clearing` +10.00 | 90.00 | 0 | 90.00 |
| Bank returns it | `REVERSE` | the post | `acc_1` +10.00, `bank_clearing` -10.00 | 100.00 | 0 | 100.00 |
| Or: bank rejects | `CANCEL` | the hold | `acc_1` +10.00, `bank_clearing` -10.00 | 100.00 | 0 | 100.00 |

A move that is final at once, with no bank to wait for, is one `MOVE` and no hold. Only `POST`, `MOVE` and `REVERSE`
entries count towards posted. Unresolved `HOLD` entries count towards held.

BAD: the hold is a number changed on the account. Nothing records why, and nothing can check it.

```java
transfers.insert(transfer);
accounts.save(account.hold(order), List.of());
```

GOOD: the hold is a balanced record, and the ledger owns the balance.

```java
public Transfer create(String idempotencyKey, TransferOrder order) {
    return database.inTransaction(tx -> {   // all of this is saved, or none of it
        ...
        transfers.insert(tx, transfer);
        ledger.record(tx, LedgerTransaction.hold(transfer));   // checks available, writes the entries, updates the balance
        return transfer;
    });
}
```

`LedgerTransaction` refuses entries that do not add up to zero, so an unbalanced one cannot be built.

## Tests

Three checks run after every API test, in a shared `cleanup()`, and after each step of the ledger's own tests:

1. All entries in the ledger add up to exactly zero, per currency.
2. Each ledger transaction has at least two entries, in one currency, that add up to zero.
3. Each stored balance equals its entries. Posted is the opening balance plus `POST`, `MOVE` and `REVERSE`; held is the
   holds that nothing resolves.

```sql
-- Checks 1 and 2: each must return no rows.
SELECT currency FROM ledger_entries GROUP BY currency HAVING SUM(amount) <> 0;

SELECT t.id FROM ledger_transactions t LEFT JOIN ledger_entries e ON e.ledger_transaction_id = t.id
GROUP BY t.id HAVING COUNT(e.amount) < 2 OR COUNT(e.amount) <> COUNT(*) OR COUNT(e.currency) <> COUNT(*)
    OR SUM(e.amount) <> 0 OR COUNT(DISTINCT e.currency) <> 1;
```

Also test:

- Every kind balances to zero, and an unbalanced one is refused.
- Many holds at the same moment never pass the available balance.
- A hold is resolved once, also when two events arrive at the same moment.

## Which accounts store a balance

Ask one thing: must a payment check the money first?

| Account | Balance | Why |
|---|---|---|
| A wallet | Stored, changed under its row lock in the same transaction | It can run out, so payments must take turns |
| Our own: clearing, fees, exchange | Entries only, no lock | It is never refused, and every payment touches it |
| Our own, and its balance is read often | Entries, plus a saved total | Adding up the whole history gets slow |

A saved total has the account, the currency, the total and the last entry it counted. A job moves it forward.

`balance = saved total (3.50, up to entry 3) + newer entries (1.00 + 0.25) = 4.75`

- Entry ids are given out before the commit, so a lower id can appear later. Move the total only up to a point where
  every earlier transaction has finished, or that entry is never counted.
- Never decide on a wallet's payment from a saved total and newer entries without a lock: two payments would both see
  the same money.
- Compare stored balances and saved totals with their entries regularly while the service runs, not only in tests.
- Build the saved total only when something reads that balance often.

A database made for ledgers can avoid row locks: TigerBeetle applies transfers one after another on one core, in
batches, with the balance logic inside the database. On PostgreSQL, keep the lock short: no network call while it is held.

## Sources

[TigerBeetle: two-phase transfers](https://docs.tigerbeetle.com/coding/two-phase-transfers/) and
[debit and credit](https://docs.tigerbeetle.com/concepts/debit-credit/),
[Modern Treasury: transaction status](https://docs.moderntreasury.com/ledgers/docs/transaction-status-and-balances),
[Square: Books](https://developer.squareup.com/blog/books-an-immutable-double-entry-accounting-database-service/),
[Stripe: Ledger](https://stripe.dev/blog/ledger-stripe-system-for-tracking-and-validating-money-movement),
[Modern Treasury: cached balances, updated with the entry or later](https://www.moderntreasury.com/journal/how-to-scale-a-ledger-part-vi),
[TigerBeetle: busy accounts](https://docs.tigerbeetle.com/concepts/oltp/) and
[one core, in batches](https://docs.tigerbeetle.com/concepts/performance/). No source states the split between wallets and
our own accounts as one rule: it follows from these.
