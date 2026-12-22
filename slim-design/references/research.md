# Research the decisions

Find how established companies solve each hard part of the task, then decide from that. The user should get decisions
with reasons, not a list of options to think through.

## 1. List the decisions

From the requirements, write down every choice that is costly to change or easy to get wrong. Name each one in general
terms: "retrying a payment call without charging twice", not the task's own wording.

Go through this list and keep what the task touches:

- **Data**: money and rounding, a ledger when money is held or moved, time zones, ids, history or current state,
  storage and indexes
- **Correctness**: duplicate requests, two writers at once, ordering, partial failure, reversals and corrections
- **Interface**: pagination, error format, versioning, input validation, bulk requests
- **Outside calls**: timeouts, retries, rate limits, webhooks
- **Method**: a known algorithm or data structure for this problem, or a library that already does it
- **Safety**: authentication, access checks, personal data, audit trail

Drop a decision when the task or the starter code already settles it. If none are left, say so and skip the research.
Put the rest in order, hardest and riskiest first.

## 2. Search them all at once

Send the searches for every decision together, in one message. For each decision look for:

1. **The standard**: the official docs or specification of whoever defines the pattern.
2. **Who runs it**: the API docs or engineering writing of companies known for this problem, such as Stripe, Square,
   Shopify, AWS, Google, Cloudflare, Netflix or Uber.
3. **What goes wrong**: a postmortem, known issue or "lessons learned" on the pattern.

Open and read the pages that matter. A search snippet is not a source. When the fetch tool returns a summary of the
page,
ask it for the exact wording of each claim you rely on. Go straight to an official page you already know.

Keep going until two independent sources agree, or you can say why they differ. One source is enough when it defines
the behaviour, such as a database's own docs on its locks. Then stop on that decision, even if others are still open.
Research is done when every decision has an answer. When Design's time runs out first, mark the rest open and say so.

Search for the general problem only. Never put the task's text, company name, code, data or keys in a search.

Do not cut research to save minutes: a decision changed after the code is written costs more. Before going on, check
that each row on how companies do it has two opened pages, and search again for any that does not. One page is enough
where it defines the behaviour. A row left open for lack of time, or marked "unchecked", stays as it is.

## 3. Decide

For each decision, pick one answer and size it to this task. Large companies solve problems this task may not have, so
say which part of the pattern to keep and which to leave out.

```
| Decision | Standard pattern, who uses it | We do | We leave out, and when it would matter | Sources |
```

- BAD: "Idempotency: could use a key, a unique constraint or a lock. Which do you prefer?"
- GOOD: "Duplicate requests | client sends an idempotency key, the server stores the first result and replays it
  (Stripe, Square) | unique key on the request id, saved with the write | key expiry, needed once the table grows |
  two links"

When sources differ, say so in the "Standard pattern" column and give the reason for the side taken in "We do".
Official docs win over a blog post.

Take to the user only a decision that the sources leave open and that changes the result. Give both sides in one line
each, and a recommendation.

## Rules

- Every row has links to pages you opened. A claim from memory is marked "unchecked".
- When web search is not available, say so once, fill the table from memory and mark every row "unchecked".
- A source that contradicts the task loses: the task's requirement wins, and the row says so.
- Copy ideas, not code. Code from a page needs its licence checked and the user able to explain it.
- Explain each row in words the user can repeat, since they have to defend the choice.
