---
name: springboot-setup
description: Set up a new Spring Boot project in Java with Gradle and every build safeguard on from the first commit. Use when asked to set up, create, start, scaffold or bootstrap a Spring Boot (or Spring, or Java Gradle) project, service, API or command-line app. Generates it with commands and looks every version up at run time.
---

# Spring Boot setup

Run the script. Do not write a build file, wrapper or version by hand, and do not take a version from memory.

```bash
python3 <this skill's folder>/scripts/new-project.py <target-dir> <base-package> --deps web,validation,actuator,lombok
```

1. **Pick the package** from the repo or the request. The last part of `<target-dir>` becomes the project name.
2. **Pick the dependencies.** `--deps` takes Spring Initializr ids; `curl -s https://start.spring.io` lists them. Add
   only what the task needs. A library the Spring Boot BOM manages but Initializr does not list goes in `--add`. A
   command-line task that reads JSON: `--deps lombok --add org.springframework.boot:spring-boot-starter-jackson`. The
   script stops for a dependency that needs a build plugin of its own, such as `native` or `vaadin`.
   It always makes a Java project on Spring Boot 4 and the newest long-term-support Java. When the task demands another
   version or language, do not run it: say so and agree on another setup first.
3. **Run it in the background** and read the requirements meanwhile. It downloads every dependency once to checksum it,
   so it takes a few minutes. The target may already hold files such as a README; a README or `.gitignore` is kept. It
   stops if there is already a build file, a `src` folder or another file it would write, so code written meanwhile
   goes in a folder outside the target.
4. **Report** the versions it printed, that `./gradlew build` passed, and whether the pre-commit hook is active: the
   script's last line says when it is not, and why. Then run `./gradlew build` yourself before each commit. Commit when
   asked, or when the workflow you follow commits per slice, with the setup as its own first commit.

## What the script runs

- Spring Initializr generates the project with the newest Spring Boot 4 release and the newest long-term-support Java.
- The downloaded wrapper is checked against Gradle's published checksum before it runs.
- `./gradlew wrapper` writes the wrapper for the current Gradle release, with its published checksum.
- Spotless, PMD, NullAway, Error Prone, JaCoCo, ArchUnit, Spock and the CI actions are looked up and set to their
  newest stable release. All versions land in `gradle/libs.versions.toml`.
- `./gradlew resolveAndLockAll ... --write-locks --write-verification-metadata sha256` writes the lockfile and
  checksums.
- `./gradlew build` proves the project is green. All of this happens in a temporary folder, so a failure leaves the
  target as it was.
- `git config core.hooksPath .githooks` turns on the pre-commit build, unless the repository has hooks of its own.

## What then fails the build

| Safeguard | Fails on |
|---|---|
| Locking and verification | a dependency that is not locked and checksummed |
| NullAway | a possible null dereference |
| Removal warnings | a call to an API marked for removal |
| PMD | `else`, nested `if`, tangled methods (cognitive complexity over 10), swallowed exceptions, SQL built from strings, subqueries, `@SuppressWarnings`, `Optional` parameters, defaults in properties classes, dead code |
| ArchUnit | a class outside `<layer>.<entity>`, broken layering, a service or repository class with no interface, a service that does not use exactly one repository or uses another entity's, a model or service tied to the web layer or a vendor client, a public service method nothing calls, a method used just once by its own class, more than 5 dependencies, `UnsupportedOperationException`, layer cycles, field injection, `@Value`, generic exceptions, misplaced names |
| File size | a production file over 200 lines, not counting package and import lines |
| JaCoCo | line coverage under 80% |
| Spotless | unused imports, trailing whitespace |
| Pre-commit hook and CI | any of the above; CI also blocks fixable HIGH and CRITICAL vulnerabilities |

## Working in the project

- **Fix the code, never the safeguard.** No suppression, exclusion, raised limit or `--no-verify` without asking.
- Packages are `<base>.<layer>.<entity>`, with the layers `apis`, `services`, `repositories` and `models`:
  `BankEventService` lives in `services.bankevent`. The rules live in `models`. Shared code lives in `exception` (with
  the one handler that maps exceptions to HTTP), `config`, `database` or `clients`, and `Application` in `<base>`.
- `<Entity>Service` and `<Entity>Repository` are interfaces, each with an `<Entity>...Impl`. A service uses exactly one
  repository, its own. Logic with no stored data is not a service: put it in `models.<entity>`.
- An exception builds its own message from the values it is given: `new InsufficientFundsException(id)`.
- A new dependency goes through the version catalog, then the lock command in the project's README.
- Run the service with `./gradlew bootRun`. It picks the project's Java; a plain `java -jar` may pick an older one.
- `JdbcClient ... .list()` returns nullable items to NullAway; end with
  `.stream().map(Objects::requireNonNull).toList()`.
- A JSON body with `1.5` or `"5"` for a whole number is accepted and changed by default. To refuse it, set
  `spring.jackson.deserialization.accept-float-as-int: false` and `spring.jackson.mapper.allow-coercion-of-scalars:
  false`.
- H2 in a file can lose about a second of commits on a power cut, and a lock wait fails after 1 second. When that
  matters, add `;WRITE_DELAY=0;LOCK_TIMEOUT=10000` to its URL.
- An annotation that controllers share, such as the checks on a header, goes in `config`.
- Asking Initializr for `h2` also adds its web console. Remove that dependency and lock again unless it is needed.
- `./gradlew spotlessApply` fixes formatting. `./gradlew test` is the quick loop; `./gradlew build` is the full check.

After changing this skill, prove that every safeguard still fires:

```bash
python3 <this skill's folder>/evals/prove-safeguards.py <a project the script made>
```
