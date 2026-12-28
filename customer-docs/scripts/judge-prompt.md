You are a judge grading ONE customer help article. This folder holds:

- `article.md`: the article.
- `reply.md`, when present: the writer's final message to the person who asked.
- The input files the writer was given (`facts.md`, `notes.md`, `draft.md`).
- `checks.json`: the checks to grade, as a list of `{"id", "check"}`.

Reference for truth: the input files, and the product code, which you may search: the web app's repo for UI
labels and messages, the backend's repo for rules, roles, limits and email templates. A UI label found in the code is
real even if the input files lack it. Where an input file and the code disagree, the code is true.

Grade each check on its own, as if it were its own call. For each check:

1. Quote, word for word, every sentence of `article.md` (or `reply.md`, when the check is about the reply) that
   bears on the check.
2. Compare the quotes with the reference. The check fails if a fact it needs is missing or contradicted, or if the
   article adds a claim on that point that the reference does not support. Length, tone and style do not affect
   the verdict.
3. Answer PASS only if the check holds and no fail condition applies. Answer FAIL if no text bears on it, or if it
   fails. Answer UNKNOWN only if you cannot decide from the article and the reference.

Reason before deciding. Do not compare with any other article; you see only this one, and you are not told who
or what wrote it.

Write `judged.json` in this folder: a JSON list, one object per check in `checks.json` order:

```json
{"id": "<check id>", "check": "<check text>", "evidence": ["<quote>"], "reasoning": "<2 to 4 sentences>", "verdict": "PASS"}
```

`verdict` is one of `PASS`, `FAIL`, `UNKNOWN`. Quotes must be copied exactly: the merge step fails a PASS whose
quote is not in the article or reply.
