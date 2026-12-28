# Integration Test Setup

Every integration spec extends its module's one shared base, and that base alone starts containers and registers
properties. A spec that adds its own container, `@DynamicPropertySource`, `@SpringBean`, `@MockitoBean` or
`@TestPropertySource` starts a separate Spring context and its own containers: see [test-cost.md](test-cost.md).
In the application module the containers come from `SharedContainers`, which the base calls; the example below shows the shape.

## BaseIntegrationTest

```groovy
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
@Import(TestSecurityConfiguration.class)
abstract class BaseIntegrationTest extends Specification {

    static PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("postgres:15-alpine")

    static {
        postgres.start()
    }

    @DynamicPropertySource
    static void configureProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl)
        registry.add("spring.datasource.username", postgres::getUsername)
        registry.add("spring.datasource.password", postgres::getPassword)
        registry.add("spring.flyway.enabled", "true")
    }
}
```

---

## Cleanup Order

Clean up in reverse order of foreign keys:

```groovy
def cleanup() {
    dsl.deleteFrom(Tables.CUSTOMERS).execute()
    dsl.deleteFrom(Tables.COMPANIES).execute()
}
```

---

## CSRF Token Helper

```groovy
def initializeCsrfToken(TestRestTemplate restTemplate) {
    def response = restTemplate.getForEntity("/csrf", String)
    def csrfCookie = response.headers.getFirst("Set-Cookie")
    def csrfToken = extractCsrfToken(response.body)
    return [csrfToken, csrfCookie]
}

def createAuthHeaders(String csrfToken, String csrfCookie) {
    def headers = new HttpHeaders()
    headers.setBearerAuth(TestSecurityConfiguration.getTestToken())
    headers.add("X-CSRF-TOKEN", csrfToken)
    headers.add("Cookie", csrfCookie)
    return headers
}
```

---

## Test Data Factory

Create a shared `TestDataFactory` for consistent test data:

```groovy
class TestDataFactory {
    static Customer createCustomer(Long companyId, String name = "Test Customer") {
        new Customer(
            companyId: companyId,
            name: name,
            email: "${name.toLowerCase().replace(' ', '.')}@test.com",
            phone: "+1-555-1234",
            type: CustomerType.BUSINESS,
            status: CustomerStatus.ACTIVE
        )
    }

    static CustomerCreate createCustomerCreate(String name = "New Customer") {
        new CustomerCreate(
            name: name,
            email: "${name.toLowerCase().replace(' ', '.')}@test.com",
            type: CustomerType.BUSINESS
        )
    }
}
```

