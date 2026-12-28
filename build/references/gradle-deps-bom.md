# BOM (Bill of Materials) Dependency Management

BOMs centrally manage versions for a set of related dependencies. When a BOM is imported, its managed dependencies get a catalog entry without a version, and build.gradle uses the `libs.*` alias.

## Spring Boot BOM

### New modules: use `platform()`

New modules MUST use Gradle's native `platform()`:

```groovy
dependencies {
    implementation platform(libs.spring.boot.dependencies)
}
```

### Existing modules (legacy)

Existing modules use the `spring-dep-mgmt` plugin via the root `subprojects` block:

```groovy
apply plugin: 'io.spring.dependency-management'
dependencyManagement {
    imports {
        mavenBom "org.springframework.boot:spring-boot-dependencies:${libs.versions.spring.boot.get()}"
    }
}
```

> Do not add `mavenBom` to new modules. Do not refactor existing modules.

### BOM-Managed Dependencies (Version-less Catalog Entries)

These modules have their versions managed by the Spring Boot BOM. Each gets a catalog entry without a
version, for example `spring-web = { module = "org.springframework:spring-web" }`:

**Spring Framework:**
- `org.springframework:spring-web`
- `org.springframework:spring-context`
- `org.springframework:spring-tx`
- `org.springframework:spring-jdbc`

**Jakarta:**
- `jakarta.annotation:jakarta.annotation-api`
- `jakarta.servlet:jakarta.servlet-api`

**Jackson:**
- `com.fasterxml.jackson.core:jackson-annotations` (`libs.jackson.annotations`, shared by Jackson 2 and 3)
- `tools.jackson.core:jackson-databind` (`libs.jackson.databind`, Jackson 3, used by application code)
- `com.fasterxml.jackson.core:jackson-databind` (`libs.jackson2.databind`, Jackson 2, only for the generated OpenAPI module and code that still needs it)
- `com.fasterxml.jackson.datatype:jackson-datatype-jsr310` (`libs.jackson2.datatype.jsr310`, Jackson 2, only for the generated OpenAPI module)

**Validation:**
- `org.hibernate.validator:hibernate-validator`

**Spring Boot Starters:**
- `org.springframework.boot:spring-boot-starter-web`
- `org.springframework.boot:spring-boot-starter-test`
- `org.springframework.boot:spring-boot-starter-data-jpa`
- All other `spring-boot-starter-*` modules

### NOT BOM-Managed (Version Required)

These libraries are NOT in the Spring Boot BOM and need a `[versions]` entry and a `version.ref`:

```groovy
implementation libs.swagger.annotations
implementation libs.jakarta.validation.api
implementation libs.mapstruct
implementation libs.resilience4j.spring.boot4
```

## How to Check if a Dependency is BOM-Managed

1. Run `./gradlew :libs:<module>:dependencies --configuration compileClasspath`
2. Look for the dependency in the output. If it shows a resolved version without the catalog entry setting one, it's BOM-managed
3. If the build fails with "Could not resolve" when the catalog entry has no version, it's NOT BOM-managed

## Example of an additional BOM

### Spring Cloud AWS BOM

```groovy
implementation platform(libs.spring.cloud.aws.bom)
implementation libs.spring.cloud.aws.parameter.store
```

Manages: `spring-cloud-aws-starter-parameter-store` and other `io.awspring.cloud` modules.
