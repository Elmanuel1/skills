"""The kinds of change and what each must pass, as rules.toml has them for this repository."""
import re
import unittest

import ai_checks
import checks

EVERY = ["Script checks", "Architecture", "Complexity", "Stage skills", "Security"]


class Kinds(unittest.TestCase):

    def setUp(self):
        self.config, _ = ai_checks.load_rules()

    def test_each_file_belongs_to_its_kind_of_change(self):
        for kind, names in {
            "only a spec": [".specs/x/requirements.md", "specs/openapi.yaml", "libs/api/openapi.yaml"],
            "only a migration": ["flyway/V3.1__a.sql"],
            "only a feature": ["libs/x/src/main/java/A.java", "Dockerfile", "deploy/stage/values.yaml", "config/prod.json", "build.gradle", "gradle/libs.versions.toml", ".github/app-release", ".github/workflows/a.yml", "terraform/a.tf", "scripts/a.py"],
            "no spec and no feature": ["libs/openapi-client/gradle.properties", "gradle.properties", "libs/jooq-classes/a.java", "libs/x/src/test/groovy/ASpec.groovy", "docs/a.md", "CLAUDE.md", "a.csv", "a.txt", "a.pdf", "a.png", "a.jpg", "a.svg", "a.webp", "a.gif", "a.ico"],
        }.items():
            for name in names:
                with self.subTest(name=name):
                    self.assertEqual(kind, checks.judge_checks(self.config, [{"filename": name}], "", False)[0].detail)

    def test_the_checks_a_kind_of_change_must_pass(self):
        expected = {
            "all": [*EVERY, "/code-review", "code-design", "sql-transactions", "Bugs", "Duplication", "Removals"],
            "a spec": [*EVERY, "Duplication"],
            "a migration": [*EVERY, "sql-transactions"],
            "a feature": [*EVERY, "Duplication", "/code-review", "code-design", "Bugs"],
        }
        self.assertEqual({kind: sorted(names) for kind, names in expected.items()}, {kind: sorted(names) for kind, names in self.config["checks"].items()})

    def test_every_kind_but_a_plan_meets_a_requirement(self):
        self.assertEqual(set(self.config["kinds"]) - {"a spec"}, set(self.config["requirements"]))

    def test_the_skills_that_need_the_user_to_skip_them(self):
        self.assertEqual(["pr-body", "review", "security", "stage-testing"], sorted(self.config["required"]))

    def test_only_a_plan_with_a_folder_of_its_own_needs_its_documents(self):
        for name, plan in [(".specs/orders/plan.md", True), (".specs/orders/adr/0001-x.md", True), (".specs/features/1_x.md", False), (".specs/designs/x.md", False)]:
            with self.subTest(name=name):
                self.assertEqual(plan, bool(re.match(self.config["plans"], name)))


if __name__ == "__main__":
    unittest.main()
