---
name: slim-review
description: Review a small change once before it is handed over. Checks correctness against the requirements, edge cases, readability, cost and leftovers, fixes what matters, and proves it with a clean run. Use when a small or timed task is built, or when the user says "review this" or "are we done" on one.
---

# Slim review

One pass in this conversation, over the full diff, reading the code as a stranger would. When the user asks only for a
review, report the findings and change nothing.

## Check

1. **Requirements.** For each `R1..Rn`, name the code and the test that prove it. No test means not done.
2. **Correctness.** Trace one real record from input to output. Then try empty input, one record, duplicates, missing
   fields, ties and the boundary values.
3. **Errors.** Every failure is visible and says what was wrong with which record. Nothing is swallowed.
4. **Cost.** Name the slowest step and its complexity. Look for a scan inside a loop, repeated parsing, a query per row.
5. **Reading.** Unclear names, nested conditions, duplicated logic, a layer or option nothing uses.
6. **Safety.** No secrets or personal data. Input is not trusted in SQL, shell commands or file paths.
7. **Leftovers.** Debug output, dead code, unused dependencies, TODOs, generated files in git.

## Report

List only real findings, worst first:

```
| # | Where | Problem | Input that shows it | Fix now or note |
```

- **Fix now**: a wrong answer, a crash, a hidden failure, any safety finding, code that is hard to follow.
- **Note**: anything else goes under "With more time" in `NOTES.md`. Do not start a refactor near the deadline.

BAD: "Looks good, well structured."
GOOD: "1. `totals.ts:31` drops refunds when the amount is negative. Input: `-500`. Fix now."

## Prove it

Fix the findings in one pass, each wrong answer with a test that failed before the fix. Then follow `NOTES.md`,
or the project's README when there is none, from a clean checkout: install, run, test. Report the actual output. If something fails or was not run, say so.
