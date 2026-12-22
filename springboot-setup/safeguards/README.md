# __NAME__

Spring Boot, built with Gradle. Tests are Spock.

```bash
./gradlew bootRun          # run
./gradlew test             # tests and architecture rules
./gradlew spotlessApply    # fix imports and whitespace
./gradlew build            # everything the pre-commit hook and CI check
```

Run `git config core.hooksPath .githooks` once after cloning.

## What fails the build

| Check | Where |
|---|---|
| A dependency version or artifact that is not locked and checksummed | `gradle.lockfile`, `gradle/verification-metadata.xml` |
| A possible null dereference | `gradle/nullaway.gradle` |
| A call to an API marked for removal | `gradle/removal-warnings.gradle` |
| A coding rule: no `else`, no nested `if`, no swallowed exception, no SQL concatenation, no dead code | `config/pmd/rules.xml` |
| A layering, naming or dependency rule | `ArchitectureRulesSpec` |
| A production file over 200 lines | `gradle/file-size.gradle` |
| Line coverage under 80% | `gradle/coverage.gradle` |
| Unused imports, trailing whitespace | `gradle/spotless.gradle` |

## Add or change a dependency

Put the version in `gradle/libs.versions.toml`, use the `libs.*` alias in `build.gradle`, then rewrite the lockfile and
checksums and commit both:

```bash
GRADLE_USER_HOME="$(mktemp -d)" ./gradlew --no-daemon resolveAndLockAll testClasses build -x test -x jacocoTestReport -x jacocoTestCoverageVerification --write-locks --write-verification-metadata sha256
```

The empty Gradle home matters: Gradle leaves artifacts that are already cached out of the checksums, and CI then fails.
