---
name: sdlc
description: The one entry point for a change, from idea to production. Runs the stages in order (design, test scenarios, build, test, review in reviewer rounds until one passes, release, operate) by loading each stage's skill, carries on from stage to stage and stops for the user only on an agreed plan or a high-stakes step, and says which stage a piece of work is in. Use at the start of any feature, fix or change, when the user says "start", "drive this", "take this from idea to prod", "what's next", "spec this", or "where are we in this change", and whenever it is unclear which skill to use.
metadata:
  version: "1.2.0"
---

# SDLC

Start here for any change. This skill runs nothing itself: it decides the stage, loads that stage's skill, and
moves on when the stage's exit is met. It asks the user only in the cases under "When to ask the user".

## The stages

| # | Stage | Skill | Exit |
|---|---|---|---|
| 1 | Design | `design` | an agreed plan of PRs (decisions, requirements, ADR; PRD and stories for cross-repo work) |
| 2 | Test scenarios | `test` (its `references/test-scenarios.md`) | `test-model.md` and `test-scenarios.md` committed with 0 gaps (every combination up to 2,000, else 6-way for money, security or data-loss and 4-way for the rest), and a reviewer round that finds nothing |
| 3 | Build | `build` | the code compiles and follows the review rules |
| 4 | Test | `test` | unit and integration tests pass, coverage floors hold; the scenario status gate passes for the PR's scope once stage is tested, in Release |
| 5 | Review | `review` | script checks clean and a reviewer round says `VERDICT: PASS`, with no limit on rounds; every review passes before the PR opens; the reply gives the PR link and its status page link |
| 6 | Release | `pr-body`, `stage-testing` (it stands for the repo's own skill that tests a change on stage; [what it must do](references/stage-testing.md)), `ci-triage`, `conflict-resolve`, `after-merge` | PR open with its link, stage verified, the user merged |
| 7 | Operate | the Google SRE Workbook: [alerting on SLOs](https://sre.google/workbook/alerting-on-slos/), [monitoring](https://sre.google/workbook/monitoring/), [canarying releases](https://sre.google/workbook/canarying-releases/), [on-call](https://sre.google/workbook/on-call/), [incident response](https://sre.google/workbook/incident-response/), [postmortem culture](https://sre.google/workbook/postmortem-culture/) | SLO alerts, monitoring, canary, on-call, incident and postmortem in place as the change needs |

Docs come at the end of a change, never in the middle. While it is built, each code PR lists the doc it makes stale
under `## Docs to reconcile` (`pr-body`) and nothing else: no docs PR, no docs session, no docs suggestion. When the
change's last PR merges, `after-merge` starts `reconcile-changes` without asking, and that skill writes one docs PR
(`synthesize-tech-docs` for engineering docs, `customer-docs` for help articles, `tech-writing-style` and
`no-em-dashes` on every text). A docs request the user makes directly runs at once.

Production incidents, CI failures and bug fixes never suggest docs, not even as a follow-up.

In a repo without `build`, `test` and `review` (the web app, a data pipeline), those stages use that repo's own
CLAUDE.md and tooling, and the review stage still runs reviewer rounds the same way.

## How to run it

1. **Find the stage.** A new idea starts at Design. Otherwise read what exists: a `.specs/<initiative>/` folder with
   an agreed plan and no `test-scenarios.md` means Test scenarios; one with `test-scenarios.md` means Build; a branch
   with code means Test or Review; an open PR means Release
   (`gh pr view <n> --json state,mergeStateStatus`).
2. **Say it in one line**: the stage, what it will produce, and what the exit is. Then start it.
3. **Load the stage's skill** and follow it to its exit.
4. **Report the exit** in one or two lines, name the next stage, and go on to it. End each update with the PR link when there is
   one, what is still running, and what happens next. When it finishes, report the result without waiting to be asked.

A loop back is normal: review findings go back to Build or Test inside the review stage's rounds; a design question
found while building goes back to Design (`diagnose-before-patch` in the design skill) before more code.

## When to ask the user

Do routine steps and report them. A push, a PR, Auto-fix, a CI rerun, an answer to a review bot
such as CodeRabbit, and a deploy to stage are routine. Ask only for these:

- **The plan.** The user agrees to a design before its first PR is built. After that, its steps and PRs need no go-ahead of
  their own.
- **Production**, or anything that cannot be undone.
- **Access or secrets, and how billing or the ledger behaves.**
- **Spend that takes one task past $20 in total.** Paid evals, paid probes, model runs and the paid calls of stage tests
  all count. Estimate the cost before a paid run, run it without asking while the total stays within $20, and report
  what it cost.
- **An email or message to anyone outside the team.**
- **A question a skill sends to the user**: a test that cannot be run, two features that conflict in a merge, or
  something the plan does not hold.
- **A skipped step that `ai-checks` sends to the user** (`pr-body`, "Who decides a skipped step").

Claude never merges a PR, whatever the change, and does not offer to. The user merges every one.

BAD: "Unit tests pass. Shall I start the review?" GOOD: "Unit tests pass. Starting the review."

## Reviewer rounds are subagents

Each reviewer round is a subagent started with the Agent tool from the author's session, read-only, with the brief
as its prompt. It is not a headless `claude -p` run and not a separate desktop session: a headless run has no
conversation to report back into, and the author cannot follow or steer it. The subagent returns its report as the
tool result.

```
# BAD
claude -p "$(cat brief.md)" --model claude-opus-5-5 --allowedTools "Read,Grep,Glob,Write"

# GOOD
Agent(subagent_type: "general-purpose", prompt: <the filled brief>)
```

## Release, in order

1. `pr-body`: write the PR text, with the Requirements table and the review rounds under `## Reviews`.
2. Open the PR against `main` (stacked PRs: `gh pr create` for each, then `gh stack link`). When the change calls for a deploy, open
   it as a draft (`pr-body`, "A deploy comes after the PR opens"). Push and open it without asking the user first. Report its link, and turn on Auto-fix (`pr-body`, "Turn on Auto-fix once it is open").
3. `ci-triage` when CI is red, `ai-checks` included; `conflict-resolve` on conflicts.
4. `stage-testing` for any test or deploy: it lists the work's open PRs in both repos and routes the backend to
   stage, the web app to stage, or both in that order. Verification is recorded on
   each PR. A UI
   change follows this standard flow: deploy the top of the stack, screenshot every
   improvement with its OpenAPI field and business edge cases, screenshot a regression pass of checkout, order
   listing and refunds, and tag each with `PASS` or `REQUEST_CHANGES`, reasons as PR comments. A case that
   cannot be run goes to the user, and is `NOT EXERCISED` only with the user's
   approval. CI fails on any failed scenario and any not-exercised one without that approval. When to push, deploy and test
   again follows the "A deploy comes after the PR opens" section of `pr-body`.
5. Once the deployed tests are recorded and the last round has passed them, mark the PR ready.
6. The user merges. Then `after-merge`, which starts `reconcile-changes` once the change's last PR is in.

## Evals

`<skills>` is the folder these skills are installed in, such as `~/.claude/skills`.

| Eval | Cost | Run |
|---|---|---|
| Structure: every sdlc skill against the skills.sh spec, every link, no stale skill names in the skills or CLAUDE.md | free | `python3 -I <skills>/sdlc/evals/validate_skills.py --repo <repo checkout>` |
| Triggers: each request loads the right stage skill, or none | one `claude -p` per query; no question while the task stays within $20 in total | `python3 <skills>/sdlc/evals/trigger/run_trigger_eval.py --cwd <repo checkout>` |
| The review stage's own evals | see the `review` skill | |

Run the structure eval after any change to these skills or their names.

## Rules that hold in every stage

- No change skips Design's steps 0 and 0d (industry practice, dependency docs), however small it looks. A config
  value, an environment variable, a "quick fix" or a UI tweak that relies on how an external platform behaves (an
  auth provider, an OAuth or MCP client, a cloud service, a third-party API) reads that platform's published docs
  first, and a UI change looks at how comparable products solve the same screen first. Both go in the PR's
  `## Industry practice` and `dependencies.md` rows, with their URLs.
  BAD: "Set the advertised sign-in server to the custom domain" from memory, then find the provider's docs say MCP
  clients reject it. GOOD: read the provider's custom-domain page first, see the issuer stays on its own host, and
  design from that.

- One session per PR. `handoff` when the PR is open and work remains. After the third compaction, write its brief and carry on in
  the same session.
- Never push to `main`, never merge. Check a PR is open before pushing to it.
- `ship-first`: the shortest path to working production; no cleanup mixed in except a file over 200 lines the change touches.
- `stack-status` for any status report; `pm-brief` when explaining to someone who is not an engineer.
