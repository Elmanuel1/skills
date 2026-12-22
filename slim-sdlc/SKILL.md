---
name: slim-sdlc
description: Entry point for a small, time-boxed change in one repo. Runs design, build with tests, review and walk-through in order, with a time budget and one go-ahead from the user. Use when the user says "start", "here is the task", "I have N minutes", or "what's next" on a small task or exercise with a deadline.
---

# Slim SDLC

One main conversation, four stages, one stop for approval. No subagents, no ADR, no PRD. Tokens and minutes are both
limited, so spend them where they settle decisions: Design researches how established companies solve the hard parts.

| Stage | Skill | Share of the time | Exit |
|---|---|---|---|
| 1. Design | `slim-design`, research included | 25% | the user approves a one-screen plan |
| 2. Build and test | `slim-build` | 45% | every requirement works and has a passing test |
| 3. Review | `slim-review` | 15% | findings fixed, clean run from scratch |
| 4. Walk-through | below | 15% | the user can explain and change every part |

## Run it

1. Ask for the deadline if it was not given. Say when each stage should end, as clock times.
2. Load one stage's skill at a time. Report its exit in two lines or fewer, then move on. Wait for a go-ahead only
   after Design.
3. Check the time (`date`) at each stage exit. When a stage runs over, cut optional scope
   from the bottom of the plan's list and say what was cut. Ask before cutting a requirement. Never cut the review or
   the walk-through.
4. Commit after each working slice, so there is always a version that runs.

When nobody can answer, take your recommended answer, mark it assumed in `NOTES.md`, and go on. For the walk-through,
write the questions and answers there instead.

## NOTES.md

Keep it short and update it at each stage exit:

- **How to run** and how to test, as exact commands
- **Decisions**: what was chosen, over what, why, and the sources from the research
- **Assumptions** made where the task was silent
- **AI use**: what the AI wrote, what the user decided or changed
- **With more time**: what comes next, and what would break first at 100 times the data

## Walk-through

The user owns this code and has to defend it unaided. Before time runs out:

1. Name the files in reading order, one line each.
2. Ask the user, one at a time: why this structure and not a simpler one, why this data structure, what its cost is,
   what input breaks it, and how they would
   add one likely new requirement. Let them answer first, then correct what is wrong.
3. Simplify any code the user cannot explain without dropping a requirement, then rerun the tests and the clean run.

## Always

- Code quality is the first measure of the result. A smaller finished scope with a clean design beats more features.
- The user decides scope and trade-offs. Give one recommendation with its reason.
- Never put credentials, keys or personal data in prompts, code, fixtures or logs.
- Never hide or play down what the AI wrote.
