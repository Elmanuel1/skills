
# Flyway Migration Skill

Write Flyway SQL migrations, bump the version of the module that publishes the jOOQ classes (`<jooq-module>` below), update the CHANGELOG, and regenerate jOOQ classes.

The module's folder name must end in `jooq-classes`, such as `libs/jooq-classes`. For another name, change `jooq-classes` in the `review` skill's
`scripts/mechanical-checks.sh` and in `scripts/ai-checks/rules.toml` (see the `ci-checks` skill), or the checks fail a correct migration PR.

## CRITICAL: Separate PR Rule

**Flyway migrations MUST always be in a separate, dedicated PR.** Never bundle a migration with application code changes.

A migration PR contains exactly these 3 file changes:
1. `flyway/V{x.y}__{description}.sql` — the migration
2. `libs/<jooq-module>/gradle.properties` — bump `moduleVersion`
3. `libs/<jooq-module>/CHANGELOG.md` — new entry at top

**DO NOT bump `gradle/libs.versions.toml` in the migration PR.** The version catalog references the published artifact on GitHub Packages. The new version does not exist there until CI builds and publishes this PR. The `libs.versions.toml` bump happens in a **follow-up PR** after the migration PR is merged and the artifact is published.

**CI enforces this**: if `flyway/*` changes without a version bump in `gradle.properties`, the PR will be rejected.

## Step-by-Step Workflow

### 1. Find the next migration version

```bash
ls flyway/V* | sort -V | tail -5
```

Pick the next available minor version (e.g., if latest is `V1.16`, use `V1.17`).

### 2. Write the migration SQL

File: `flyway/V{x.y}__{description}.sql`

SQL rules:
- `IF NOT EXISTS` on CREATE TABLE
- Explicit `NOT NULL` — never rely on defaults
- `DEFAULT` for timestamps, status fields, version counters
- UUID primary keys: `id VARCHAR(36) PRIMARY KEY DEFAULT gen_random_uuid()`
- Timestamps: `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- Version column: `version INTEGER NOT NULL DEFAULT 0`
- Named foreign keys: `CONSTRAINT fk_{table}_{ref_table} FOREIGN KEY ...`
- Named indexes: `CREATE INDEX idx_{table}_{column} ON ...`
- Tenant-scoped tables: `company_id BIGINT NOT NULL` with index

### 3. Bump the version

Read current version from `libs/<jooq-module>/gradle.properties`, increment the patch number:

```properties
moduleVersion=<x.y.z>
```

### 4. Update CHANGELOG.md

Add a new entry at the top of `libs/<jooq-module>/CHANGELOG.md`:

```markdown
## [<x.y.z>] - YYYY-MM-DD
### Added
- V1.17: description of what the migration does
```

Use today's date. Follow the existing format — `### Added` for new tables/columns, `### Changed` for modifications, `### Fixed` for corrections.

### 5. Regenerate jOOQ and verify

```bash
# Regenerate jOOQ classes
./gradlew :libs:<jooq-module>:build --rerun-tasks --no-configuration-cache

# Publish to mavenLocal so downstream modules can compile
./gradlew :libs:<jooq-module>:publishToMavenLocal --no-configuration-cache

# Verify generated records exist
ls libs/<jooq-module>/build/generated-src/jooq/main/com/example/models/jooq/tables/records/
```

### 6. Create the PR

Branch naming: `db/migration-v{x.y}-{short-description}`

The PR should contain ONLY the 3 files listed above. No Java code, no test changes, no `libs.versions.toml` bump.

## After Merge: Bump `libs.versions.toml`

After the migration PR is merged and CI publishes the new `<jooq-module>` artifact to GitHub Packages, create a follow-up PR (or include in the next application code PR) that bumps `gradle/libs.versions.toml`:

```toml
<jooq-module> = "<x.y.z>"
```

This is when downstream modules can resolve the new version.

## Quick Checklist

Before submitting:
- [ ] Migration SQL follows naming and SQL conventions
- [ ] `gradle.properties` version bumped
- [ ] `CHANGELOG.md` entry added with today's date
- [ ] `libs.versions.toml` is **NOT** bumped (happens after merge)
- [ ] jOOQ regeneration succeeds (`./gradlew :libs:<jooq-module>:build --rerun-tasks`)
- [ ] No application code in the PR
