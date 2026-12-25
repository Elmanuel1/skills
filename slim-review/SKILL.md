---
name: slim-review
description: Review a small change once before it is handed over. Checks correctness against the requirements, edge cases, readability, cost and leftovers, fixes what matters, and proves it with a clean run. Use when a small or timed task is built, or when the user says "review this" or "are we done" on one.
---

# Slim review

One pass in this conversation, over the full diff (or the whole folder when there is none), reading the code as a
stranger would. When the user asks only for a review, report the findings, change nothing and skip "Prove it".

## Check

1. **Requirements.** For each `R1..Rn`, name the code and the test that prove it. No test means not done.
2. **Correctness.** Trace one real record from input to output. Then try empty input, one record, duplicates, missing
   fields, ties, zero, negative and boundary values, and how money is rounded. When it writes, try the same request
   twice, two at once, and a failure between two steps. When it holds or moves money, check it against the ledger rules
   (`references/ledger.md` in the `slim-build` skill) and the "Always" table of the transfer standards
   (`references/transfers.md` in the `slim-build` skill).
3. **Errors.** Every failure is visible and says what was wrong with which record. Nothing is swallowed.
4. **Cost.** Name the slowest step and its complexity. Look for a scan inside a loop, repeated parsing, a query per
   row.
5. **Design.** Go through the SOLID table in code quality (`references/code-quality.md` in the `slim-build` skill) row
   by row, then "Pick the structure from the problem". A service that uses another entity's repository fails. Give each
   one PASS, or FAIL with the class that shows it. "Looks clean" is not an answer.
6. **Reading.** Say what the main method of each service reads, changes and answers, from its names alone. Where you
   have to open another file to know, that is a finding ("Write it to be read" in code quality). Then unclear names, one
   word with two meanings, nested conditions, duplicated logic, a layer, type or option nothing needs.
7. **Safety.** No secrets or personal data. Input is not trusted in SQL, shell commands or file paths.
8. **Leftovers.** Debug output, dead code, unused dependencies, TODOs, generated files in git.

## Report

Write the report before fixing anything, so nothing found is lost.

Give the design check in one line, `S PASS, O FAIL (FeeService), L PASS, I PASS, D PASS, structure PASS`, then one line
per requirement with its code and test, then only real findings. Order them wrong answers, hidden failures, design, the
rest. One cause is one row, naming every check it fails:

```
| # | Where | Problem | Input or change that shows it | Fix now or note |
```

- **Fix now**: a wrong answer, a crash, a hidden failure, any safety finding, a failed design check, a
  requirement with no test, code that is hard to follow. When a safety finding cannot be fixed in the time left, do not
  hand over: tell the user and let them decide.
- **Note**: anything else goes under "With more time" in `NOTES.md`. Near the deadline, fix a failed design check only
  when it is small and the tests cover it; otherwise note it with the fix you would make.

BAD: "Looks good, well structured."
GOOD: "| 1 | `totals.ts:31` | drops refunds when the amount is negative | `-500` | Fix now |"

When a fix needs a fact the task does not give, state the assumption, or ask if it changes the result.

## Prove it

Fix the findings in one pass, each wrong answer with a test that failed before the fix. Commit the
fixes, or copy the folder when you may not commit, so that the clean run has them. Then follow `NOTES.md`, or the
project's README when there is none, from a clean checkout: install, run, test, with
build caches off (`--no-build-cache` in Gradle). Delete data left by manual checks. Report the actual output. If
something fails or was not run, say so.
