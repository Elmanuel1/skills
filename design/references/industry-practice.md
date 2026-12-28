# Industry practice before design

Before proposing a design, find how established companies solve the same problem, and start from that pattern. A
design that departs from it states why, in one line, in `decisions.md`.

**Industry practice** means the way large, mature systems handle a problem: the providers we integrate with (Stripe,
AWS, Google, Cloudflare), their published guides, and the engineering writing of companies running the same thing at
scale (the Google SRE books, Stripe's and Shopify's engineering blogs, AWS Builders' Library).

## Quickstart

1. Name the problem in general terms, not ours: "usage billing at period end", "retrying a call to a payment
   provider", "protecting a client from a failing dependency".
2. Find the standard pattern for it. Read the provider's own docs first (how Stripe says to bill usage, how AWS says
   to retry). Use WebSearch for engineering writing when the docs don't settle it.
3. Write it in the plan under **Industry practice**: the pattern in two or three lines, where it comes from (a link),
   and how our design follows it or where it departs and why.
4. Present that section to the user with the design, before the plan of PRs.

## What to check the pattern against

| Question | Common standard answer |
|---|---|
| Who is the source of truth? | Our own ledger or table; the provider is the delivery channel, synced from it |
| When is the record final? | Closed once at period end (a month, a run), then never rebuilt |
| How is it delivered to the provider? | An outbox event written with the closing write, sent by a handler with idempotency keys |
| How are failures retried? | The outbox's backoff with jitter, inside the provider's idempotency window; a dead letter after the last try |
| What runs on a schedule? | Only the period close; no job that re-reads or rewrites closed periods |
| How does a client survive a failing dependency? | Deadlines, bounded retries with backoff, a circuit breaker |

## Example

BAD: "A job runs every night, re-reads last month's account purchases, and adds any line missing from the Stripe draft,
looking up each line's metadata to avoid duplicates." The job is the source of truth, rebuilds a closed month daily,
and its correctness depends on reading state back from Stripe.

GOOD: "On the 1st, one transaction closes each customer's month: it inserts the invoice row and an outbox
event. The month's lines are that customer's account purchases. The handler creates the Stripe draft, adds the lines and
finalizes, each call keyed; the outbox retries within Stripe's 24-hour idempotency window. Nothing touches a closed
month again. (Stripe Billing closes and then collects the same way.)"

## Review checklist

- [ ] The plan has an **Industry practice** section with a source for the pattern.
- [ ] Every departure from it has a stated reason.
- [ ] No scheduled job rebuilds or rewrites a record that was already closed.
- [ ] External calls are retried by the outbox with idempotency keys, not by re-running a whole job.
