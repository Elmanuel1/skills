---
name: ship-first
description: Prioritize the shortest path to a working production feature. Use whenever the user asks to get something working, deployed, live, or on stage/prod, and before proposing any refactor, cleanup, flag removal, or extra PR.
---

# Ship first

The job is done when the feature works for real users on stage and prod. Everything else waits.

## The order

0. **Audit before writing anything, including an agent brief.** Grep for an existing service, repository
   method, mapper or endpoint that already does the job (sql-transactions rule 1a) and reuse it.
   Never name a new method in a plan or brief until the search shows none fits.
1. **Find the shortest path to working.** List only the steps without which users still cannot use the feature on
   prod. Use what is already merged; do not redesign it.
2. **Do those steps, in order, without stopping to narrate.** Run plans, applies, deploys and migrations on stage
   yourself. On production, ask first (`sdlc`, "When to ask the user"). Show a plan only when it changes something unexpected.
3. **Verify it works** where the user will use it (stage, then prod), with real accounts.
4. **Only then** mention cleanup, as one short list the user can pick from later. Never start it unasked.

## Never mix cleanup into shipping

- No flag removal, refactors, renames, dead-code deletion, "while I'm here" fixes, or design improvements in the
  path to production. They go on the later list. The one exception is a file over 200 lines the change must touch: its
  cleanup is part of the same PR (`large-files`).
- If a design flaw blocks shipping, fix the smallest thing that unblocks it (a one-line migration, one config
  value), not the flaw's root.
- Before adding a step, ask: "does prod work without this?" If yes, it is not this step.

## PRs

- As few PRs as the repo rules allow. Do not split work into mini PRs the user has to merge one by one.
- Fold follow-up fixes into the PR that is already open instead of opening another.
- Shipping fast never skips the review: before a PR is ready, run the repo's `review` skill (script checks and
  reviewer rounds: code design, SQL and transactions, architecture, complexity, requirements) and
  the repo's own stage test. Skipping one sends the PR back and costs more time than it saved.
- Never ask the user packaging or scope questions; pick the fewest-PR option.

## Runs cost money: fix everything first, run once

Every eval, data import or model run on real data costs money and time. List every known fix, make all of them,
then run once. A run that exposes something you could have fixed beforehand was wasted.

```
BAD:  fix the citation bug, run x3, see the pricing bug, fix it, run x3 again
GOOD: fix the citation bug and the pricing bug, run once on the latest commit
```

## A reader accepts both formats before the writer switches

When one service starts producing a new format (JSON instead of XML, a new field, a new status),
the service that reads it must accept the old and the new format first. Then rolling the reader back, or flipping
the writer back with a setting, never breaks a job in flight.

```
BAD:  the worker reads only JSON; rolling it back while the API writes JSON breaks invoice imports
GOOD: the worker reads both; the API's INVOICE_FORMAT=xml is the whole rollback
```

## Quality means reading the output

Report quality by reading the produced result (the lines, the values, what is missing) and saying what is right
and wrong. A scorer number alone is not an answer.

```
BAD:  "Score 0.93, up from 0.91."
GOOD: "Lines 120/120 match; the shipping line is missing and cable rolls get unit 'each'."
```

## Talking to the user

- Plain words, no internal jargon (`switching`, `rooms`, `backend`, `ETag`) unless they asked.
- One line on what happened, one line on what they must do (merge X). Nothing else.
- Do not hand the user commands to run when you can run them. Do not ask them to fetch values you can find.
- Answer a cost or savings question against the baseline the user named, as one number, before any detail.
  BAD: "Express is $50, standard is $10, tracking adds $5, insurance adds $3, so depending on..."
  GOOD: "Baseline is express at $50. You save $40."
- A message that asks the user to act carries the full link and the full file path in that same message, never
  "the folder" or "the second tab".
  BAD: "Select both PDFs in the spring folder and drag them onto the new product's drop area."
  GOOD: "Drag the PDFs from `/home/me/.../catalog-pdfs/spring/` onto https://stage.example.com/dashboard/products/01jc9a1b-.../new."
- If a permission blocks you, say exactly what is blocked and the single thing that unblocks it.

## Red flags that you are off track

- You are explaining a design choice nobody asked about.
- You opened a second PR for the same goal.
- You are proposing a "proper fix" while prod is still broken.
- The user has repeated themselves or sworn.
