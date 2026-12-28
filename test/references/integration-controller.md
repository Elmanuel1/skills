# Controller Tests

## What to Test

✅ Happy path for all HTTP methods (GET, POST, PUT, DELETE)
✅ HTTP status codes
✅ Response body with all fields
✅ Authentication and authorization
✅ Jakarta Bean Validation (from OpenAPI spec)
✅ **MANDATORY**: Test all GlobalExceptionHandler cases (404, 403, 400)

## Important: Use Real Database Interactions

**Controller integration tests MUST interact with the real database/repository, NOT mocks.**

- ✅ Use `TestRestTemplate` with `RANDOM_PORT` web environment
- ✅ Set up test data in `setup()` using `DSLContext` 
- ✅ Verify database state in `then:` blocks
- ❌ Do NOT use `MockMvc` with `MOCK` web environment
- ❌ Do NOT mock repository services (CompanyLookupService, etc.)
- ❌ Do NOT use `@MockBean` for services that query the database

**Why?** Controller tests verify the full integration: HTTP → Controller → Service → Repository → Database. Mocking breaks this chain and hides real integration issues.

## What to Mock vs What Must Be Real

**Mock ONLY these raw API clients** (in `BaseIntegrationTest`):
- `MailgunMessagesApi` — Mailgun SDK
- `PaymentClient` — payment provider HTTP client

**NEVER mock these** — use real implementations:
- `S3Client`, `S3Presigner` — real via LocalStack Testcontainer
- Any service that queries the database (repositories, lookup services, sync services)
- Any service that composes other services (EmailService, OrderNotificationService, etc.)
- StorageService wrappers (they use real S3Client via LocalStack)
- RedisStreamPublisher (uses real Redis via Testcontainers)

---

## Setup Pattern

```groovy
class CustomerControllerSpec extends BaseIntegrationTest {

    @Autowired
    TestRestTemplate restTemplate

    @Autowired
    DSLContext dsl

    @Shared
    Long companyId

    def setup() {
        companyId = TestSecurityConfiguration.TEST_COMPANY_ID
        // Set up real database data - services will query this
        dsl.insertInto(Tables.COMPANIES)
            .set([id: companyId, name: "Test Company", email: "test@test.com", support_email: "support@test.com"])
            .onDuplicateKeyIgnore()
            .execute()
    }

    def cleanup() {
        // Clean up in reverse order of foreign keys
        dsl.deleteFrom(Tables.CUSTOMERS).execute()
        dsl.deleteFrom(Tables.COMPANIES).execute()
    }
}
```

**Note:** Services like `CompanyLookupService` query the database via repositories. Ensure all required fields (e.g., `support_email`) are set in `setup()` so these queries succeed.

---

## BDD Formatting: Proper Nesting

**CRITICAL:** BDD blocks (`given:`, `when:`, `then:`, `and:`) are **parent blocks**. All statements within them **MUST be indented** to show they belong to that block.

```groovy
// ✅ CORRECT: Statements nested under BDD blocks
def "test name"() {
    given: "description"
        // All statements indented here
        def variable = value
        
    and: "additional setup"
        // More indented statements
        
    when: "action"
        // Action statements indented
        
    then: "verification"
        // Assertions indented
        condition == true
        
    and: "more verification"
        // More assertions indented
        anotherCondition == true
}

// ❌ WRONG: Statements not indented
def "test name"() {
    given: "description"
    def variable = value  // Not indented - WRONG!
    
    when: "action"
    def result = action()  // Not indented - WRONG!
    
    then: "verification"
    result == expected  // Not indented - WRONG!
}
```

---

## GET Request Pattern

```groovy
def "GET /v1/customers/{id} returns customer with all fields"() {
    given: "a customer exists"
        def customerId = dsl.insertInto(Tables.CUSTOMERS)
            .set([company_id: companyId, name: "Test Customer", email: "test@test.com"])
            .returning(Tables.CUSTOMERS.ID)
            .fetchOne()
            .id

    and: "auth headers"
        def headers = new HttpHeaders()
        headers.setBearerAuth(TestSecurityConfiguration.getTestToken())
        headers.add("X-Company-Id", companyId.toString())

    when: "fetching the customer"
        def response = restTemplate.exchange("/v1/customers/${customerId}", HttpMethod.GET, new HttpEntity<>(headers), Customer)

    then: "returns 200 with all fields"
        response.statusCode == HttpStatus.OK
        with(response.body) {
            id == customerId
            name == "Test Customer"
            email == "test@test.com"
            tag != null
            status != null
            createdAt != null
        }
}
```

---

## POST Request Pattern (with CSRF)

```groovy
def "POST /v1/customers creates customer"() {
    given: "csrf and auth headers"
        def (csrfToken, csrfCookie) = initializeCsrfToken(restTemplate)
        def headers = createAuthHeaders(csrfToken, csrfCookie)
        headers.add("X-Company-Id", companyId.toString())

    and: "a valid request"
        def request = new CustomerCreate(name: "New Customer", email: "new@test.com", tag: CustomerTagEnum.RETAIL)
        def entity = new HttpEntity<>(request, headers)

    when: "creating the customer"
        def response = restTemplate.exchange("/v1/customers", HttpMethod.POST, entity, Customer)

    then: "returns 201 CREATED with all fields"
        response.statusCode == HttpStatus.CREATED
        with(response.body) {
            id != null
            name == "New Customer"
            email == "new@test.com"
            tag != null
            status != null
            createdAt != null
            updatedAt == null  // Not set on creation
        }
}
```

**Note:** All statements under `given:`, `and:`, `when:`, `then:` are indented to show they belong to those blocks.

---

## Test ALL Fields in Successful Calls

**MANDATORY:** For successful POST/GET/PUT operations, verify **ALL fields** returned in the response are correctly set.

```groovy
def "POST /v1/customers should create a customer with all fields"() {
    given: "csrf and auth headers"
        def (csrfToken, csrfCookie) = initializeCsrfToken(restTemplate)
        def headers = createAuthHeaders(csrfToken, csrfCookie)
        headers.add("X-Company-Id", companyId.toString())

    and: "a request with all fields"
        def address = new CustomerCreate.Address()
        address.setAddress("123 Main St")
        address.setCity("Toronto")
        address.setStateOrProvince("ON")
        address.setPostalCode("M5H 2N2")
        address.setCountry("CA")
        
        def createDto = new CustomerCreate(
            name: "Jane Smith",
            email: "jane.smith@example.com",
            phone: "+1-555-987-6543",
            tag: CustomerTagEnum.WHOLESALE,
            notes: "Primary contact for billing",
            address: address,
            currencyCode: "USD"
        )
        def entity = new HttpEntity<>(createDto, headers)

    when: "creating the customer"
        def response = restTemplate.exchange("/v1/customers", HttpMethod.POST, entity, String)

    then: "returns 201 CREATED with all fields set"
        response.statusCode == HttpStatus.CREATED
        def customer = objectMapper.readValue(response.body, Customer)
        with(customer) {
            id != null
            name == "Jane Smith"
            email == "jane.smith@example.com"
            phone == "+1-555-987-6543"
            tag == CustomerTagEnum.WHOLESALE
            notes == "Primary contact for billing"
            status != null
            currencyCode == "USD"
            createdAt != null
            updatedAt == null  // Not set on creation
            provider == null  // Platform-created customer
            
            // Verify nested objects
            address != null
            address.address == "123 Main St"
            address.city == "Toronto"
            address.stateOrProvince == "ON"
            address.postalCode == "M5H 2N2"
            address.country == "CA"
        }
}
```

**Why:** Incomplete field assertions hide bugs. Every field must be verified to ensure the API contract is correctly implemented.

---

## PUT Request Pattern

```groovy
def "PUT /v1/customers/{id} updates customer"() {
    given: "an existing customer"
        def customerId = dsl.insertInto(Tables.CUSTOMERS)
            .set([company_id: companyId, name: "Original", email: "orig@test.com"])
            .returning(Tables.CUSTOMERS.ID)
            .fetchOne()
            .id

    and: "csrf and auth headers"
        def (csrfToken, csrfCookie) = initializeCsrfToken(restTemplate)
        def headers = createAuthHeaders(csrfToken, csrfCookie)
        headers.add("X-Company-Id", companyId.toString())

    and: "update request"
        def request = new CustomerUpdate(name: "Updated Name")
        def entity = new HttpEntity<>(request, headers)

    when: "updating the customer"
        def response = restTemplate.exchange("/v1/customers/${customerId}", HttpMethod.PUT, entity, Void)

    then: "returns 204 NO CONTENT"
        response.statusCode == HttpStatus.NO_CONTENT

    and: "customer is updated in database"
        def updated = dsl.selectFrom(Tables.CUSTOMERS).where(Tables.CUSTOMERS.ID.eq(customerId)).fetchOne()
        updated.name == "Updated Name"
}
```

---

## DELETE Request Pattern

```groovy
def "DELETE /v1/customers/{id} deletes customer"() {
    given: "an existing customer"
        def customerId = dsl.insertInto(Tables.CUSTOMERS)
            .set([company_id: companyId, name: "To Delete", email: "delete@test.com"])
            .returning(Tables.CUSTOMERS.ID)
            .fetchOne()
            .id

    and: "csrf and auth headers"
        def (csrfToken, csrfCookie) = initializeCsrfToken(restTemplate)
        def headers = createAuthHeaders(csrfToken, csrfCookie)
        headers.add("X-Company-Id", companyId.toString())
        def entity = new HttpEntity<>(headers)

    when: "deleting the customer"
        def response = restTemplate.exchange("/v1/customers/${customerId}", HttpMethod.DELETE, entity, Void)

    then: "returns 204 NO CONTENT"
        response.statusCode == HttpStatus.NO_CONTENT

    and: "customer no longer exists"
        def deleted = dsl.selectFrom(Tables.CUSTOMERS).where(Tables.CUSTOMERS.ID.eq(customerId)).fetchOne()
        deleted == null
}
```

---

## 404 Not Found Pattern

```groovy
def "GET /v1/customers/{id} returns 404 for non-existent customer"() {
    given: "auth headers"
        def headers = new HttpHeaders()
        headers.setBearerAuth(TestSecurityConfiguration.getTestToken())
        headers.add("X-Company-Id", companyId.toString())
        def entity = new HttpEntity<>(headers)

    when: "fetching non-existent customer"
        def response = restTemplate.exchange("/v1/customers/999999", HttpMethod.GET, entity, String)

    then: "returns 404"
        response.statusCode == HttpStatus.NOT_FOUND
}
```

