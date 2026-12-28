# Mocking Patterns

## 1. Mocks for Repositories, REAL Mappers

```groovy
class CustomerServiceSpec extends Specification {
    CustomerRepository repository
    CustomerMapper mapper  // Use REAL mapper instance
    NotificationService notificationService
    CustomerService service

    def setup() {
        repository = Mock()
        mapper = new CustomerMapper()  // REAL instance - test field mapping!
        notificationService = Mock()
        service = new CustomerServiceImpl(repository, mapper, notificationService)
    }
}
```

**Why:** REAL mappers catch bugs when fields are added/removed. Never mock mappers.

---

## 2. Mocking Static Methods (SecurityUtils)

```groovy
import org.mockito.MockedStatic
import org.mockito.Mockito

class ItemServiceSpec extends Specification {
    MockedStatic<SecurityUtils> securityUtilsMock

    def setup() {
        securityUtilsMock = Mockito.mockStatic(SecurityUtils.class)
        securityUtilsMock.when({ SecurityUtils.getSubjectFromJwt() }).thenReturn("test@example.com")
    }

    def cleanup() {
        securityUtilsMock?.close()  // CRITICAL: always close in cleanup
    }
}
```

---

## 3. ObjectMapper Configuration

Application code is on Jackson 3 (`tools.jackson.databind`). Build a real mapper with its defaults; Jackson 3
reads and writes `java.time` types without a module.

```groovy
import tools.jackson.databind.ObjectMapper
import tools.jackson.databind.json.JsonMapper

ObjectMapper objectMapper = new JsonMapper()

def setup() {
    service = new MyServiceImpl(..., objectMapper)
}
```

A spec that depends on the app mapper's settings (null fields left out, unknown enum values read as `null`, the
strict `OrderCreateRequest` body) tests `JacksonConfig` in the application module, as `JacksonConfigSpec` does.
Hand-built mappers (`OrderMapper`, `InvoiceMapper` and others) use the shared lenient `JsonMapper` from
the shared models module internally, so their specs pass no mapper.

---

## 4. Use Real Instances for Value Objects

```groovy
// ❌ WRONG — Don't mock records/value objects
def companyInfo = Mock(CustomerInfo) { getSupportEmail() >> "inbox@company.com" }

// ✅ RIGHT — Create real record instance
def companyInfo = new CustomerInfo(companyId, "inbox@company.com", "owner@company.com", "Test Company")
```

---

## 5. Create COMPLETE Test Objects

```groovy
// ❌ WRONG — Sparse object hides mapping bugs
private static Item createItem(String id) {
    Item.builder().id(id).build()
}

// ✅ RIGHT — Complete object verifies all fields map correctly
private static Item createItem(String id, Long companyId) {
    Item.builder()
        .id(id)
        .companyId(companyId)
        .connectionId("conn-1")
        .name("Test Product")
        .code("TEST-001")
        .unitPrice(new BigDecimal("99.99"))
        .active(true)
        .createdAt(OffsetDateTime.now())
        .build()
}
```

