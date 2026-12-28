import unittest

from test_ai_checks import changed, verdicts


class Reviews(unittest.TestCase):

    def test_the_reviewer_says_in_plain_words_why_a_skill_passes(self):
        cases = [
            ("PASS | Every new rule has a test that fails without it.", "OK", "Every new rule has a test"),
            ("PASS | Done.", "MISSING", "a full sentence"),
            ("PASS | The class `A.java` has a test for each branch.", "MISSING", "no code"),
            ("PASS | I read A.java and it was right.", "MISSING", "no code or file names"),
            ("PASS | " + "word " * 26 + ".", "MISSING", "at most 25 words"),
            ("FAIL | The new rule has no test.", "MISSING", "the reviewer says FAIL: The new rule has no test."),
        ]
        rounds = "## Reviews\n| Round | Commit | Verdict | New findings | Still open |\n|---|---|---|---|---|\n| 1 | a1 | PASS | 0 | 0 |\n"
        rows = ("test | w | Used: AC.py", "review | w | Used: 1 round, PASS")
        for row, verdict, text in cases:
            with self.subTest(row=row):
                found = verdicts([changed("a.py")], *rows, body=f"{rounds}\n| Skill | Verdict | Why |\n|---|---|---|\n| sdlc:test | {row} |")
                self.assertEqual(verdict, found["test"].verdict)
                self.assertIn(text, found["test"].why or found["test"].detail)
                self.assertIn("The last of 1 round found nothing to fix", found["review"].why)
        self.assertIn("has not said why", verdicts([changed("a.py")], *rows, body=rounds)["test"].detail)

    def test_the_reviewer_passes_each_entry_the_author_calls_passed(self):
        rounds = "## Reviews\n| Round | Commit | Verdict | New findings | Still open |\n|---|---|---|---|---|\n| 1 | a1 | PASS | 0 | 0 |\n"
        reports = "".join(f"\n\n## {name}\n| ID | Test case | Result |\n|---|---|---|\n| {entry} | x | PASS |\n| Z-9 | x | NOT IN SCOPE |"
                          for name, entry in [("Requirements", "ORD-2"), ("Journeys", "TU-1"), ("Tests", "`ASpec`"), ("Staging verification", "S-1")])
        names = ("ORD-2", "TU-1", "ASpec", "S-1")
        good = "".join(f"| {name} | PASS | I opened the proof and it shows what it says. |\n" for name in names)

        def review(entries):
            return verdicts([changed("a.py")], "review | w | Used: 1 round, PASS", body=f"{rounds}\n| Entry | Verdict | Why |\n|---|---|---|\n{entries}{reports}")["review"]
        self.assertEqual("OK", review(good).verdict)
        self.assertIn("ORD-2, TU-1, ASpec, S-1: the reviewer has not said why", review("").detail)
        for name in names:
            with self.subTest(name=name):
                failed = review(good.replace(f"| {name} | PASS", f"| {name} | FAIL"))
                self.assertEqual("MISSING", failed.verdict)
                self.assertIn(f"{name}: the reviewer says FAIL", failed.detail)

    def judged(self, reports, reviews=""):
        rounds = "| Round | Commit | Verdict | New findings | Still open |\n|---|---|---|---|---|\n| 1 | a1 | PASS | 0 | 0 |\n"
        return verdicts([changed("a.py")], "review | w | Used: 1 round, PASS", body=f"{reports}\n\n## Reviews\n{rounds}\n{reviews}")["review"]

    def test_entries_that_share_a_name_each_need_their_pass(self):
        tests = "## Tests\n| Test | What it proves | Result |\n|---|---|---|\n| ASpec | a | PASS |\n| ASpec | b | PASS |"
        for results, verdict, text in [(["PASS", "PASS"], "OK", ""), (["PASS", "FAIL"], "MISSING", "the reviewer says FAIL"), (["PASS"], "MISSING", "has not said why")]:
            with self.subTest(results=results):
                rows = "".join(f"| ASpec | {result} | I ran the test and saw how it ended. |\n" for result in results)
                found = self.judged(tests, f"| Entry | Verdict | Why |\n|---|---|---|\n{rows}")
                self.assertEqual(verdict, found.verdict)
                self.assertIn(text, found.detail)

    def test_a_requirement_or_journey_that_has_not_passed_is_open_however_it_is_written(self):
        for report in ("Requirements", "Journeys"):
            for result in ("FAIL", "Failed", "**fails**", "Not met", "PENDING", "", "NOT TESTED until the stage case is recorded", "Not run", "SKIPPED"):
                with self.subTest(report=report, result=result):
                    found = self.judged(f"## {report}\n| ID | What | Result |\n|---|---|---|\n| ORD-2 | x | {result} |")
                    self.assertEqual(("MISSING", "ORD-2 did not pass: each requirement and journey must say PASS or NOT IN SCOPE"), (found.verdict, found.detail))
        self.assertIn("ORD-3 did not pass", self.judged("## Requirements\n| ID | What | Result |\n|---|---|---|\n| ORD-2 | x | NOT IN SCOPE |\n| ORD-3 | x |").detail)
        self.assertIn("ORD-2: the reviewer has not said why", self.judged("## Requirements\n| ID | What | Result |\n|---|---|---|\n| ORD-2 | x | Passed |").detail)

    def test_a_requirement_or_journey_out_of_scope_need_not_pass(self):
        for report in ("Requirements", "Journeys"):
            for result in ("NOT IN SCOPE", "**not in scope**: later", "NOT IN THIS PR", "Not applicable", "Out of scope", "N/A"):
                with self.subTest(report=report, result=result):
                    self.assertEqual("OK", self.judged(f"## {report}\n| ID | What | Result |\n|---|---|---|\n| ORD-2 | x | {result} |").verdict)

    def test_a_finding_that_is_not_closed_keeps_the_review_open(self):
        for status, verdict in [("FIXED", "OK"), ("DROPPED (user OK 2026-12-25)", "OK"), ("DROPPED", "MISSING"), ("FIXED (unverified)", "MISSING"),
                                ("OPEN", "MISSING"), ("STILL OPEN", "MISSING"), ("DISPUTED", "MISSING")]:
            with self.subTest(status=status):
                self.assertEqual(verdict, self.judged("", f"| ID | Round | Finding | Status |\n|---|---|---|---|\n| R1-1 | 1 | a leak | {status} |").verdict)

    def test_a_verdict_beside_what_came_back_needs_the_reviewer(self):
        self.assertIn("S-2: the reviewer has not said why", self.judged("## Staging verification\n| Case | Result | Status |\n|---|---|---|\n| S-2 | 200 | PASS |").detail)

    def test_a_skipped_review_shows_its_reason(self):
        found = verdicts([changed("a.py")], "review | w | Not used: a typo (user OK 2026-12-25)")["review"]
        self.assertEqual(("REVIEW", "a typo (user OK 2026-12-25)"), (found.verdict, found.why))


if __name__ == "__main__":
    unittest.main()
