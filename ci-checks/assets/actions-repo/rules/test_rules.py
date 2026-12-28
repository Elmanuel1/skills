"""What rules.toml asks of a change to this repository."""
import re
import unittest

import ai_checks
import checks

BASIC = {"pr-body", "design", "security", "review"}
ACTIONS = ["ai-checks/ai_checks.py", "ai-checks/page.html", "ai-checks/action.yml", "stack-check/stack_check.py", "stack-check/action.yml"]
ACTION_TESTS = ["ai-checks/test_page.py", "stack-check/test_stack_check.py"]
CODE = ["versions/next_version.py", "scripts/ai-checks/rules.toml", ".github/workflows/tests.yml", ".github/dependabot.yml"]
TESTS = ["scripts/ai-checks/test_rules.py", "versions/test_next_version.py"]
DOCUMENTS = ["README.md"]


class Rules(unittest.TestCase):

    def setUp(self):
        self.config, self.rules = ai_checks.load_rules()

    def skills(self, name):
        return set(ai_checks.triggered(self.config, self.rules, "fix: x", [{"filename": name, "status": "modified", "patch": "+x"}]))

    def test_code_config_ci_and_tests_call_for_the_basic_skills(self):
        for name in CODE + TESTS:
            with self.subTest(name=name):
                self.assertEqual(BASIC, self.skills(name))

    def test_a_changed_action_also_calls_for_a_run_in_another_repository(self):
        for name in ACTIONS + ACTION_TESTS:
            with self.subTest(name=name):
                self.assertEqual(BASIC | {"stage-testing"}, self.skills(name))

    def test_what_shows_that_another_repository_ran_the_action(self):
        run = "https://github.com/your-org/your-app/pull/1"
        table = "| Case | Result |\n|---|---|\n| The check runs | {} |\n"
        for text, verdict in [(f"Ran on {run}.\n\n{table.format('PASS')}", "OK"),
                              (table.format("PASS"), "MISSING"),
                              (f"Ran on https://github.com/your-org/your-actions/pull/1.\n\n{table.format('PASS')}", "MISSING"),
                              (f"Ran on https://github.com/your-org/another-repo/pull/1.\n\n{table.format('PASS')}", "MISSING"),
                              (f"Ran on {run}.\n\n{table.format('FAIL')}", "MISSING"),
                              (f"Not verified yet. It will run on {run}.", "MISSING"),
                              ("", "MISSING")]:
            with self.subTest(text=text):
                self.assertEqual(verdict, self.judge("Used: a run in another repository", f"## Staging verification\n{text}"))

    def test_only_the_user_can_skip_that_run(self):
        self.assertEqual("ASK", self.judge("Not used: a small change", ""))

    def judge(self, result, body):
        needed = ai_checks.triggered(self.config, self.rules, "fix: x", [{"filename": ACTIONS[0], "status": "modified", "patch": "+x"}])
        return ai_checks.judge("stage-testing", result, body, self.config, needed["stage-testing"], False).verdict

    def test_a_document_calls_only_for_a_description(self):
        for name in DOCUMENTS:
            with self.subTest(name=name):
                self.assertEqual({"pr-body"}, self.skills(name))

    def test_only_code_config_and_ci_must_meet_a_requirement(self):
        for name in ACTIONS + CODE + TESTS + DOCUMENTS:
            with self.subTest(name=name):
                self.assertEqual(name in ACTIONS + CODE, checks.needs_requirement(self.config, [{"filename": name}], set()))

    def test_every_review_must_end_in_a_round_that_passed(self):
        self.assertEqual([True], [rule.rounds for rule in self.rules if rule.skill == "review"])

    def test_what_adds_a_version_is_high_stakes(self):
        for name, risky in [("versions/next_version.py", True), (".github/workflows/version.yml", True), (".github/workflows/tests.yml", False)]:
            with self.subTest(name=name):
                self.assertEqual(risky, bool(re.search(self.config["risky_paths"], name)))


if __name__ == "__main__":
    unittest.main()
