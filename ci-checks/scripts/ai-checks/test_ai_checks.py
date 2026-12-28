import tempfile
import unittest
from pathlib import Path
from unittest import mock

import ai_checks
from ai_checks import Rule

CONFIG = {"requirements": [], "tests": r"^tests/", "required": ["security"], "risky_paths": "billing"}
RULES = [
    Rule("security", "a new endpoint", r"\.java$", line="PostMapping"),
    Rule("test", "production code", r"\.java$"),
    Rule("test", "a user flow", r"page\.tsx$", feature=True),
    Rule("stage", "behaviour on stage", r"\.tf$", section="Staging verification", rejects=r"(?i:not verified)|\bFAILS\b"),
    Rule("review", "a change to code", r"\.py$", tests=True, section="Reviews", rounds=True),
    Rule("design", "a feature", r"\.rs$", title=r"^feat\b"),
    Rule("launch", "a new service", r"Dockerfile$", status="added"),
    Rule("ship-first", "a lost field", r"\.yaml$", line="name:", sign="-"),
]


def changed(name, patch="+x", status="modified", changes=1):
    return {"filename": name, "status": status, "patch": patch, "changes": changes}


def verdicts(files, *rows, body="", title="fix: x"):
    text = f"## Skills\n{ai_checks.TEMPLATE}\n" + "\n".join(f"| {row} |" for row in rows) + f"\n\n{body}"
    _, findings = ai_checks.check(CONFIG, RULES, title, ai_checks.clean(text), files)
    return {finding.skill: finding for finding in findings}


class Triggers(unittest.TestCase):

    def skills(self, file, title="fix: x"):
        return set(ai_checks.triggered(CONFIG, RULES, title, [file]))

    def test_an_added_line_triggers_and_a_removed_one_does_not(self):
        self.assertEqual({"security", "test"}, self.skills(changed("A.java", "+@PostMapping")))
        self.assertEqual({"test"}, self.skills(changed("A.java", "-@PostMapping")))

    def test_a_removed_line_triggers_a_removed_rule(self):
        self.assertEqual({"ship-first"}, self.skills(changed("api.yaml", "-  name:")))
        self.assertEqual(set(), self.skills(changed("api.yaml", "+  name:")))

    def test_a_test_file_triggers_only_rules_that_look_at_tests(self):
        self.assertEqual(set(), self.skills(changed("tests/A.java", "+@PostMapping")))
        self.assertEqual({"review"}, self.skills(changed("tests/a.py")))

    def test_the_title_and_the_status_narrow_a_rule(self):
        self.assertEqual({"design"}, self.skills(changed("a.rs"), title="feat(x): y"))
        self.assertEqual(set(), self.skills(changed("a.rs")))
        self.assertEqual({"launch"}, self.skills(changed("Dockerfile", status="added")))
        self.assertEqual(set(), self.skills(changed("Dockerfile")))

    def test_a_large_file_without_a_patch_triggers_and_a_pure_rename_does_not(self):
        self.assertIn("security", self.skills(changed("A.java", None, changes=9000)))
        self.assertNotIn("security", self.skills(changed("A.java", None, status="renamed", changes=0)))


class Verdicts(unittest.TestCase):
    ENDPOINT = [changed("A.java", "+@PostMapping")]

    def test_no_table_names_each_skill_and_offers_the_rows(self):
        needed, findings = ai_checks.check(CONFIG, RULES, "fix: x", "", self.ENDPOINT)
        self.assertEqual(["MISSING", "MISSING"], [f.verdict for f in findings])
        self.assertIn("| security | a new endpoint | Used: |", ai_checks.report(needed, findings, [], ""))

    def test_the_report_lists_a_used_skill_the_change_does_not_call_for(self):
        found = verdicts([changed("a.md")], "customer-docs | w | Used: review-an-order.mdx", "test | w | Not used: no code")
        self.assertEqual({"customer-docs": "OK"}, {skill: finding.verdict for skill, finding in found.items()})

    def test_a_used_skill_the_change_does_not_call_for_still_needs_its_backing(self):
        self.assertEqual("MISSING", verdicts([changed("a.md")], "review | w | Used: 3 rounds, FAIL")["review"].verdict)
        found = verdicts([changed("a.md")], "stage | w | Used: S-5", body="## Staging verification\nNot verified.")
        self.assertEqual("MISSING", found["stage"].verdict)

    def test_a_table_with_another_header_is_read_and_a_proof_can_start_with_no_row(self):
        body = "## Skills\n| Skill | Why | Result |\n|---|---|---|\n| test | w | Used: no rows lost in ASpec |\n| launch | w | Used: no rows lost |"
        needed, findings = ai_checks.check(CONFIG, RULES, "fix: x", body, [changed("A.java")])
        self.assertEqual({"OK"}, {finding.verdict for finding in findings})
        self.assertNotIn("```markdown", ai_checks.report(needed, findings, [], body))

    def test_pasting_the_offered_rows_adds_them_to_the_table(self):
        table = f"## Skills\n{ai_checks.TEMPLATE}\n| test | w | Used: ASpec |"
        for raw in [None, "Text.\n", table, "## Skills", "## Skills\nNone yet.\n", "<!-- ## Skills -->\n"]:
            body = ai_checks.clean(raw)
            text = ai_checks.report(*ai_checks.check(CONFIG, RULES, "fix: x", body, self.ENDPOINT), [], body)
            pasted = body + "\n" + text.split("```markdown\n")[1].split("```")[0].replace("Used: |", "Used: ORD-2 |")
            _, findings = ai_checks.check(CONFIG, RULES, "fix: x", pasted, self.ENDPOINT)
            self.assertEqual({"OK"}, {finding.verdict for finding in findings})

    def test_used_needs_a_proof(self):
        self.assertEqual("OK", verdicts(self.ENDPOINT, "security | w | Used: ORD-2")["security"].verdict)
        for proof in ["", " yes", " n/a", " <proof>", " TODO"]:
            self.assertEqual("MISSING", verdicts(self.ENDPOINT, f"security | w | Used:{proof}")["security"].verdict)

    def test_a_result_must_say_used_or_not_used(self):
        self.assertIn("must start with", verdicts(self.ENDPOINT, "security | w | done")["security"].detail)

    def test_a_pending_step_is_a_gap_until_it_is_done(self):
        for result in ["Pending: deploy to stage", "pending", "Pending (user OK 2026-12-25)"]:
            found = verdicts(self.ENDPOINT, f"security | w | {result}")["security"]
            self.assertEqual("MISSING", found.verdict)
            self.assertIn("still pending", found.detail)
        self.assertEqual("MISSING", verdicts([changed("a.md")], "stage | w | Pending: deploy")["stage"].verdict)

    def test_the_plugin_prefix_and_backticks_are_ignored(self):
        self.assertEqual("OK", verdicts(self.ENDPOINT, "`sdlc:security` | w | Used: ORD-2")["security"].verdict)

    def test_an_empty_reason_is_missing(self):
        for reason in ["", " n/a", " not applicable.", " <reason>", " (user OK 2026-12-25)", " n/a (user OK 2026-12-25)"]:
            self.assertEqual("MISSING", verdicts(self.ENDPOINT, f"test | w | Not used:{reason}")["test"].verdict)

    def test_skipping_a_required_skill_or_a_risky_path_asks_the_user(self):
        self.assertEqual("ASK", verdicts(self.ENDPOINT, "security | w | Not used: a rename")["security"].verdict)
        self.assertEqual("ASK", verdicts([changed("billing/A.java")], "test | w | Not used: a rename")["test"].verdict)
        agreed = "security | w | Not used: a rename (user OK 2026-12-25)"
        self.assertEqual("REVIEW", verdicts(self.ENDPOINT, agreed)["security"].verdict)

    def test_an_ordinary_reason_goes_to_the_reviewer(self):
        reviewed = [*self.ENDPOINT, changed("a.py")]
        # The reviewer has not explained it yet, which is what is missing. The user is not asked.
        self.assertEqual("MISSING", verdicts(reviewed, "test | w | Not used: a comment")["test"].verdict)

    def test_a_skip_nobody_reviews_asks_the_user(self):
        self.assertEqual("ASK", verdicts(self.ENDPOINT, "test | w | Not used: a comment")["test"].verdict)

    def test_the_description_opens_with_its_design_pull_request(self):
        rules = [Rule("design", "the approach", ".", design=True)]
        rows = f"\n\n## Skills\n{ai_checks.TEMPLATE}\n| design | w | Used: agreed |"
        for opening, verdict in [("Design: #12\n\nText.", "OK"), ("## Summary\n**Design:** your-org/your-app#12", "OK"),
                                 ("Design: https://github.com/a/b/pull/3", "OK"), ("Design: [the design](https://github.com/a/b/pull/3)", "OK"),
                                 ("Design: <https://github.com/a/b/pull/3>", "OK"), ("Text.\nDesign: #12", "MISSING"), ("Design: agreed in chat", "MISSING")]:
            with self.subTest(opening=opening):
                _, findings = ai_checks.check(CONFIG, rules, "fix: x", opening + rows, [changed("a.py")])
                self.assertEqual(verdict, findings[0].verdict)

    def test_used_on_stage_is_checked_against_the_stage_section(self):
        for body, verdict in [("S-6 FAILS, so this is not verified. | S-5 | PASS |", "MISSING"), ("All cases PASS.", "OK"), ("", "MISSING")]:
            found = verdicts([changed("a.tf")], "stage | w | Used: S-5", body=f"## Staging verification\n{body}")
            self.assertEqual(verdict, found["stage"].verdict)

    def test_a_heading_can_carry_the_verdict(self):
        found = verdicts([changed("a.tf")], "stage | w | Used: S-5", body="## Staging verification: S-6 FAILS")
        self.assertEqual("MISSING", found["stage"].verdict)

    def test_the_review_row_says_how_many_rounds_and_the_table_agrees(self):
        head = "- Script checks: clean.\n\n| Round | Commit | Verdict | New findings | Still open |\n|---|---|---|---|---|\n"
        first, second = "| 1 | `a1` | FAIL | 2 | 0 |\n", "| 2 | `b2` | PASS | 0 | 0 |\n"
        findings = "\n| ID | Round | Where | Finding | Status |\n|---|---|---|---|---|\n| R1-1 | 1 | a.py | a leak | FIXED |\n"
        many = "".join(f"| {n} | `a{n}` | FAIL | 1 | 0 |\n" for n in range(1, 12)) + "| 12 | `c` | PASS | 0 | 0 |\n"
        cases = [
            ("2 rounds, PASS", head + first + second + findings, ""),
            ("1 round, PASS", head + second.replace("2", "1", 1), ""),
            ("12 rounds, PASS", head + many + findings, ""),
            ("2 rounds, PASS", head + first + second, "needs a table of the findings"),
            ("2 rounds, PASS", head + first + second + findings.replace("FIXED", "STILL OPEN"), "R1-1 must be FIXED"),
            ("rounds under Reviews", head + first + second, "start the proof with the number"),
            ("2 rounds, FAIL", head + first + second, "start the proof with the number"),
            ("2 rounds, PASS", "Round 1: FAIL. Round 2: PASS.", "needs a table with the columns"),
            ("1 round, PASS", head + first + second, "does not have rounds 1 to 1"),
            ("2 rounds, PASS", head + second, "does not have rounds 1 to 2"),
            ("1 round, PASS", head + first, "round 1 must be PASS"),
            ("2 rounds, PASS", head + first + second.replace("PASS | 0", "PASS | 1"), "round 2 must be PASS with 0 new"),
            ("2 rounds, PASS", head + first + "| 2 | `b2` | PASS | 0 | 1 |\n", "round 2 must be PASS with 0 new"),
        ]
        for proof, reviews, gap in cases:
            with self.subTest(proof=proof, reviews=reviews):
                found = verdicts([changed("a.py")], f"review | w | Used: {proof}", body=f"## Reviews\n{reviews}")["review"]
                self.assertEqual("MISSING" if gap else "OK", found.verdict)
                self.assertIn(gap, found.detail)

    def test_a_user_flow_names_a_gherkin_file_that_exists(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(ai_checks, "ROOT", Path(folder)):
            (Path(folder) / "e2e/features").mkdir(parents=True)
            (Path(folder) / "e2e/features/a.feature").touch()
            for proof, verdict in [("e2e/features/a.feature", "OK"), ("e2e/features/b.feature", "MISSING"), ("a selftest", "MISSING")]:
                found = verdicts([changed("app/page.tsx")], f"test | w | Used: {proof}")
                self.assertEqual(verdict, found["test"].verdict)

    def test_a_message_stays_on_one_line(self):
        self.assertEqual("::error title=ai-checks::a: 1%25%0A2", ai_checks.message("a", "1%\n2"))


if __name__ == "__main__":
    unittest.main()
