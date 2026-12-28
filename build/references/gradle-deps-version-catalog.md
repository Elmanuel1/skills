# Version Catalog Reference

The version catalog at `gradle/libs.versions.toml` is the single source of truth for all dependency versions.

## File Location

```
gradle/libs.versions.toml
```

## TOML Sections

### [versions]

Declare version strings. Use kebab-case names:

```toml
[versions]
spring-boot = "4.1.1"
mapstruct = "1.5.5.Final"
swagger-annotations = "2.2.26"
```

### [libraries]

Declare library coordinates. Reference versions with `version.ref`:

```toml
[libraries]
swagger-annotations = { module = "io.swagger.core.v3:swagger-annotations", version.ref = "swagger-annotations" }
mapstruct = { module = "org.mapstruct:mapstruct", version.ref = "mapstruct" }
```

### [plugins]

Declare Gradle plugin coordinates:

```toml
[plugins]
spring-boot = { id = "org.springframework.boot", version.ref = "spring-boot" }
spring-dep-mgmt = { id = "io.spring.dependency-management", version.ref = "spring-dep-mgmt" }
openapi-generator = { id = "org.openapi.generator", version.ref = "openapi-generator" }
```

## Usage in build.gradle

### Libraries

TOML names map to Groovy accessors with dots replacing hyphens:

| TOML key | Groovy accessor |
|----------|-----------------|
| `spring-boot-starter-web` | `libs.spring.boot.starter.web` |
| `swagger-annotations` | `libs.swagger.annotations` |
| `jackson2-databind` | `libs.jackson2.databind` |

```groovy
dependencies {
    implementation libs.swagger.annotations
    implementation libs.mapstruct
    testImplementation libs.spock.core
}
```

### Version References

A version is read as a string only where Gradle requires coordinates, such as a `mavenBom` import:

```groovy
mavenBom "org.springframework.boot:spring-boot-dependencies:${libs.versions.spring.boot.get()}"
```

Dependency declarations always use the library alias, never interpolated coordinates.

**IMPORTANT**: Always use `.get()` when accessing version values. Without it, you get a Provider object instead of the version string.

### Plugins

```groovy
plugins {
    alias(libs.plugins.spring.boot)
    alias(libs.plugins.spring.dep.mgmt)
    alias(libs.plugins.openapi.generator)
}
```

## Naming Conventions

- Use **kebab-case** in TOML keys: `spring-boot-starter-web`
- Group related libraries by comment sections in the TOML file
- Use the same version ref for related libraries (e.g., all `aws-*` modules use the `aws-sdk` version)

## Adding a New Dependency

1. Add version to `[versions]` if not already present (skip for a BOM-managed module)
2. Add library entry to `[libraries]` with `version.ref` (no version for a BOM-managed module)
3. Use `libs.<name>` in build.gradle
4. Run `./gradlew build -x test` to verify resolution

## Common Mistakes

### Using `.get()` in the wrong place

```groovy
// WRONG — .get() is only for version strings
implementation libs.swagger.annotations.get()

// CORRECT — library aliases are used directly
implementation libs.swagger.annotations
```

### Mixing catalog and hardcoded versions

```groovy
// WRONG — defeats the purpose of the catalog
implementation "com.fasterxml.jackson.core:jackson-databind:2.15.2"

// CORRECT — use the catalog entry
implementation libs.jackson.databind

// OR if no catalog entry exists, add one first in libs.versions.toml
```
