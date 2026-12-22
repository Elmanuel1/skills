---
name: slim-design
description: Turn a small task into a one-screen plan before any code. Reads the prompt and starter files, looks at the real data, lists requirements and assumptions, picks the data model and approach with its cost, and orders the work into slices. Use at the start of a small or timed task, or when the user says "plan this" or "how should we approach this" for one.
---

# Slim design

Produce a plan that fits on one screen. Write no production code in this stage.

## 1. Read what is there

- Read the whole prompt and every starter file. Follow the conventions, language and tools already in place.
- Look at the real data instead of guessing its shape. For a large file, sample it and compute with a short script;
  do not print it all into the conversation.
- Check: record count, field types, missing or null fields, duplicate ids, references that point nowhere, date
  formats and time zones, how money is stored, and values outside the expected set.

## 2. Requirements

Number them `R1`, `R2`, each one testable, in the task's own words. Mark each as asked or assumed.

- BAD: "Handle transactions properly."
- GOOD: "R2 (asked): total per account. R3 (assumed): a record with an unknown account is reported, not dropped."

Ask the user only what changes the result: business rules, scope, what the output looks like. Ask in one batch, each
with a recommended answer. Decide implementation details yourself and list them.

## 3. Approach

- **Model**: the types, what identifies each, and which one owns each rule. Store each fact once and derive the rest.
- **Access paths**: for each requirement, how the data is looked up. Choose the index, map or sort that serves it.
- **Simple version and chosen version**, with the time and memory cost of each. Take the faster one when it is about as
  easy to read; otherwise keep the simple one and note when it stops being enough.
- **Failure**: what happens on bad input, and where it is caught.

Add no layer, interface, framework, database or dependency that a requirement does not need.

## 4. Slices

Order the work so that each slice runs end to end. The first is the thinnest path from input to one correct answer.
Put optional work last, where it can be cut.

## Output

```
Requirements: R1..Rn (asked / assumed)
Model:        types, keys, who owns which rule
Approach:     chosen over <alternative> because <reason>; cost O(...)
Slices:       1. ...  2. ...  3. ... (optional)
Questions:    only the ones that change the result
```

Stop and wait for the user's go-ahead.
