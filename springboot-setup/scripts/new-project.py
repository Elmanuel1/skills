#!/usr/bin/env python3
"""Creates a Spring Boot project with every build safeguard on.

    new-project.py <target-dir> <base-package> [--deps web,validation,actuator,lombok] [--add group:artifact ...]

Spring Initializr generates the project, Gradle writes its own wrapper, lockfile and checksums, and every version is
looked up when this runs. --deps takes Initializr dependency ids; --add takes a library the Spring Boot BOM manages.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

INITIALIZR = "https://start.spring.io"
CENTRAL = "https://repo.maven.apache.org/maven2"
PLUGIN_PORTAL = "https://plugins.gradle.org/m2"
SAFEGUARDS = Path(__file__).resolve().parent.parent / "safeguards"

PLUGINS = {
    "spotless": "com.diffplug.spotless",
    "errorprone": "net.ltgt.errorprone",
    "foojay": "org.gradle.toolchains.foojay-resolver-convention",
}
TOOLS = {
    "archunit": "com.tngtech.archunit:archunit",
    "jacoco": "org.jacoco:org.jacoco.core",
    "pmd": "net.sourceforge.pmd:pmd-java",
    "errorprone-core": "com.google.errorprone:error_prone_core",
    "nullaway": "com.uber.nullaway:nullaway",
}
KNOWN_PLUGINS = {"java", "org.springframework.boot", "io.spring.dependency-management"}
# A target may already have these; any other file in the way could change the build that was checked.
MAY_EXIST = {"README.md", ".gitignore", ".gitattributes"}
SPOCK = "org.spockframework:spock-core"
RESOLVE = ["resolveAndLockAll", "testClasses", "build", "-x", "test", "-x", "jacocoTestReport",
           "-x", "jacocoTestCoverageVerification", "--write-locks", "--write-verification-metadata", "sha256"]


def run(*command, cwd=None, env=None):
    subprocess.run(command, cwd=cwd, env=env, check=True)


def output(*command):
    return subprocess.run(command, check=True, stdout=subprocess.PIPE).stdout.decode()


def fetch(url, *args):
    return output("curl", "-fsSL", "--retry", "2", "--max-time", "30", url, *args)


def newest(versions, pattern=r"\d+(\.\d+)*"):
    stable = [v for v in versions if re.fullmatch(pattern, v)]
    if not stable:
        raise SystemExit(f"No stable version matches {pattern} in {versions[-5:]}")
    return max(stable, key=lambda v: [int(n) for n in re.findall(r"\d+", v)])


def versions_of(repository, module):
    group, artifact = module.split(":")
    metadata = fetch(f"{repository}/{group.replace('.', '/')}/{artifact}/maven-metadata.xml")
    return re.findall(r"<version>([^<]+)</version>", metadata)


def action_pin(action):
    """The newest release of a GitHub Action as '<commit> # <tag>'; an annotated tag's commit is its ^{} line."""
    commits = {}
    for line in output("git", "ls-remote", "--tags", f"https://github.com/{action}").splitlines():
        commit, ref = line.split("\t")
        tag = ref.removeprefix("refs/tags/")
        if tag.endswith("^{}") or tag not in commits:
            commits[tag.removesuffix("^{}")] = commit
    tag = newest(list(commits), r"v?\d+\.\d+\.\d+")
    return f"{commits[tag]} # {tag}"


def look_up(actions):
    with ThreadPoolExecutor(8) as pool:
        gradle = pool.submit(lambda: json.loads(fetch("https://services.gradle.org/versions/current")))
        initializr = pool.submit(lambda: json.loads(fetch(f"{INITIALIZR}/metadata/client", "-H", "Accept: application/json")))
        plugins = {k: pool.submit(versions_of, PLUGIN_PORTAL, f"{p}:{p}.gradle.plugin") for k, p in PLUGINS.items()}
        tools = {k: pool.submit(versions_of, CENTRAL, m) for k, m in TOOLS.items()}
        spock = pool.submit(versions_of, CENTRAL, SPOCK)
        pins = {a: pool.submit(action_pin, a) for a in actions}

        # The safeguards are written for Spring Boot 4.
        boot = newest([v["id"].removesuffix(".RELEASE") for v in initializr.result()["bootVersion"]["values"]], r"4(\.\d+)+")
        bom = fetch(f"{CENTRAL}/org/springframework/boot/spring-boot-dependencies/{boot}/spring-boot-dependencies-{boot}.pom")
        groovy = re.search(r"<groovy\.version>(\d+)\.", bom).group(1)
        # Java 21, 25 and every fourth release after them are long-term support.
        offered = [int(j["id"]) for j in initializr.result()["javaVersion"]["values"]]
        java = max(v for v in offered if v >= 21 and v % 4 == 1)
        return {
            "gradle": gradle.result(),
            "java": str(java),
            "spring-boot": boot,
            # Spock publishes one build per Groovy major; it has to match the Groovy that Spring Boot manages.
            "spock": newest(spock.result(), rf"\d+(\.\d+)*-groovy-{groovy}\.0"),
            **{k: newest(f.result()) for k, f in {**plugins, **tools}.items()},
        }, {a: f.result() for a, f in pins.items()}


def convert_build(generated, versions, extra):
    """Turns the Initializr build file's dependencies into catalog aliases, and returns (dependencies block, catalog)."""
    libraries = {"spring-boot-dependencies": ("org.springframework.boot:spring-boot-dependencies", "spring-boot")}
    catalog_versions = {k: versions[k] for k in ("java", "spring-boot", "spock", "archunit", "jacoco", "pmd",
                                                 "errorprone-core", "nullaway")}
    lines, platforms = [], ["spring-boot-dependencies"]

    def alias(module, version=None):
        name = module.split(":")[1].replace(".", "-").replace("_", "-").lower()
        libraries[name] = (module, None)
        if version:
            catalog_versions[name] = version
            libraries[name] = (module, name)
        return name

    # The safeguards' build file replaces this one, so a plugin it does not have would be lost.
    unknown = set(re.findall(r"^\s*id '([^']+)'", generated, re.M)) - KNOWN_PLUGINS
    if unknown:
        raise SystemExit(f"These dependencies need build plugins this script does not set up: {', '.join(sorted(unknown))}. "
                         "Leave the dependency out, and add it with its plugin by hand afterwards.")

    properties = dict(re.findall(r"set\('(\w+)', \"([^\"]+)\"\)", generated))
    for module, key in re.findall(r"mavenBom \"([^:\"]+:[^:\"]+):\$\{(?:property\(')?(\w+)(?:'\))?\}\"", generated):
        platforms.append(alias(module, properties[key]))
    if len(platforms) - 1 != generated.count("mavenBom"):
        raise SystemExit("The Initializr build file imports a BOM in a form this script does not know:\n" + generated)

    declared = []
    block = re.search(r"^dependencies \{\n(.*?)^\}", generated, re.S | re.M).group(1)
    for line in filter(None, (l.strip() for l in block.splitlines())):
        match = re.fullmatch(r"(\w+) '([^:']+:[^:']+)(?::([^']+))?'", line)
        if not match:
            raise SystemExit(f"Unknown dependency line in the Initializr build file: {line}")
        declared.append((match[1], alias(match[2], match[3])))
    declared += [("implementation", alias(module)) for module in extra]
    declared += [("implementation", alias("org.jspecify:jspecify"))]
    for module in ("org.springframework.boot:spring-boot-starter-test", "org.apache.groovy:groovy"):
        declared.append(("testImplementation", alias(module)))
    for module, version in ((SPOCK, "spock"), ("org.spockframework:spock-spring", "spock"), (TOOLS["archunit"], "archunit")):
        name = alias(module)
        libraries[name] = (module, version)
        declared.append(("testImplementation", name))
    for tool in ("errorprone-core", "nullaway"):
        libraries[tool] = (TOOLS[tool], tool)
    declared = list(dict.fromkeys(declared))

    # Configurations that do not extend implementation need the BOMs themselves.
    separate = [c for c in ("annotationProcessor", "testAnnotationProcessor", "developmentOnly", "testAndDevelopmentOnly")
                if any(c == configuration for configuration, _ in declared)]
    for configuration in ["implementation", *separate]:
        lines += [f"    {configuration} platform(libs.{p.replace('-', '.')})" for p in platforms]
    lines += [f"    {configuration} libs.{name.replace('-', '.')}" for configuration, name in declared]

    catalog = ["[versions]", *(f'{k} = "{v}"' for k, v in catalog_versions.items()),
               f'spotless = "{versions["spotless"]}"', f'errorprone-plugin = "{versions["errorprone"]}"', "",
               "# A library without a version takes the one its BOM manages.", "[libraries]"]
    for name, (module, version) in libraries.items():
        reference = f', version.ref = "{version}"' if version else ""
        catalog.append(f'{name} = {{ module = "{module}"{reference} }}')
    catalog += ["", "[plugins]",
                'spring-boot = { id = "org.springframework.boot", version.ref = "spring-boot" }',
                f'spotless = {{ id = "{PLUGINS["spotless"]}", version.ref = "spotless" }}',
                f'errorprone = {{ id = "{PLUGINS["errorprone"]}", version.ref = "errorprone-plugin" }}']
    return "\n".join(lines), "\n".join(catalog) + "\n"


def add_safeguards(project, values, pins):
    renamed = {"githooks": ".githooks", "github": ".github"}
    package_dir = values["__PACKAGE__"].replace(".", "/")
    for source in (p for p in SAFEGUARDS.rglob("*") if p.is_file()):
        relative = source.relative_to(SAFEGUARDS)
        parts = [renamed.get(relative.parts[0], relative.parts[0]), *relative.parts[1:]]
        target = project / "/".join(parts).replace("__PKG__", package_dir)
        text = source.read_text()
        for placeholder, value in values.items():
            text = text.replace(placeholder, value)
        text = re.sub(r"([\w.-]+/[\w./-]+)@__LATEST__", lambda m: f"{m[1]}@{pins['/'.join(m[1].split('/')[:2])]}", text)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        shutil.copymode(source, target)


def lock_and_checksum(project):
    """Runs with an empty dependency cache, because Gradle leaves artifacts that are already cached out of the checksums."""
    gradle_home = Path(os.environ.get("GRADLE_USER_HOME", Path.home() / ".gradle"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as empty_home:
        for shared in ("wrapper", "jdks"):
            (gradle_home / shared).mkdir(parents=True, exist_ok=True)
            (Path(empty_home) / shared).symlink_to(gradle_home / shared)
        run("./gradlew", "-q", "--no-daemon", *RESOLVE, cwd=project, env={**os.environ, "GRADLE_USER_HOME": empty_home})


def check_wrapper(project, checksum):
    if checksum.strip() not in output("shasum", "-a", "256", str(project / "gradle/wrapper/gradle-wrapper.jar")):
        raise SystemExit("The Gradle wrapper jar does not match Gradle's published checksum.")


def check_starter_wrapper(project):
    """Before the downloaded wrapper runs: it is Gradle's own jar, and it downloads Gradle from Gradle's own site."""
    properties = (project / "gradle/wrapper/gradle-wrapper.properties").read_text()
    url = re.search(r"^distributionUrl=https\\://services\.gradle\.org/distributions/gradle-([\w.-]+)-(?:bin|all)\.zip$", properties, re.M)
    if not url:
        raise SystemExit("The starter's wrapper does not download Gradle from services.gradle.org.")
    check_wrapper(project, fetch(f"https://services.gradle.org/distributions/gradle-{url[1]}-wrapper.jar.sha256"))


def generated_files(project):
    files = (p.relative_to(project) for p in project.rglob("*") if p.is_file())
    return [f for f in files if f.parts[0] not in (".gradle", "build", "HELP.md")]


def turn_hook_on(target):
    """Returns why the pre-commit hook is not active, or None when it is."""
    if subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=target, capture_output=True).returncode != 0:
        run("git", "init", "-q", "-b", "main", cwd=target)
    if not (target / ".git").is_dir():
        return "the folder is inside another git repository, or is a linked worktree of one"
    chosen = subprocess.run(["git", "config", "--local", "core.hooksPath"], cwd=target, capture_output=True, text=True).stdout.strip()
    own_hooks = [h.name for h in (target / ".git/hooks").glob("*") if h.suffix != ".sample"]
    if chosen or own_hooks:
        return f"the repository already has its own hooks ({chosen or ', '.join(own_hooks)}); call .githooks/pre-commit from them"
    run("git", "config", "core.hooksPath", ".githooks", cwd=target)
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", type=Path)
    parser.add_argument("package")
    parser.add_argument("--deps", default="web,validation,actuator,lombok")
    parser.add_argument("--add", action="append", default=[], metavar="group:artifact")
    args = parser.parse_args()
    target = args.target.expanduser().resolve()
    name = target.name
    if not re.fullmatch(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+", args.package):
        raise SystemExit(f"Not a Java package with two or more parts: {args.package}")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9._-]*", name):
        raise SystemExit(f"Not a usable project name: {name}")
    if any((target / f).exists() for f in ("build.gradle", "build.gradle.kts", "settings.gradle", "pom.xml", "src")):
        raise SystemExit(f"{target} already holds a project; nothing was changed.")

    workflow = (SAFEGUARDS / "github/workflows/build.yml").read_text()
    actions = sorted({"/".join(a.split("/")[:2]) for a in re.findall(r"uses: ([\w./-]+)@__LATEST__", workflow)})
    versions, pins = look_up(actions)
    gradle = versions["gradle"]
    print(f"Spring Boot {versions['spring-boot']}, Java {versions['java']}, Gradle {gradle['version']}", flush=True)

    # Everything is generated, locked and built in a temporary folder, so a failure leaves the target as it was.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        project = Path(work) / name
        project.mkdir()
        archive = Path(work) / "starter.tgz"
        parameters = {"type": "gradle-project", "language": "java", "bootVersion": versions["spring-boot"],
                      "javaVersion": versions["java"], "groupId": args.package, "artifactId": name, "name": name,
                      "packageName": args.package, "applicationName": "Application", "dependencies": args.deps}
        run("curl", "-fsS", f"{INITIALIZR}/starter.tgz", "-o", str(archive),
            *(part for k, v in parameters.items() for part in ("--data-urlencode", f"{k}={v}")))
        run("tar", "-xzf", str(archive), "-C", str(project))
        check_starter_wrapper(project)
        # The first run changes the version, the second writes the wrapper files with that version's own Gradle.
        for _ in range(2):
            run("./gradlew", "-q", "wrapper", "--gradle-version", gradle["version"],
                "--gradle-distribution-sha256-sum", gradle["checksum"], cwd=project)
        check_wrapper(project, gradle["wrapperChecksum"])

        dependencies, catalog = convert_build((project / "build.gradle").read_text(), versions, args.add)
        add_safeguards(project, {"__PACKAGE__": args.package, "__NAME__": name, "__DEPENDENCIES__": dependencies,
                                 "__FOOJAY__": versions["foojay"], "__JAVA__": versions["java"]}, pins)
        (project / "gradle/libs.versions.toml").write_text(catalog)
        # ApplicationSpec replaces the generated JUnit test.
        shutil.rmtree(project / "src/test/java")

        in_the_way = [str(f) for f in generated_files(project) if (target / f).exists() and str(f) not in MAY_EXIST]
        if in_the_way:
            raise SystemExit(f"{target} already has {', '.join(in_the_way)}; nothing was changed.")

        lock_and_checksum(project)
        run("./gradlew", "build", cwd=project)

        for relative in generated_files(project):
            if (target / relative).exists():
                print(f"Kept your {relative}")
                continue
            (target / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(project / relative, target / relative)

    inactive = turn_hook_on(target)
    print(f"Ready: {target}")
    if inactive:
        print(f"The pre-commit hook is NOT active: {inactive}.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as failure:
        sys.exit(f"Failed ({failure.returncode}): {' '.join(map(str, failure.cmd))}")
