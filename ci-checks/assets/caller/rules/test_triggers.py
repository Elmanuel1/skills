"""Every trigger in rules.toml, each with a change that sets it off."""
import unittest

import ai_checks

JAVA = "libs/api/src/main/java/com/example/A.java"
EXAMPLES = [
    ("the plan the work will follow", ".specs/a/requirements.md", "x"),
    ("a plan for who can see or change data", ".specs/a/requirements.md", "x"),
    ("a second look at the plan by someone who did not write it", ".specs/a/requirements.md", "x"),
    ("a description a reader can follow", "docs/a.md", "x"),
    ("agreeing the approach before building it", JAVA, "x"),
    ("keeping out anyone who should not see or change data", JAVA, "x"),
    ("a second look by someone who did not write it", JAVA, "x"),
    ("CI permissions", ".github/workflows/a.yml", "  id-token: write", {"sign": "-"}),
    ("a secret or token in CI", ".github/workflows/a.yml", "x: ${{ secrets.X }}"),
    ("an action CI runs", ".github/workflows/a.yml", "uses: a/b@1"),
    ("proof that each new behaviour works", "scripts/a.py", "x"),
    ("a new or changed endpoint", JAVA, '  @PostMapping("/x")'),
    ("a new API path", "specs/openapi.yaml", "  /v1/orders:"),
    ("a new API path", "libs/api/openapi.yaml", "  /v1/orders:"),
    ("who may call it", JAVA, "  @PreAuthorize(x)", {"sign": "-"}),
    ("an upload or a presigned link", JAVA, "  MultipartFile file"),
    ("a new outside call", JAVA, "  RestClient.builder()"),
    ("cloud permissions", "terraform/a.tf", 'Action = "s3:GetObject"'),
    ("a network rule", "terraform/a.tf", "  security_group_ids = x", {"sign": "-"}),
    ("the image or chart that is installed", "terraform/a.tf", 'version = "1.2.3"'),
    ("a dependency or base image", "Dockerfile.postgres", "x"),
    ("an npm dependency", "services/a-worker/package.json", '    "hono": "^4.0.0",'),
    ("sign-in or access in a Worker", "services/a-worker/src/auth/jwt.ts", "x"),
    ("building it the way the rest of the product is built", JAVA, "x"),
    ("an API contract loses a path, a field or a required entry", "specs/openapi.yaml", "  /v1/orders:", {"sign": "-"}),
    ("an API contract loses a path, a field or a required entry", "libs/api/openapi.yaml", "  /v1/orders:", {"sign": "-"}),
    ("an email users read", "libs/a/src/main/resources/templates/a.html", "x"),
    ("proof that each new behaviour works", JAVA, "x"),
    ("proof that it works on stage, not only in tests", JAVA, "x"),
]


def triggered(name, line, title="fix: x", status="modified", sign="+"):
    config, rules = ai_checks.load_rules()
    found = ai_checks.triggered(config, rules, title, [{"filename": name, "status": status, "patch": f"{sign}{line}"}])
    return [rule for reasons in found.values() for rule in reasons]


class Triggers(unittest.TestCase):

    def test_each_example_sets_off_its_trigger(self):
        for why, name, line, *change in EXAMPLES:
            with self.subTest(why=why, name=name):
                self.assertIn(why, [rule.why for rule in triggered(name, line, **dict(*change))])

    def test_every_trigger_has_an_example(self):
        fired = [rule for _, name, line, *change in EXAMPLES for rule in triggered(name, line, **dict(*change))]
        _, rules = ai_checks.load_rules()
        self.assertEqual([], [rule for rule in rules if rule not in fired])
        self.assertEqual({rule.why for rule in rules}, {why for why, *_ in EXAMPLES})

    def test_every_review_must_end_in_a_round_that_passed(self):
        _, rules = ai_checks.load_rules()
        self.assertEqual([], [rule.why for rule in rules if rule.skill == "review" and not rule.rounds])

    def test_what_looks_like_a_trigger_and_is_not(self):
        plain = "keeping out anyone who should not see or change data"
        for name, line in [
            (".github/workflows/a.yml", "uses: ./.github/actions/a"),
            ("services/a-worker/package.json", '    "test": "vitest"'),
        ]:
            with self.subTest(name=name, line=line):
                self.assertEqual([plain], [rule.why for rule in triggered(name, line) if rule.skill == "security"])


if __name__ == "__main__":
    unittest.main()
