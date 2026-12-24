# Transfer standards

What a robust transfer service does, on top of the ledger rules in `references/ledger.md`. In design, go through both
tables: a row the task asks for becomes a requirement, a row it leaves open becomes a question or an assumption, and
the rest is one line under "left out". Build only the rows that became requirements.

## Always

| Risk | Do |
|---|---|
| The same request arrives twice | A key unique per account and operation. Same body: the first transfer. Other body: refuse |
| The same bank event arrives twice | The bank and its event id are one unique key, inserted in the same transaction as its effect. Lock the transfer and find the id first: the same event again is skipped, and an id used for something else is refused. Two banks can use the same id |
| Events arrive out of order | Each state accepts or refuses each event. An early one that is still true is remembered, not lost |
| Two requests spend the same money | Lock the account row, then check available, then write |
| Two transfers block each other | Take locks in one order everywhere: the quote or the transfer, then accounts by id, or balances by account and currency |
| An event can never apply | Refuse it with its own error and change nothing. Log it: a person may need to look |
| A bank speaks its own language | One request type per bank turns its fields and statuses into our own event, at the edge. Several statuses can mean one event, and a step such as `PROCESSING` means none: accept it and change nothing. Refuse a status that is not known, so a money event is never lost in silence |
| One bank reports on another bank's transfer | Store the bank when the route is picked. Check it before the event is recorded, and answer `404` to any other bank |
| Bad input | Refuse zero, a negative amount, a part of a cent, unknown accounts and the wrong currency. Set a highest amount that fits the column, also after the fee and conversion. In an integer type, an amount plus its fee can overflow to a negative number and pass the balance check |

## When the task asks for it

| Feature | Do | Ask first |
|---|---|---|
| Between two of our accounts | The same request, service and table as a transfer through a bank. The create method picks the route from the kind of receiver, not the caller. Both start in the same state. After that each route has its own typed states, so a bank event cannot reach a transfer inside. An account id of ours that does not exist is `404`, never sent to a bank as a name. One entry on each, no clearing account. With nobody to wait for, it needs no hold: one `MOVE` changes posted on both. Lock both accounts, by id. Refuse the same account twice | Can the receiver spend it at once? |
| Fee | One more entry, on our own `fee_income_<currency>` account, in the `HOLD`, `POST` and `CANCEL`. Check available against amount plus fee. The share is a setting, checked at start-up, never a constant in code. Store the fee with the price, so a new share leaves old transfers alone | Who pays it, and does a return give it back? |
| Someone outside receives it | Store name, account number and bank (a BIC), and an optional message of at most 140 characters. The receiver is a sealed type: our account, by id, or someone outside. The kind decides the route, never the start of a text | Which details does the bank need? |
| Who sends it | The account stores the name and address of its holder; banks check both for fraud and sanctions. The caller sends only the account id. Never log them | Is there a customer record already? |
| Why it failed | Take the ISO 20022 reason code from the bank event and store only the code. Copy the lists in `assets/iso20022/` of this skill into the project's resources, one for rejections and one for returns, read them once at start-up and keep them in memory. Accept a code that is not in the list: it must not stop the event | Does the bank send ISO codes or its own? |
| Tracking through every bank | The transfer id is a version 4 UUID without a prefix, the format of the ISO 20022 UETR, and goes to the bank as the reference | |
| Payment date | Optional; without one, it is today. A repeat without a date matches the stored one, also on the next day. Refuse a date that has passed or is too far ahead. A later date holds the money at once, as `SCHEDULED`. A job finds what is due and sends each one in its own transaction, under the row lock, only when it is still `SCHEDULED`. Inside, `CANCEL` the hold and `MOVE` in one transaction. The bank cannot report on it before it is sent | Hold now or on the day? Whose midnight? Who carries the rate? |
| Currency conversion | Two ledger transactions with the same transfer id, saved together, one per currency, through our own `fx_<currency>` accounts. Read the rate through its own service, with the source behind an interface: a file now, a provider later. Read it before the database transaction opens. Round once, and make no entry for a side that rounds to zero. Through a bank, hold and post both transactions, with clearing in the received currency | Who sets the rate, how to round, and which rate a return uses? |
| Several currencies in one account | One `balances` row per account and currency, unique together, with its own posted and held. Lock that row, not the account, in order of account and then currency. The sender names the currency it sends, and one it does not hold is `422`. A receiver with one currency gets that one; with several, the one that was sent, unless the request names another. Within one account, only another currency is allowed: that is an exchange, with the same quote and ledger transactions. The idempotency key stays per account, and another currency under the same key is refused | Who opens a balance in a new currency? What if the receiver does not hold the one that arrives? |
| One very busy balance | Payments from one balance wait for its lock; others do not. Our own accounts store no balance, see `references/ledger.md`. For a wallet, measure first. Then let money that comes in skip the lock and be added up later, and split the balance over several rows, each with part of the money | How many payments per second on one balance? |
| A price that moves, such as an exchange rate | A quote is a resource of its own, with its own table and endpoint, not a first status of the transfer. `POST /quotes` stores what was asked for, fee, rate, both amounts and an expiry. It never changes and moves no money. `POST /transfers` takes the quote id, on each route, uses the stored price, checks the balance for amount plus fee, and moves or holds the money. One transfer per quote: `quote_id` is unique, so it is the key of that request, and a repeat returns the same transfer. Lock the quote, look for its transfer, then check the expiry. The idempotency key belongs on `POST /quotes` | How long does a price stay fixed? |
| A rate that moves before a later payment date | Keep the price of the quote, or let the sender give a limit in percent. With a limit, read the rate on the day, before the row is locked. Within the limit, send at that rate. When it fell by more, send nothing, `CANCEL` the whole hold with the fee, and store a final `CANCELLED` with the reason. A better rate never cancels. Until the day, hold only the sender's currency: the other amount is not known yet. No rate on the day means wait, not send. Store the rate that was used on the transfer; the quote keeps the promised one. Make the limit for senders who give none a setting, and show the limit that applies in the quote | Who carries the risk? Cancel, or ask the sender again? |
| Settled for less than the hold | `POST` the smaller amount. It resolves the whole hold, so the rest is available again. Refuse more than the hold | Can the rest settle later? |
| Partial return or refund | A `REVERSE` of each original ledger transaction, with `resolves_id` pointing at it, not a new kind of movement. One original can then have several, so keep `resolves_id` unique only where a thing is resolved once. A `refunds` row keeps the amount and a key unique per transfer: two equal refunds can both be meant. Under the transfer's lock, refuse a total above the amount | Is part of the fee returned? What if the receiver has spent it? |
| Hold that expires | A job writes a `CANCEL`. Only when the bank cannot still settle it | After how long? |
| Limit per day | Add up today's holds under the account's lock, after the key lookup, so a retry is not refused | Whose midnight? Do rejected transfers count? |
| We call the bank | Commit the transfer and an outbox row together. A worker sends it, with the transfer id as the bank's key, and never inside a transaction | Does the bank accept a key? |
| The bank does not answer | A timeout is not a failure. Keep the hold, retry with the same key, then ask the bank for the status. Never cancel on a guess | How long before a person looks? |
| Bank events over the internet | Check the signature on the raw body before reading it | Which scheme and secret? |
| Matching the bank's statement | Compare it with the `POST` and `REVERSE` entries on clearing, by bank reference. Report each difference; correct it with a new ledger transaction | How often, and who acts on it? |

## Example: 100.00 USD to 92.00 EUR, with a 2.00 USD fee

| Ledger transaction | Entries | Sum |
|---|---|---|
| USD | `acc_usd` -102.00, `fx_USD` +100.00, `fee_income_USD` +2.00 | 0 |
| EUR | `fx_EUR` -92.00, `acc_eur` +92.00 | 0 |

- BAD: one ledger transaction with -100 USD and +92 EUR. It does not add up to zero, so the check has to be weakened.
- GOOD: two, one per currency. Every ledger check stays as it is.

`fx_<currency>` and `fee_income_<currency>` are shared accounts like clearing: do not store or lock their balance. They
exist only in the ledger, and the API answers `404` for them, so nobody can send money from or to them.

## Example: refund a converted transfer in parts

Rounding each part alone loses cents. Round the running total, and return the difference:
`returned = floor(received * refundedAfter / amount) - floor(received * refundedBefore / amount)`.

For 333 USD cents that became 306 EUR cents, refunded as 1, 110 and 222:

| Refund | Refunded so far | BAD: each part alone | GOOD: running total | Returned |
|---|---|---|---|---|
| 1 | 1 | 0 | 0 | 0 |
| 110 | 111 | 101 | 102 | 102 |
| 222 | 333 | 204 | 306 | 204 |
| Total | | 305, a cent is lost | | 306 |

## Example: two banks, one event

- BAD: `/bank-events` takes our own `{"eventId","transferId","type"}`. No real bank sends that, and a second bank means
  an `if` in the service.
- GOOD: `NorthBankEventRequest.toEvent()` maps `COMPLETED` to `SETTLED`, `DECLINED` and `CANCELLED` to `REJECTED`, and
  `PROCESSING` to nothing. A new bank is a new request type and its address. The states and the ledger do not change.

## Tests for each feature

The ledger checks run after every test. Add the exact amount on each account, the limit itself (the last allowed value
and one more), the same request twice, and two at the same moment.

## Sources

TigerBeetle: [currency exchange](https://docs.tigerbeetle.com/coding/recipes/currency-exchange/), [partial post and
expiry](https://docs.tigerbeetle.com/coding/two-phase-transfers/), [several
entries](https://docs.tigerbeetle.com/coding/recipes/multi-debit-credit-transfers/). Stripe: [repeated
requests](https://docs.stripe.com/api/idempotent_requests), [unknown
outcomes](https://docs.stripe.com/error-low-level), [webhooks](https://docs.stripe.com/webhooks),
[refunds](https://docs.stripe.com/refunds), [quotes that end when the rate
moves](https://docs.stripe.com/payments/currencies/localize-prices/fx-quotes-api.md). Wise: [a rate that drops
5%](https://wise.com/help/articles/2448203/whats-a-guaranteed-rate), [a quote before the
transfer](https://docs.wise.com/api-docs/api-reference/quote), [one
balance per currency](https://docs.wise.com/api-docs/api-reference/balance). Airwallex: [a transfer that names its
quote](https://www.airwallex.com/docs/payouts/transfers/create-a-transfer.md). [PostgreSQL: lock
order](https://www.postgresql.org/docs/current/explicit-locking.html). [AWS: transactional
outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html). The
rows on daily limits, on a very busy balance and on matching the bank's statement have no source here: research
them when they are asked.
