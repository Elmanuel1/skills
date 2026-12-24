#!/usr/bin/env python3
"""Breaks every safeguard of a project new-project.py made, one copy per case, and checks that the build fails for it.

    prove-safeguards.py <project-dir> [case ...]     all cases, or only the named ones

Every PMD and ArchUnit rule in the project must report a violation; a rule nothing here breaks is a failure.
Stub types (jOOQ, MapStruct, @Transactional, and Spring's web and Jackson types when they are missing) stand in for libraries the project does not have.
"""
import html
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJECT = Path(sys.argv[1]).resolve()
BASE = re.search(r"basePackage=(.+)", (PROJECT / "gradle.properties").read_text()).group(1).strip()
JAVA = Path("src/main/java")

STUBS = {
    "org.jooq.DSLContext": """import java.util.function.Consumer;
        public interface DSLContext { void transaction(Consumer<DSLContext> work); void execute(); }""",
    "org.jooq.impl.DSL": "public final class DSL { private DSL() { } public static String condition(String sql) { return sql; } }",
    "org.jooq.Record": "public interface Record { Object get(String name); void setName(String name); }",
    "org.jooq.Select": "public interface Select { Object asTable(); }",
    "org.springframework.data.annotation.Id": """import java.lang.annotation.Retention; import java.lang.annotation.RetentionPolicy;
        @Retention(RetentionPolicy.RUNTIME) public @interface Id { }""",
    "org.springframework.data.repository.CrudRepository": "public interface CrudRepository { }",
    "okhttp3.OkHttpClient": "public class OkHttpClient { }",
    "org.mapstruct.Mapper": "public @interface Mapper { }",
    "org.springframework.transaction.annotation.Transactional": "public @interface Transactional { }",
}

# Only for a project without the library, by the module that has the type.
OPTIONAL_STUBS = {
    "org.springframework:spring-web": {
        "org.springframework.web.bind.annotation.RestController": """import java.lang.annotation.Retention;
            import java.lang.annotation.RetentionPolicy;
            @Retention(RetentionPolicy.RUNTIME) @org.springframework.stereotype.Controller public @interface RestController { }""",
        "org.springframework.http.HttpStatus": "public enum HttpStatus { OK }",
    },
    "tools.jackson.core:jackson-databind": {
        "tools.jackson.databind.json.JsonMapper": """public class JsonMapper { public static JsonMapper builder() { return new JsonMapper(); }
            public JsonMapper build() { return this; } }""",
    },
}

ARCHITECTURE = {
    "order.OrderController": """import {base}.order.repository.OrderRepository;
        @org.springframework.web.bind.annotation.RestController
        public class OrderController { private final OrderRepository orders;
            public OrderController(OrderRepository orders) { this.orders = orders; } }""",
    "order.repository.OrderRepository": """import java.util.List; import java.util.Optional; import org.jooq.DSLContext;
        public interface OrderRepository { List<String> fetchAll(); String findByNameOrNull(String name);
            Optional<String> findById(String id); void save(String id); void save(DSLContext db, String id); }""",
    "order.repository.OrdersRepository": """import {base}.billing.InvoiceService;
        public class OrdersRepository { public void save(InvoiceService invoices) { invoices.isPaid(); } }""",
    "order.ParserImpl": "public class ParserImpl { }",
    "order.Parsing": """public class Parsing { private final ParserImpl parser = new ParserImpl();
            public ParserImpl parser() { return parser; } }""",
    "order.BadOrderException": "public class BadOrderException extends RuntimeException { }",
    "order.Settings": """import org.springframework.beans.factory.annotation.Value;
        public class Settings { public Settings(@Value("x") String x) { } }""",
    "order.JsonReader": """import tools.jackson.databind.json.JsonMapper;
        public class JsonReader { public String read() { return JsonMapper.builder().build().toString(); } }""",
    "order.Wide": """@org.springframework.stereotype.Component
        public class Wide { public Wide(int a, int b, int c, int d, int e, int f) { } }""",
    "order.OrderMapper": "@org.mapstruct.Mapper public class OrderMapper { }",
    "order.OrderRecord": """public class OrderRecord implements org.jooq.Record { public Object get(String name) { return name; }
            public void setName(String name) { } }""",
    "billing.InvoiceService": """import {base}.order.repository.OrderRepository; import java.time.Clock; import java.util.Date;
        public class InvoiceService { @org.springframework.beans.factory.annotation.Autowired OrderRepository orders;
            private final Clock clock;
            public InvoiceService(Clock clock, OrderRepository orders) { this.clock = clock; this.orders = orders; }
            public boolean isPaid() { return once(); }
            private boolean once() { if (new Date().getTime() > clock.millis()) { throw new RuntimeException(); } return true; } }""",
    "repositories.order.OrderRepository": "public interface OrderRepository { void save(String id); boolean existsById(String id); long countAll(); }",
    "services.charge.ChargeService": """import {base}.repositories.order.OrderRepository;
        public class ChargeService { public void charge(OrderRepository orders) { orders.save("a"); } }""",
    "billing.LedgerService": "public interface LedgerService { void post(org.jooq.DSLContext db); }",
    "billing.service.Helper": """import {base}.order.OrderRecord;
        public class Helper { public void build() { new OrderRecord().setName("x"); } }""",
    "billing.model.Invoice": """public class Invoice { public Object status() { return org.springframework.http.HttpStatus.OK; } }""",
    "billing.RefundService": """public class RefundService { public Object refund() { return org.springframework.http.HttpStatus.OK; }
            public Object client() { return java.net.http.HttpClient.newHttpClient(); } }""",
    "billing.PaidServiceImpl": "public class PaidServiceImpl { public boolean isPaid() { return true; } }",
    "uncalled.Base": """public abstract class Base extends {base}.uncalled.other.Hidden { public abstract void close();
            public void post(String id) { } public void send(Object id) { } void tidy() { } }""",
    "uncalled.other.Hidden": "public abstract class Hidden { void purge() { } }",
    "uncalled.Handler": "public interface Handler<T> { void handle(T event); }",
    "uncalled.UnusedService": """public class UnusedService extends Base implements Handler<String> { @Deprecated public void old() { }
            public void post(int id) { } public void send(String id) { } public void purge() { }
            @Override public void tidy() { } @Override public void handle(String event) { }
            @org.springframework.context.event.EventListener public void listen() { } @Override public void close() { } }""",
    "once.Steps": """public class Steps { public int run() { return open() + shared() + shared() + new Inner().inner(); }
            int open() { return 1; } int shared() { return 2; } int outside() { return 3; }
            static class Inner { int inner() { return 4; } } }""",
    "once.Colour": """public enum Colour { RED; private static int values(int a) { return a; } private static int valueOf(int a) { return a; }
            public static int all() { return values(1) + valueOf(2) + values().length + valueOf("RED").ordinal(); } }""",
    "once.StepsCaller": "public class StepsCaller { public int call() { return new Steps().outside(); } }",
    "models.stored.Mapped": """public class Mapped { @org.springframework.data.annotation.Id public String id = ""; }""",
    "models.stored.Stored": "public class Stored { public org.springframework.data.repository.CrudRepository rows() { throw new IllegalStateException(); } }",
    "models.stored.Client": "public class Client { public okhttp3.OkHttpClient http() { throw new IllegalStateException(); } }",
    "billing.Partial": "public class Partial { public void close() { throw new UnsupportedOperationException(); } }",
    "billing.Posting": """@org.springframework.transaction.annotation.Transactional
        public class Posting { public void post(org.jooq.DSLContext db) { db.execute(); } }""",
}

STATIC = {
    "shape.service.Shapes": """import java.time.OffsetDateTime; import org.jooq.DSLContext; import org.jooq.Record; import org.jooq.Select;
        public class Shapes { private int unusedField; private final DSLContext dsl;
            public Shapes(DSLContext dsl) { this.dsl = dsl; }
            public String format(String a) { return String.format("%s", a); }
            public Object byName(Record r) { return r.get("name"); }
            public boolean blank(String a) { return a.trim().isEmpty(); }
            public int branch(boolean a, boolean b) { if (a) { return 1; } else { return 2; } }
            public int nested(boolean a, boolean b) { if (a) { if (b) { return 1; } } return 2; }
            public Object table(Select s) { return s.asTable(); }
            public String concat(String a) { return org.jooq.impl.DSL.condition("id = " + a); }
            public void literal() { throw new IllegalStateException("a literal message"); }
            public OffsetDateTime now() { return OffsetDateTime.now(); }
            public void inTransaction() { dsl.transaction(tx -> dsl.execute()); }
            public void swallow() { try { blank("a"); } catch (IllegalStateException e) { blank("b"); } }
            private void unusedMethod() { int leftover = 1; } }""",
    "shape.ShapeController": """@org.springframework.stereotype.Controller
        public class ShapeController { public int get(boolean a) { if (a) { return 1; } return 2; } }""",
    "shape.Loose": """@SuppressWarnings("unused") public class Loose { public void take(java.util.Optional<String> a) { } }""",
    "shape.ShapeProperties": """@org.springframework.boot.context.properties.ConfigurationProperties("shape")
        public class ShapeProperties { private int sides = 4; public int sides() { return sides; } }""",
    "shape.Tangled": "public class Tangled { public int count(int a) { int n = 0;\n"
                     + "".join(f"if (a > {i}) {{ n++; }}\n" for i in range(11)) + "return n; } }",
    "shape.Untidy": "import java.util.List;\n        public class Untidy { }   ",
    "shape.Long": "public class Long {\n" + "    // line\n" * 200 + "}",
}


# The same rules in the shape a new project writes them: plain SQL text and Spring's JdbcClient.
PLAIN = {
    "price.PriceService": ({"SwallowedExceptionInService"}, """public class PriceService { public int price() {
            try { return Integer.parseInt("x"); } catch (NumberFormatException e) { return 0; } } }"""),
    "price.ConcatRepository": ({"SqlConcatenation"}, """public class ConcatRepository { public String find(String id) {
            return "SELECT id FROM prices WHERE id = " + id; } }"""),
    "price.FormattedRepository": ({"SqlConcatenation"}, """public class FormattedRepository { public String find(String id) {
            return "DELETE FROM prices WHERE id = %s".formatted(id); } }"""),
    "price.NestedRepository": ({"NoSubquery"}, """public class NestedRepository { public String find() {
            return "SELECT id FROM prices WHERE id IN (SELECT id FROM old_prices)"; } }"""),
    "price.Ignoring": ({"EmptyCatchBlock"}, """public class Ignoring { public void run() {
            try { Integer.parseInt("x"); } catch (NumberFormatException e) { } } }"""),
    "price.StaticImport": ({"SqlConcatenation"}, """import static org.jooq.impl.DSL.condition;
        public class StaticImport { public String find(String id) { return condition("id = " + id); } }"""),
    "price.SplitNested": ({"NoSubquery"}, """public class SplitNested { public String find() {
            return "SELECT id FROM prices WHERE id IN (" + "SELECT id FROM old_prices)"; } }"""),
    "price.SplitWith": (set(), """public class SplitWith { public String find() {
            return "WITH latest AS " + "(SELECT id FROM prices) SELECT id FROM latest"; }
            public String own(String a) { return condition("id = " + a); }
            public String condition(String a) { return a; } }"""),
    "price.CleanRepository": (set(), """public class CleanRepository { public String find() {
            return "WITH latest AS (SELECT id FROM prices) " + "SELECT id FROM latest WHERE id = :id"; }
            public String log(String id) { return "Update of " + id + " failed"; } }"""),
}


def write(copy, sources, package=BASE):
    for name, body in sources.items():
        full = f"{package}.{name}" if package else name
        owner, _, simple = full.rpartition(".")
        path = copy / JAVA / owner.replace(".", "/") / f"{simple}.java"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"package {owner};\n\n{body.replace('{base}', BASE)}\n")


def write_stubs(copy):
    locked = (copy / "gradle.lockfile").read_text()
    write(copy, STUBS, None)
    for module, types in OPTIONAL_STUBS.items():
        if f"{module}:" not in locked:
            write(copy, types, None)


def gradle(copy, *tasks):
    done = subprocess.run(["./gradlew", "--offline", "--continue", "--no-configuration-cache", *tasks], cwd=copy,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return done.returncode, done.stdout


def missing(names, found):
    return [f"no violation reported for: {n}" for n in names if n not in found]


def expect(copy, message, *tasks):
    code, log = gradle(copy, *tasks)
    if code and message in log:
        return []
    return [f"expected a failure with '{message}', exit {code}\n{log[-1500:]}"]


def architecture(copy):
    write_stubs(copy)
    write(copy, ARCHITECTURE)
    _, log = gradle(copy, "test", "--tests", "*ArchitectureRulesSpec")
    reports = list((copy / "build/test-results/test").glob("*ArchitectureRulesSpec.xml"))
    if not reports:
        return [log[-3000:]]
    cases = re.findall(r'<testcase name="([^"]*)"[^>]*[^/]>(.*?)</testcase>', reports[0].read_text(), re.S)
    failed = {html.unescape(name) for name, body in cases if "<failure" in body}
    spec = next(copy.rglob("ArchitectureRulesSpec.groovy")).read_text()
    rules = [a or b for a, b in re.findall(r"""\.as\((?:'([^']+)'|"([^"]+)")\)""", spec)]
    return missing(rules, failed) + precision(cases) + ([] if len(rules) > 20 else [f"read only {len(rules)} rules from the spec"])


def precision(cases):
    """Classes the rules must name, and classes they must leave alone."""
    text = html.unescape("".join(body for _, body in cases))
    called = lambda method: f"{method} is never called" in text
    methods = {f"{BASE}.uncalled.UnusedService.{m}": expected for m, expected in (
        ("old()", True), ("post(int)", True), ("send(java.lang.String)", True), ("purge()", True),
        ("tidy()", False), ("handle(java.lang.String)", False), ("listen()", False), ("close()", False))}
    wrong = [f"{m}: expected {'a' if expected else 'no'} violation for an uncalled method"
             for m, expected in methods.items() if called(m) != expected]
    once = {"Steps.open()": True, "Steps.shared()": False, "Steps.outside()": False, "Steps$Inner.inner()": False,
            "Colour.values(int)": True, "Colour.valueOf(int)": True, "Colour.values()": False, "Colour.valueOf(java.lang.String)": False}
    wrong += [f"{m}: expected {'a' if expected else 'no'} violation for a method used once"
              for m, expected in once.items() if (f"{BASE}.once.{m} is only called from" in text) != expected]
    wrong += ["a generic override is reported as used once"] if "UnusedService.handle(java.lang.String) is only called" in text else []
    named_wrong = {"existsById(java.lang.String)": True, "countAll()": False}
    wrong += [f"{m}: expected {'a' if expected else 'no'} violation for a repository method name" for m, expected in named_wrong.items()
              if (f"OrderRepository.{m}> does not have name matching" in text) != expected]
    types = {f"{BASE}.models.stored.Mapped": False, f"{BASE}.models.stored.Stored": True, f"{BASE}.models.stored.Client": True}
    model = re.search(r"The model does not depend on.*?(?=Architecture Violation|$)", text, re.S)
    named = model[0] if model else ""
    wrong += [f"{t}: expected {'a' if expected else 'no'} model violation" for t, expected in types.items() if (t in named) != expected]
    return wrong + ([] if "billing.PaidServiceImpl.isPaid" in text else ["PaidServiceImpl.isPaid() is not reported"])


def static_checks(copy):
    write_stubs(copy)
    write(copy, STATIC)
    write(copy, {name: body for name, (_, body) in PLAIN.items()})
    _, log = gradle(copy, "pmdMain", "fileSize", "spotlessCheck")
    rules = re.findall(r'<rule (?:name="|ref="[^"]*/)([A-Za-z]+)"', (copy / "config/pmd/rules.xml").read_text())
    report = copy / "build/reports/pmd/main.xml"
    if not report.exists():
        return [log[-3000:]]
    found = set(re.findall(r'<violation [^>]*\brule="([^"]+)"', report.read_text()))
    by_file = {Path(name).stem: set(re.findall(r'\brule="([^"]+)"', body))
               for name, body in re.findall(r'<file name="([^"]+)">(.*?)</file>', report.read_text(), re.S)}
    wrong = [f"{name}: expected {sorted(rules)}, got {sorted(by_file.get(name.split('.')[-1], set()))}"
             for name, (rules, _) in PLAIN.items() if by_file.get(name.split(".")[-1], set()) != rules]
    tasks = [f"task did not fail: {t}" for t in (":pmdMain", ":fileSize", ":spotlessJavaCheck")
             if f"Execution failed for task '{t}'" not in log]
    return missing(rules, found) + wrong + tasks


def null_check(copy):
    write(copy, {"Nulls": "public class Nulls { public String name() { return null; } }"})
    return expect(copy, "[NullAway]", "compileJava")


def removal(copy):
    write(copy, {"Old": "@Deprecated(forRemoval = true) public class Old { }",
                 "Caller": "public class Caller { public Object old() { return new Old(); } }"})
    return expect(copy, "Calls to APIs marked for removal", "compileJava")


def coverage(copy):
    write(copy, {"Untested": "public class Untested {\n  public int a() {\n    return 1;\n  }\n}"})
    return expect(copy, "lines covered ratio is", "jacocoTestCoverageVerification")


def lock(copy):
    path = copy / "gradle.lockfile"
    path.write_text("".join(l for l in path.read_text().splitlines(True) if not l.startswith("org.springframework:spring-core:")))
    return expect(copy, "not part of the dependency lock state", "compileJava")


def checksum(copy):
    path = copy / "gradle/verification-metadata.xml"
    text, count = re.subn(r'(<artifact name="spring-core-[\d.]+\.jar">\s*<sha256 value=")[0-9a-f]{64}', r"\g<1>" + "0" * 64, path.read_text())
    path.write_text(text)
    return expect(copy, "Dependency verification failed", "compileJava") if count else ["spring-core has no checksum"]


def hook(copy):
    write(copy, {"Long": STATIC["shape.Long"]})
    subprocess.run(["git", "add", "-A"], cwd=copy, check=True)
    commit = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "t"], cwd=copy,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return [] if commit.returncode and "Files over 200 lines" in commit.stdout else [f"commit exit {commit.returncode}\n{commit.stdout[-800:]}"]


CASES = [architecture, static_checks, coverage, hook, null_check, removal, lock, checksum]


def prove(case):
    with tempfile.TemporaryDirectory() as work:
        copy = Path(work) / PROJECT.name
        shutil.copytree(PROJECT, copy, ignore=shutil.ignore_patterns("build", ".gradle", ".git"))
        # Its own repository: the .git of a linked worktree points back at the original.
        subprocess.run(["git", "init", "-q"], cwd=copy, check=True)
        subprocess.run(["git", "config", "core.hooksPath", ".githooks"], cwd=copy, check=True)
        return case.__name__, case(copy)


asked = sys.argv[2:]
unknown = set(asked) - {c.__name__ for c in CASES}
if unknown:
    sys.exit(f"Unknown case: {', '.join(sorted(unknown))}. The cases are: {', '.join(c.__name__ for c in CASES)}")
with ThreadPoolExecutor(3) as pool:
    results = list(pool.map(prove, [c for c in CASES if not asked or c.__name__ in asked]))
for name, problems in results:
    print(f"{'FAIL' if problems else 'PASS'}  {name}")
    for problem in problems:
        print(f"      {problem}")
sys.exit(any(problems for _, problems in results))
