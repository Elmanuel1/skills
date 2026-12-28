# Transcript audit

The written spec and plan often miss what the user said in the conversation: a rule given in passing, a correction,
a "no, not that", an edge case, a number. Compaction summaries drop these first. This audit reads the full
transcripts, not the summary and not memory, and checks every user statement against what was written.

## When

- After the grill (step 1) writes `decisions.md`, `requirements.md` and the ADR.
- In the plan audit (step 4), before the plan is presented.
- Again whenever a step rewrites the spec or plan.

## 1. Find every transcript of the change

The change may span sessions (discovery in one, the plan in another) and worktrees. Each session is a JSONL file
under `~/.claude/projects/<folder with / as ->/<session id>.jsonl`, worktree sessions included
(`...--claude-worktrees-<name>/`). The file keeps every message from before each compaction.

```bash
grep -l -i "<initiative or a key term>" ~/.claude/projects/*/*.jsonl
```

Add the current session's own file. Record the list of files read.

## 2. Pull out the user's own words

```bash
jq -r 'select(.type=="user" and .isCompactSummary!=true and .isMeta!=true)
  | .message.content
  | if type=="string" then . else (map(select(.type=="text").text) | join("\n")) end
  | select(length>0 and (startswith("<") | not))' <file>.jsonl
```

Read every line, oldest first. Also read the assistant's questions just before each answer, so a "yes" or "the
second one" maps to what it agreed to.

## 3. Check each statement against the written spec and plan

For each decision, rule, correction, constraint, number, example, name or out-of-scope item the user gave, find
where `decisions.md`, `requirements.md`, `dependencies.md`, the ADR or the plan records it. Mark each:

| Mark | Meaning |
|---|---|
| CAPTURED | written, and says what the user said |
| MISSING | not written anywhere |
| WRONG | written, but changed, softened, generalised or reversed |
| SUPERSEDED | the user changed it later in a transcript; only the latest stands |

A later statement wins over an earlier one; a statement in the user's own words wins over the assistant's summary
of it.

## 4. Fix and report

- Write every MISSING and WRONG item into the spec or plan, with the user's words quoted where they set a rule.
- A statement that contradicts another source (a repo rule, a skill, an ADR) is a plan-audit step 5 question, not a
  silent fix.
- Report: the transcript files read, the number of user statements checked, and each MISSING or WRONG item with
  what was written for it. "Transcript audit: 3 files, 41 statements, 0 missing" is a valid result; no report means
  the audit did not run.
