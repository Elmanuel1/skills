# Test cost

Every test a change adds is paid for on every CI build, by everyone, for as long as it exists. A test earns that cost
by proving a decision (a requirement ID, a rule, a contract) that no cheaper test already proves.

## Quickstart

Before you push a change with tests, answer four questions in the PR under `## Test cost`:

1. **New Spring contexts:** how many test classes start a context the suite did not start before? The target is 0.
2. **New containers:** how many Postgres, Redis, LocalStack or other containers start that did not before? The
   target is 0.
3. **Waits:** does any test sleep, poll or wait on a scheduler or the clock? The target is none.
4. **CI time:** the PR's Gradle "Build with Gradle" step against the last three `main` builds that ran the same
   modules. More than 60 seconds slower needs a line saying why it is worth it.

`mechanical-checks.sh` flags the first three on the diff. The reviewer checks the fourth.

## Why tests get slow here

Measured on CI: two full builds ran about the same number of tests, but the Gradle step grew because
the checkout specs each started their own infrastructure.

The tests themselves were not slow. Starting the same application and the same containers again was. Sharing one
context and one set of containers across the checkout specs removed most of those starts.

## Rules

### One context per module, shared

Spring caches a started application context and reuses it for every test class with the same configuration. The cache
key includes each class's `@DynamicPropertySource` methods, its bean overrides (`@MockitoBean`, `@MockitoSpyBean`,
Spock `@SpringBean`), `@TestPropertySource`, `@ActiveProfiles`, `@Import` and `@ContextConfiguration` (Spring Framework
reference, *Context Caching*). Any one of them on a single class gives that class its own context, which costs 20 to 80
seconds on CI.

- A new integration spec extends the module's shared base class (`BaseIntegrationTest` in the application module,
  `CheckoutOverHttpSpec` for checkout over HTTP). It adds none of the annotations above.
- A property the spec needs goes in the base, set for every spec, when it is harmless to the others (a CORS origin, a
  short cache TTL). A spec that needs a property other specs must not have is a sign the test belongs at a lower level.
- A spec that truly needs its own beans (a mock of a service the others need real) may keep its own context. It says
  why in a comment on the class, and the PR counts it under `## Test cost`.
- Never `@DirtiesContext`. A spec that changes shared state undoes it in `cleanup()`.

### Containers start once per JVM

Containers come from `SharedContainers` (the application module's test jar): a static start in a base class, stopped by Ryuk at
the end of the run (Testcontainers, *Singleton containers*). A spec never declares its own `PostgreSQLContainer`,
`GenericContainer` or `LocalStackContainer`. A container the shared set lacks is added there, once.

### Specs share a database, so data is scoped

- Each spec class uses its own company id range or random ids, and unique names (`"Order ${UUID.randomUUID()}"`).
- No assertion counts rows across the whole table: scope it to the spec's company or ids.
- A rate limit or quota a test exercises uses its own user or key, not a limit lowered for the whole context.
- Scheduled pollers, reapers and relays are mocked in the shared base, as `BaseIntegrationTest` does, so they never act
  on another spec's rows.

### The cheapest test that proves the decision

| What is being proven | Test |
|---|---|
| A rule, a calculation, a state transition, a mapping | Unit spec, no Spring |
| A query, a constraint, a transaction | Repository integration spec on the shared base |
| An endpoint's status codes, validation, auth | Controller integration spec on the shared base |
| The wiring across several components over HTTP | One integration spec per flow, not per branch |

- A behaviour already proven by a unit spec is not proven again in an integration spec. The integration spec proves
  only what the unit spec cannot: the wiring.
- A data-driven `where:` table has one row per branch or boundary, not one per example of the same branch.

### No real waits

- No `Thread.sleep`, `sleep(` or fixed delays.
- `PollingConditions` and Awaitility only for real asynchronous work, with a timeout of at most 5 seconds and a poll
  interval of 100 ms or less.
- A scheduled job is tested by calling its method, not by waiting for the scheduler.
- Time comes in as a parameter, so a test never waits for the clock.

### Quiet output

- Test profiles log at `INFO`. A test that needs a `DEBUG` line sets that logger's level itself, in the test.
- Gradle prints failed and skipped tests only (`showStandardStreams = false`). The full output stays in the JUnit XML.
- HTML test and coverage reports are skipped on CI (`!System.getenv('CI')`). The XML reports stay, since coverage
  verification reads them.

## What not to do

```groovy
// BAD: its own containers, its own property source, its own context
class InvoiceExportSpec extends Specification {
    static PostgreSQLContainer postgres = new PostgreSQLContainer("pgvector/pgvector:pg16")
    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) { r.add("spring.datasource.url", postgres::getJdbcUrl) }
    @SpringBean InvoiceService invoices = Mock()
}

// GOOD: the shared base, no overrides, data scoped to this spec's company
class InvoiceExportSpec extends BaseIntegrationTest {
    static final long COMPANY = 7091
}
```
