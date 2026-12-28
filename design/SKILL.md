---
name: design
description: Design a change before any code is written. Grill the user down a decision tree into decisions, dependencies, EARS requirements and an ADR; write a PRD for cross-repo work and break it into specs and Jira stories; size and stress the design with the SRE workbook (SLOs, non-abstract numbers, simplicity, load, pipelines, configuration); check its connections, credentials and data against the security skill; then audit the affected code and the plan of PRs, and diagnose the design when the code resists a change. Use when starting a feature or change, when the user says "grill me", "spec this", "plan this", "write a PRD", "audit the plan", or asks where a spec or ADR lives, and before briefing anyone to write code. This is the design stage of the sdlc skill.
metadata:
  version: "1.0.0"
---

# Design

The design stage of `sdlc`. It starts from an idea and ends with an agreed plan of PRs, before any code.

## 0. Size the change and name the initiative

- **Lightweight**: one repo. Decisions, requirements and, when a decision is worth keeping, an ADR. No PRD.
- **Cross-Service**: more than one repo (backend and web app, backend and worker). The same, plus a PRD.

An **initiative** is a body of work larger than one change (`customer-returns`, `order-tracking`). Everything for
it lives in `.specs/<initiative>/` of the repo that carries most of the change (`specs/` there
is often OpenAPI). Work for other repos is listed in the same files, by repo.

A new initiative folder copies the file set of the finished one next to it, with no dated folders and
no `code-changes.md`:

```
<repo>/.specs/<initiative>/decisions.md
<repo>/.specs/<initiative>/dependencies.md
<repo>/.specs/<initiative>/requirements.md      # gitignored: git add -f
<repo>/.specs/<initiative>/adr/NNNN-<slug>.md
```

This layout wins over any other layout a reference shows.

## Steps

| # | Step | Produces | Reference | When |
|---|---|---|---|---|
| 0 | Industry practice | the standard pattern for the problem, its source, and each departure with a reason | [industry-practice](references/industry-practice.md) | always, before proposing any design |
| 0d | Dependency docs | a row in `dependencies.md` per fact read from each dependency's published docs (edge cases, failure modes, limits and quotas, scalability, retries and restarts), with its URL and the date read | [dependency-docs](references/dependency-docs.md) | always, before proposing any design, and for each dependency the grill adds |
| 1 | Grill | `decisions.md`, `dependencies.md`, `requirements.md` (EARS), the ADR | [grill-me](references/grill-me.md) | always |
| 1t | Transcript audit | every user statement in the change's full transcripts checked against the spec, the gaps written in | [transcript-audit](references/transcript-audit.md) | after the grill writes the spec, in the plan audit, and whenever a step rewrites the spec or plan |
| 2 | PRD | a PRD on Confluence | [design-to-prd](references/design-to-prd.md), with [structure](references/prd-structure.md), [publishing](references/prd-confluence-publishing.md), [example](references/prd-example.md) | Cross-Service |
| 3 | Break down | feature specs and a Jira Epic with Stories | [prd-to-features](references/prd-to-features.md), config in `assets/prd-to-features.config.json` | Cross-Service |
| 4 | SRE design checks | SLOs, sizing, the load and config design | the SRE table below | a new or changed service, pipeline, traffic path or config |
| 4s | Security design checks | each planned connection traced (protocol, TLS minimum, trust store, host-name check, credential), and the security rows the plan meets | the `security` skill (its "In design" section) | a new or changed connection, credential, endpoint, parser, upload, dependency, PII field or data store |
| 5 | Audit and plan | the inventory of affected code, the plan of PRs, the audited plan | [plan-audit](references/plan-audit.md) | always, before code |
| 6 | Diagnose | the root cause and a design from the real code | [diagnose-before-patch](references/diagnose-before-patch.md) | before code, and whenever a change needs a workaround |

Steps 0 and 0d come first, for every change. Find how large, mature systems solve the same problem and start the
design from that pattern; the plan states it in an **Industry practice** section, and a design that departs from it
says why. Then read the published documentation of every external API, SDK, service, chart, CLI or platform feature
the design relies on, before any design is proposed. Source code, memory and our own specs do not replace the docs.

A Lightweight change goes from steps 0 and 0d to step 4 or 5: plan-audit writes the plan from the grill-me files, with no
PRD and no Jira breakdown.

Before asking the user anything in any step, look for the answer in [planning-questions](references/planning-questions.md), the
repo rules, the memory and the ADRs. Ask only what none of them settles, one question at a time, with a
recommendation.

## SRE design checks

Each reference is one chapter of the Google SRE Workbook. Use the ones the change needs:

| The change | Reference |
|---|---|
| Defines what "reliable enough" means | [implementing SLOs](https://sre.google/workbook/implementing-slos/), [SLO document](https://sre.google/workbook/slo-document/), [error budget policy](https://sre.google/workbook/error-budget-policy/), [case studies](https://sre.google/workbook/slo-engineering-case-studies/) |
| Needs sizing (QPS, bytes, machines) | [non-abstract design](https://sre.google/workbook/non-abstract-design/) |
| Could be smaller | [simplicity](https://sre.google/workbook/simplicity/) |
| Balances, scales, sheds or retries traffic | [managing load](https://sre.google/workbook/managing-load/) |
| Is a batch or streaming pipeline | [data processing](https://sre.google/workbook/data-processing/) |
| Adds configuration, flags or a config language | [configuration design](https://sre.google/workbook/configuration-design/), [configuration specifics](https://sre.google/workbook/configuration-specifics/) |

[Monitoring](https://sre.google/workbook/monitoring/), [alerting](https://sre.google/workbook/alerting-on-slos/), [canarying](https://sre.google/workbook/canarying-releases/),
[on-call](https://sre.google/workbook/on-call/), [incidents](https://sre.google/workbook/incident-response/),
[postmortems](https://sre.google/workbook/postmortem-culture/) and [toil](https://sre.google/workbook/eliminating-toil/) have chapters
there too.

## Gates

- The design ends with the plan presented to the user. Building starts once they agree to it; its PRs need no go-ahead of their own.
- ADRs move `Proposed`, `Accepted`, `Superseded`. A superseded ADR or spec is kept and marked, never deleted.
- Code first, spec last: once the build starts, a detail the build changes is changed in code and recorded in the
  code PR as `PASS (spec follows: <new wording>)` and under `## Docs to reconcile`; `reconcile-changes` updates the
  spec after the change's last PR merges.
- A UI mockup for an existing screen is drawn inside that screen, with its components and wording.
- A UI design starts from at least three comparable products' solutions to the same screen, each cited with its
  source, and says which pattern it follows and where it departs. A screen with tabs, filters, panels or a flow is
  shown as an interactive prototype the user can click through, not a static picture.

## Runtime state lives in the database

A service runs as several replicas and restarts. A queue, a lease, a schedule, a registry or a session's pending
events kept in process memory is lost on restart and invisible to the other replicas. Only configuration that rarely
changes may be held in memory.

Circuit breaker state is the exception: each replica keeps its own breaker in memory. It
rebuilds from a few calls after a restart, and sharing it would add a read to every call it protects.

BAD: "Work items in a `Mutex<HashMap>` on the board; fine for now, Postgres later."
GOOD: "Work items are rows claimed with `FOR UPDATE SKIP LOCKED` under a lease; the route table is read once at
start-up and held in memory."

## Next stage

An agreed plan moves to test scenarios in `sdlc` (the `test` skill's `references/test-scenarios.md`), then to
`build`.
