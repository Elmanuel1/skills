---
name: build
description: Write code and infrastructure the house way. Flyway migrations with jOOQ regeneration, Gradle dependencies through the version catalog, Cloudflare Workers and Durable Objects with Wrangler, and Terraform modules, CI and state. Writes to the same rules the review stage checks (code design, SQL and transactions, TypeScript, Workers, Terraform style). Use when adding a table, column or index, adding or bumping a dependency, building or deploying a Worker or Durable Object, or writing or debugging Terraform. This is the build stage of the sdlc skill.
metadata:
  version: "1.0.0"
---

# Build

The build stage of `sdlc`. It starts from an agreed plan (the `design` stage) and its committed
`test-scenarios.md` (the test-scenarios stage), and ends with code that compiles and passes the `review` stage's
script checks.

## Write to the review rules

Many build rules are review rules: the code is written to the same standard it is reviewed against. Read the ones
for the code you are about to change before writing it, from the `review` skill:

| Writing | Read first |
|---|---|
| Any Java service, repository, mapper or controller | `review/references/code-design.md` and the repo CLAUDE.md coding rules |
| A repository method, query, transaction, migration or outbox event | `review/references/sql-transactions.md` |
| TypeScript | `review/references/typescript.md` |
| A Worker | `review/references/workers.md` |
| Terraform | `review/references/terraform-style.md` |

Before writing production code, run `diagnose-before-patch`. When a file over 200 lines must change, run
`large-files` first.

## Dependency docs where the code departs from the design

The design read each dependency's published docs into the spec's `dependencies.md` (the design skill's
`references/dependency-docs.md`). Where the code follows the design, those rows stand; do not read the docs again.
Where the code departs from it (a call, option, version, chart value or behaviour no row covers), read that page
through the same checklist before writing the code, and record each new fact with its URL and the date read in the
code PR as `PASS (spec follows: <row>)` and a line under `## Docs to reconcile`; `reconcile-changes` writes it into
the spec when the change is finished.

## What to build, and how

| Task | Reference |
|---|---|
| Schema change (table, column, index, constraint) | [references/flyway-migration.md](references/flyway-migration.md): its own PR, version bump, CHANGELOG, jOOQ regeneration |
| Add or bump a dependency | [references/gradle-deps.md](references/gradle-deps.md), with [the version catalog](references/gradle-deps-version-catalog.md) and [BOMs](references/gradle-deps-bom.md) |
| Run or configure Wrangler (dev, Previews, deploy, resources) | [references/wrangler.md](references/wrangler.md) |
| A Durable Object (state, concurrency, RPC, alarms) | [references/durable-objects.md](references/durable-objects.md), with [rules](references/durable-objects-rules.md), [Workers](references/durable-objects-workers.md), [testing](references/durable-objects-testing.md) |
| Terraform modules, tests, CI, scans, state work | [references/terraform.md](references/terraform.md), which routes to its `terraform-*.md` references |

House rules that hold for every task:

- A migration, a spec change and code are never in one PR. Stack them with `gh stack`.
- Every dependency version lives in `gradle/libs.versions.toml`.
- Terraform refactors plan zero destroys (`moved`, `removed`); never apply a stack the repo marks as hand-applied.
- Every AWS resource, permission and group membership is declared in `terraform/`. The next
  apply reverts a console or CLI change to a declared resource. It never sees a resource or membership created outside
  Terraform, so that one stays until someone finds it. Bring it in with an `import` block. What a
  README or comment in `terraform/` says is made in the console stays there.
  BAD: `aws iam add-user-to-group ...`
  GOOD, then declare the membership:

  ```hcl
  import {
    to = aws_iam_group.example
    id = "<group-name>"
  }
  ```

- CI jobs run on the runner the repo's other workflows use.
- A timeout, limit or interval is a setting with a documented default that applies when it is unset, never a constant in
  the code. A value fixed by a protocol stays a constant.
  BAD: `Duration::from_secs(5)` in the client. GOOD: `PAYMENT_CLIENT_TIMEOUT_MS`, default 5000.

## Keep it compiling

After each change, before moving on:

| After editing | Run |
|---|---|
| Java or Groovy | `./gradlew spotlessApply`, then `./gradlew :libs:<module>:compileJava` (or `compileTestGroovy`) |
| `specs/**/openapi*.yaml` | `./gradlew openApiGenerate` |
| A JSON schema | `./gradlew generateJsonSchema2Pojo` |
| `flyway/V*.sql` | the jOOQ regeneration in [references/flyway-migration.md](references/flyway-migration.md) |

The same steps as scripts, which take a tool-hook JSON on stdin so they can also be wired as hooks:
(`<skills>` is the folder these skills are installed in, such as `~/.claude/skills`.)

```bash
echo '{"tool_input":{"file_path":"<edited file>"}}' | bash <skills>/build/scripts/format-code.sh
```

| Script | Does |
|---|---|
| `scripts/format-code.sh` | Spotless on Java and Groovy |
| `scripts/regenerate-sources.sh` | OpenAPI, JSON schema or jOOQ regeneration, by the edited file |
| `scripts/verify-compile.sh` | compiles the module of the edited file |

## Next stage

When it compiles, `sdlc` moves to `test`.
