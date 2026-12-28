# Test scenarios

The step after design and before build. It turns an initiative's EARS requirements into the scenarios its tests
implement, and fails while the requirements leave a case without an answer.

| File in `.specs/<initiative>/` | Holds | Written by |
|---|---|---|
| `requirements.md` | the EARS requirements, the source of truth; no test data | design |
| `test-model.md` | models, parameters, constraints, conditions, own cases | this step, by hand |
| `test-scenarios.md` | the scenarios, the gaps and the strength of each model | the generator; never edited by hand |

All three are committed before the first code PR (`requirements.md` with `git add -f`, since `.specs/*/requirements.md`
is ignored). A scenario runs from the PR that implements the last of its Proves and Checks requirements, so after
the last code PR every scenario runs.

## 1. Write `test-model.md`

Five tables, in this order. The worked example is
[assets/example/test-model.md](../assets/example/test-model.md).

- **Models** (`| Model | Risk | Covers |`): each group of parameters tested together. Risk is `money`, `security`,
  `data-loss` or `none`, or a comma list. A model that touches a price, a total, an invoice, a payment, a credit or
  a charge is `money`; one that decides who may read or change something is `security`; one that writes, deletes
  or migrates stored data is `data-loss`.
- **Parameters** (`| Model | Parameter | Role | Values |`): every equivalence class a parameter has. A model's
  values multiply to at most 100,000 combinations before constraints; a larger one is split into models. Each
  boundary gets both sides (`1000` and `1001`, `0` and below 0). An `input` parameter changes the expected result,
  so a requirement must tell its values apart; a `data` parameter only widens coverage.
  `~value` marks an error value, only on an `input` parameter, and an outcome must name it with `=` or `in`: as in
  PICT's negative values
  ([microsoft/pict, "Negative Testing"](https://github.com/microsoft/pict/blob/main/doc/pict.md)), a scenario holds
  at most one, and it counts only for the combinations that contain it, so an error never hides the valid values
  around it.
- **Constraints** (`| Model | Rule |`): `if <condition> then <condition>`. A scenario that breaks one is never
  generated.
- **Conditions** (`| ID | Model | Kind | When | Expect |`): when each requirement applies. An `outcome` states the
  answer under Expect, and in a model with outcomes every scenario has at least one, all with the same Expect. A
  `check` is a property the answer must also have, with Expect empty. A condition is clauses joined by `and`: `p =
  v`, `p != v`, `p in (v1, v2)`, never naming every value of `p`.
- **Own cases** (`| ID | Case |`): requirements tested once, outside the combinations: an error-code table row, a
  log line, a metric, a canary test.

## 2. Generate

```bash
python3 -I <test skill>/scripts/covering-arrays/generate.py .specs/<initiative>/requirements.md
```

`<test skill>` is the folder of the `test` skill, which holds this file.

Python 3.9 or later, standard library only. The same model and committed file always give the same scenarios.
The script reads requirement IDs from `- **ID** text`, `* **ID** text` and `- **ID**: text` items and `| ID | text
|` rows (`OT-1`, `ORD-ROL-001`, `OAUTH2-1`). It stops on a requirement written twice as a `- **ID**` or `* **ID**`
item (a table may repeat an ID), and on any other line that starts with an ID: a heading, quote, numbered, checkbox
or bold line with any ID, and any other line whose ID has the prefix of a requirement anywhere in the file (so `-
UTF-8 ...` stays prose). A `test-model.md` row with the wrong number of cells, a `|` inside a cell, a missing
Models, Parameters or Conditions table, a model listed twice or with no parameters, a model name that is not
lowercase letters, digits and hyphens, or a model over 100,000 combinations stops the run, naming it. A 4-way model
at that limit takes about 25 s; a 6-way model of 16,000 combinations takes about a minute, and a larger one longer,
so a money, security or data-loss model is split early. The script writes `test-scenarios.md` beside the
requirements, prints the gap count, and exits 1 on any gap.

The scenarios follow the model's size and its Risk column:

| Model | Scenarios |
|---|---|
| at most 2,000 valid combinations | every combination |
| Risk `money`, `security` or `data-loss` | 6-way |
| Risk `none` | 4-way |

At strength t, every combination of t valid values that some error-free scenario can hold appears in such a
scenario, and every combination of one error value with t - 1 other values appears in some scenario. Kuhn, Wallace
and Gallo found most faults were triggered by one or two parameters and none needed more than six ("Software Fault
Interactions and Implications for Software Testing", IEEE TSE 30(6), 2004); NIST SP 800-142, *Practical
Combinatorial Testing*, builds on those results. `--strength N` caps every model for a quick local look, writes
`test-scenarios.capped.md` instead, and says so in its summary table; the committed file never comes from it.

Missing and conflicting answers are judged on every valid combination, not only on the scenarios, so a t-way set
never hides a case the requirements leave open. A condition that some valid combination meets but the t-way set
misses gets one more scenario of its own. Scenario IDs come from each scenario's values (`pricing-98e0da96`). A
regenerated t-way set keeps the committed scenarios that are still valid and still cover something, in their order,
then adds new ones for what the change leaves uncovered (PICT's seeding). So a model change keeps most scenarios,
their IDs and their tests' names; adding a value to a parameter keeps all 246 of the example's listing scenarios.
Adding, removing or renaming a parameter renames every scenario of that model, since each ID hashes every value.
An all-combinations model is never seeded: its rows are its combinations.

The loader stops on a condition citing an ID `requirements.md` lacks, a parameter or value the model lacks, a
clause naming every value of its parameter, an outcome without Expect, a Risk outside the four values, a Role other
than `input` or `data`, a parameter listed twice, an empty or repeated value, a `requirements.md` with no
requirement in it, and the parameter names `id`, `expect`, `proves`, `checks` and `gap`.

## 3. Close every gap

`test-scenarios.md` lists five kinds of gap. Each is closed in the requirements or the model, never by dropping a
value:

| Gap | Close it with |
|---|---|
| a requirement with no condition and no own case | a condition or an own case for it |
| a condition no valid combination meets | a fix to the condition or the constraint that blocks it |
| an input value no requirement tells apart (one unnamed valid value per parameter is its baseline), or an error value no outcome answers | a requirement that states what that value does, or the parameter becomes `data` when the value truly changes nothing |
| a combination where no requirement states the answer | a new EARS requirement, agreed with the user when design did not settle it |
| a combination where answers with different Expects apply | a narrower condition, or the requirement that says which wins |

Regenerate until the gap count is 0.

## 4. Reviewer rounds

A fresh read-only reviewer subagent gets `requirements.md`, `decisions.md`, `dependencies.md`, `test-model.md` and
`test-scenarios.md`, and none of the author's conclusions. It reports:

- a behaviour, decision or dependency response (a timeout, a retry, a limit, an error the dependency returns) that
  no scenario or own case reaches;
- a missing boundary, timing, concurrency or restart case;
- an Expect that contradicts its cited requirement, a decision or a dependency fact.

The author fixes every finding (a new requirement, a new parameter value, a new own case, a corrected Expect),
regenerates, and starts a new round. The step ends when a round finds nothing and the gap count is 0.

## 5. Tests implement the scenarios

Every scenario in `test-scenarios.md` runs as a unit test, not as an integration test: a model has
thousands of scenarios, about 1 ms each against the code that decides the answer (the validator, the calculator,
the access check, with Spock mocks) and 50 ms or more each through HTTP and a database. Each model gets one
data-driven unit spec that reads the model's table from `test-scenarios.md` and runs one iteration per scenario,
named by its ID (`pricing-98e0da96`), asserting its Expect and each requirement under Checks. The spec holds the
list of requirements built so far, the same list CI passes as `--scope`, and runs only the rows whose Proves and
Checks are all on it; each code PR adds its requirements to the list. A scenario with no Proves and no Checks has
nothing to assert and is skipped.

Integration tests and stage keep a few representative cases per requirement clause (an allowed move, a refused
move, a boundary), chosen by hand and named by requirement ID. One exception: a scenario whose combination is hard
to set up in a unit spec runs on stage instead, its row naming the scenario (section 6). Every own case is a test
that names its requirement ID. A change to a requirement changes its conditions, regenerates `test-scenarios.md`,
and the specs follow in the same PR.

## 6. Scenario status and the CI gate

Every scenario in a PR's scope gets one status:

| Status | From |
|---|---|
| `PASS` | a test named by the scenario ID (an own case: by its requirement ID) passed, or a `## Staging verification` row naming it (under Scenario, or an own case under Req) says `PASS` |
| `FAIL` | any test or stage row for it failed; a failure wins over any pass |
| `NOT EXERCISED` | nothing ran it; the reason comes from the test's skip message or the stage row's `NOT EXERCISED: <reason>` |

The `## Staging verification` table is the record of the repo's own stage test.

A `NOT EXERCISED` scenario passes the gate only when a stage row gives its reason and says `Approved by human`
`true`. That value is set only from the user's own message in chat. A scenario
nothing ran and nothing explains is `NOT EXERCISED` with `false`.

```bash
python3 -I <test skill>/scripts/covering-arrays/status.py .specs/<initiative>/test-scenarios.md \
  --junit <module>/build/test-results --pr-body body.md --scope OT-3,OT-4
```

`--scope` takes every requirement built so far: the PR's `## Requirements` rows (not those marked `NOT IN
SCOPE`) plus the requirements of merged PRs and of PRs below it in a stack. A scenario is in scope when it cites at
least one requirement and every requirement it proves or checks is in that set, so its test exists by then.
`--junit` repeats, one per module's report folder.

The script prints a count per status and the first 100 scenarios that did not pass (`--rows`), short enough for a
PR comment; `--full <file>` writes every row, for the job summary. It exits 1 on any `FAIL`, any `NOT EXERCISED`
scenario not approved by a human, a `--scope` ID no scenario or own case cites, a `test-scenarios.md` with no
scenarios, and a stage row it cannot read (a Scenario that is not in `test-scenarios.md`, a Result that is not
`PASS`, `FAIL` or `NOT EXERCISED: <reason>`, or a verdict in a table with no column named exactly `Result`).

The gate also exits 1 when `test-scenarios.md` lists a gap, when `--scope` is given but empty, and on any
`## Staging verification` case that failed, or was not exercised without a reason and the user's approval, whatever
it names and whatever a unit test says. A reason of `-`, `n/a`, `none` or `TBD`, with punctuation or dashes around
it, is no reason. Other tables in that section (test data, migrations, decisions) are not read, unless a cell starts
with `PASS`, `FAIL` or `NOT EXERCISED` in capitals or holds only a verdict in any case (`Failed`, `fail: 500`), or
the table has a How it was verified or Approved by human column, or a header that starts with "result"; such a table
needs a column named exactly `Result`. The section is found by its heading, `## Staging verification` in any letter
case, followed by nothing, a space or punctuation.

A repo's CI runs two steps on each push and on each edit of the PR description (an approval is an edit, with no
push). First it reruns `generate.py` and fails on any difference from the committed `test-scenarios.md`
(`git diff --exit-code`), so the file is current and never edited by hand. After the tests it runs `status.py`,
leaving it out for a PR with no `## Requirements` rows, posts the counts and rows on the PR, and fails the check
until every case passes or the user has approved it as not exercised.

Fix the code behind a failed case without asking, then run the case again. For a failed stage case,
all failures are fixed together and reviewed before the push. Two kinds of case go to the user: one whose
requirement looks wrong (say what it asks for, what the code does and which should change; when the requirement
changes, regenerate), and one that cannot be run.
BAD: change the requirement so that a failing case passes. GOOD: fix the code, and ask only when the requirement is in doubt.

A scenario that is hard to set up in a unit spec is run on stage instead, so `NOT EXERCISED` stays rare. Its
evidence is the API response, the database row and the `INFO` line the business event writes, naming the outcome
and the values that decided it, with no personal data. No `DEBUG` lines: stage logs at `INFO`.
