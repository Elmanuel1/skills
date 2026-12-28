---
name: test
description: "Write and fix tests in a Java backend (Spock + Groovy). Unit tests with Spock mocks for services, mappers and business logic; integration tests with Testcontainers for repositories, controllers and Jakarta Bean Validation; and fixing failing tests from the Gradle reports. Use when writing a test, raising coverage, reading JaCoCo gaps, or when tests or CI are red with test failures. Also turns EARS requirements into combinatorial test scenarios (covering arrays: every combination up to 2,000, else 6-way for money, security or data-loss and 4-way for the rest) after design and before build; use when asked for test scenarios, a test model, pairwise or t-way tests, or which tests a spec needs. This is the test-scenarios and test stage of the sdlc skill."
metadata:
  version: "1.1.2"
---

# Test

The test-scenarios and test stages of `sdlc`. Four jobs, one skill:

| Job | When | Section |
|---|---|---|
| Test scenarios | after design, before build: requirements into `test-scenarios.md` | [references/test-scenarios.md](references/test-scenarios.md), run with `scripts/covering-arrays/generate.py` and gated by `scripts/covering-arrays/status.py`; worked example in `assets/example/` |
| Unit test | a service, mapper or class with injected dependencies | [Unit tests](#unit-tests) |
| Integration test | a repository, a controller, request validation | [Integration tests](#integration-tests) |
| Fix failures | tests fail locally or in CI | [Fix failing tests](#fix-failing-tests) |

Which kind a class gets is not a choice:

| Class | Test kind | Validation tests? |
|---|---|---|
| Service, mapper, model, utility | Unit (Spock mocks) | No, the API layer validates |
| Repository | Integration (Testcontainers Postgres) | No |
| Controller | Integration | Yes, from the OpenAPI constraints |

Never unit-test a controller or a repository.

## Start from coverage

Before writing any test, read the JaCoCo report for the class and list every uncovered line and branch. Each one
gets a targeted test. How to find and read the report: [references/jacoco.md](references/jacoco.md).

```
libs/{module}/build/reports/jacoco/test/html/{package}/{ClassName}.java.html
```

| CSS class | Meaning | Action |
|---|---|---|
| `nc` | not covered | write a test |
| `pc bpc` | branch partly covered | test the missing branch |
| `nc bnc` | branch not covered | test this branch |
| `fc` | covered | nothing |

`title="1 of 2 branches missed."` on a line names how many branches still need a test.

Coverage goal: every class in the module has a Spec, and the module stays at or above 80% line coverage
(`./gradlew jacocoTestCoverageVerification` enforces the per-module floors).

## Rules for every test

- **Scenarios are unit tests.** Each model in `.specs/<initiative>/test-scenarios.md` gets one data-driven unit
  spec, one iteration per scenario named by its ID, asserting its Expect and its Checks, over the rows whose
  requirements are all built so far. Integration and stage tests stay a few hand-picked cases per requirement
  clause; every own case is a test naming its requirement ID. A requirement change regenerates the scenarios and
  their spec in the same PR ([references/test-scenarios.md](references/test-scenarios.md)).
- **Populate every field** of an input object with realistic data. No empty builders.
- **Assert every field** of a result, in a `with(result) { ... }` block.
- **Verify mock calls with the real arguments**, not `_` wildcards: `1 * repo.save("cust-1", { it.orderNumber == "ORD-001" })`.
- Test every branch (if, switch, early return) and the `NotFoundException` of every method that reads or updates by id.
- Use `response.statusCode == HttpStatus.OK`, never the deprecated `statusCodeValue`.
- No query-count assertions (`QueryCounter` and similar). Atomicity is tested on a real database: the second write
  fails and the first rolls back.
- File and method names: `{ClassName}Spec.groovy`; `"should {action} when {condition}"`; controllers
  `"{METHOD} /path returns {status} when {condition}"`.
- **Every test pays for itself on every CI build.** Name the decision it proves (a requirement ID, a rule) and use
  the cheapest kind of test that proves it. A test that proves nothing a cheaper test does not already prove is
  deleted, not kept.

## Test cost

Adding a test must not add a Spring context, a container or a wait. In short:

- A new integration spec extends the module's shared base and adds no `@DynamicPropertySource`, `@SpringBean`,
  `@MockitoBean`, `@TestPropertySource`, `@ActiveProfiles`, `@Import` or container of its own: each of those starts
  another application context (20 to 80 seconds on CI).
- Specs share one database, so each scopes its data to its own company ids and unique names.
- No `Thread.sleep` or fixed delays; polls time out within 5 seconds; a scheduled job is tested by calling it.
- Test profiles log at `INFO`.
- The PR says under `## Test cost` how many contexts, containers and waits it adds, and how its CI Gradle step
  compares with `main`'s.

The rules, the measurements behind them and the examples: [references/test-cost.md](references/test-cost.md).

```
src/test/groovy/com/example/{package}/
  {ServiceName}Spec.groovy
  {RepositoryName}Spec.groovy
  {ControllerName}Spec.groovy
  {ControllerName}ValidationSpec.groovy
```

## Unit tests

Spock with mocks, for services, mappers, models and utilities with injected dependencies.

Test the business logic first: calculations, conditionals, state transitions, transformations. Then the happy path
of every public method, the failure of each dependency, and every field of each result.

Do not unit-test null, empty or format validation (the API layer does it), database behaviour, or HTTP behaviour.

- [references/unit-mocking.md](references/unit-mocking.md): mock setup, static methods, ObjectMapper, value objects
- [references/unit-structure.md](references/unit-structure.md): given/when/then, `with()` blocks, interaction checks
- [references/unit-examples.md](references/unit-examples.md): calculations, conditionals, state transitions

## Integration tests

Testcontainers PostgreSQL, for repositories and controllers.

- **No mocks except raw external API clients** (an SDK or HTTP client such as `MailgunMessagesApi` or `S3Client`).
  The services that use them stay real and get the mocked client injected. A service that only talks to the
  database is always real.
- **Every controller endpoint** gets its negative cases: `404` (missing, or another company's), `403` (role lacks
  the permission), `400` (validation, missing header).
- Validation cases come from the OpenAPI spec's constraints, one test per constraint.

- [references/integration-setup.md](references/integration-setup.md): `BaseIntegrationTest`, cleanup
- [references/test-cost.md](references/test-cost.md): one shared context and container set, scoped data, no waits
- [references/integration-repository.md](references/integration-repository.md): DSLContext, constraints, persisted fields
- [references/integration-controller.md](references/integration-controller.md): GET/POST/PUT/DELETE, auth headers, CSRF
- [references/integration-validation.md](references/integration-validation.md): mapping OpenAPI constraints to tests

## Fix failing tests

Fix every failure before running the tests again, so there is one run per round, not one per failure.

1. Find the reports: `libs/{module}/build/reports/tests/test/index.html` (summary) and
   `libs/{module}/build/test-results/test/TEST-{Class}.xml` (messages and stack traces).
   `bash scripts/parse-failures.sh libs/{module}/build/reports/tests/test` lists them.
2. Put every failure on the task list: class, test name, one-line error.
3. For each: read the test, read the code under test, decide whether the expectation or the code is wrong, fix it.
4. When the list is empty, run the affected specs once: `./gradlew :libs:{module}:test --tests '*{Class}*'`.
   New failures go back to step 1. Run the full module suite once at the end.

Gradle reuses results whose inputs did not change. Add `--rerun-tasks` only when a result looks wrong.

## Scripts

| Script | Does |
|---|---|
| `scripts/run-tests.sh` | runs the tests for the changed files |
| `scripts/run-specific-test.sh <Spec>` | runs one spec class |
| `scripts/run-tests-coverage.sh` | runs tests with the JaCoCo report |
| `scripts/check-coverage.sh` | checks coverage against the floor |
| `scripts/parse-failures.sh <report-dir>` | lists failures from a Gradle HTML report |

## Next stage

When the tests pass, `sdlc` moves to the `review` stage.
