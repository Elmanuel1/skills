
# Gradle Dependency Management

Manage all dependencies through the Gradle version catalog. Every dependency in a build.gradle file is a
catalog alias (`libs.*`), including BOM-managed ones. Never write coordinates or versions as strings.

## CRITICAL RULE: Every Dependency Is a Catalog Alias

**NEVER** write a dependency as a string in a `build.gradle` file, with or without a version. Every
dependency MUST be an entry in `gradle/libs.versions.toml`, referenced as `libs.*`. A BOM-managed
module gets a catalog entry without a version.

```groovy
// WRONG - hardcoded version
implementation 'com.fasterxml.jackson.core:jackson-databind:2.15.2'
implementation "org.springframework.boot:spring-boot-autoconfigure:3.5.5"

// WRONG - string coordinates, even when a BOM supplies the version
implementation 'org.springframework:spring-web'
implementation "io.swagger.core.v3:swagger-annotations:${libs.versions.swagger.annotations.get()}"

// CORRECT - version catalog alias
implementation libs.jackson.databind
implementation libs.spring.boot.starter.web

// CORRECT - BOM-managed module, version-less catalog entry
implementation libs.spring.web
implementation platform(libs.spring.boot.dependencies)
```

## Version Catalog Structure

The version catalog lives at `gradle/libs.versions.toml` with three sections:

1. **[versions]** — Declare version numbers
2. **[libraries]** — Declare library coordinates with version references
3. **[plugins]** — Declare plugin coordinates with version references

See [the version catalog reference](gradle-deps-version-catalog.md) for the full reference.

## How to Add a New Dependency

### Step 1: Check if it already exists

Search the version catalog first:

```
Grep pattern="<artifact-name>" path="gradle/libs.versions.toml"
```

### Step 2: Add to version catalog if missing

Add to `gradle/libs.versions.toml` in the appropriate section:

```toml
[versions]
new-lib = "1.2.3"

[libraries]
new-lib = { module = "com.example:new-lib", version.ref = "new-lib" }
```

### Step 3: Use in build.gradle

```groovy
implementation libs.new.lib
```

## BOM-Managed Dependencies

When a BOM (Bill of Materials) is imported, its managed dependencies get a catalog entry **without** a
version, so the BOM decides it:

```toml
[libraries]
spring-web = { module = "org.springframework:spring-web" }
spring-boot-dependencies = { module = "org.springframework.boot:spring-boot-dependencies", version.ref = "spring-boot" }
```

### RULE: Use `platform()` for New Modules

New modules MUST use Gradle's native `platform()` to import BOMs. Do NOT use the `spring-dep-mgmt` plugin or `dependencyManagement { mavenBom }` block.

```groovy
// WRONG — do not use in new modules
plugins {
    alias(libs.plugins.spring.dep.mgmt)
}
dependencyManagement {
    imports {
        mavenBom "org.springframework.boot:spring-boot-dependencies:..."
    }
}

// CORRECT — use platform() in dependencies
dependencies {
    implementation platform(libs.spring.boot.dependencies)
    implementation libs.spring.web  // version resolved by platform
}
```

> **Note:** Existing modules still use `mavenBom` via the root `subprojects` block. Do not refactor existing modules — only apply `platform()` to new ones.

### Spring Boot BOM

These modules have their versions managed by the Spring Boot BOM, so their catalog entries carry no
version:

```groovy
implementation libs.spring.web
implementation libs.spring.context
implementation libs.jakarta.annotation.api
implementation libs.jakarta.servlet.api
implementation libs.hibernate.validator
implementation libs.jackson.annotations
```

Libraries NOT managed by a BOM get a `[versions]` entry and a `version.ref`:

```groovy
implementation libs.swagger.annotations
implementation libs.jakarta.validation.api
```

The one place a version is read as a string is a `mavenBom` import in a `dependencyManagement` block,
which takes coordinates: `mavenBom "org.springframework.boot:spring-boot-dependencies:${libs.versions.spring.boot.get()}"`.

See [the BOM reference](gradle-deps-bom.md) for BOM patterns and which dependencies are managed.

## Plugin Management

Declare plugins in the version catalog and reference with `alias()`:

```groovy
// WRONG
plugins {
    id 'io.spring.dependency-management' version '1.1.7'
}

// CORRECT
plugins {
    alias(libs.plugins.spring.dep.mgmt)
}
```

## Quick Checklist

Before submitting any build.gradle change:

1. No dependency is written as a string in build.gradle; every one is a `libs.*` alias
2. Every dependency has a corresponding entry in `libs.versions.toml`
3. BOM-managed dependencies have a catalog entry with no version
4. New modules use `platform(libs.*)`, not `mavenBom`
5. Plugins use `alias(libs.plugins.*)` syntax (the only exception: plugins in `settings.gradle`, which cannot read the catalog)
6. Version references use `libs.versions.*.get()` only where a string is required (`mavenBom`)
