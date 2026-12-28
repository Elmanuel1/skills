import unittest

from pr_body import cases, clean, outcome, requirement


class Cases(unittest.TestCase):

    def test_a_row_is_about_the_one_requirement_it_opens_with(self):
        one = ["ORD-2", "__ORD-2__", "**ORD-2**", "`ORD-2`", "(ORD-2)", "[ORD-2](https://a.b/PRE-1)", "ORD-2: exports in UTF-8", "**ORD-2:** exports", "ORD-2: as ORD-1 does"]
        several = ["ORD-2, ORD-3", "ORD-2, and ORD-3", "ORD-2; ORD-3", "ORD-2 and ORD-3", "ORD-2 or ORD-3", "ORD-2 & ORD-3", "ORD-2/ORD-3", "ORD-2 + ORD-3", "ORD-2<br>ORD-3", "ORD-2 · ORD-3", "ORD-2 ORD-3", "ORD-2 (and ORD-3)",
                   "ORD-2 (ORD-3)", "(ORD-2) and (ORD-3)", "ORD-2 (web app), SEC-3 (API)", "ORD-2 AND ORD-3", "ORD-2 plus ORD-3", "ORD-2 to ORD-4", "ORD-2 through ORD-4", "ORD-2..ORD-4", "ORD-2-ORD-4", "ORD-2 to 4", "ORD-2 through 4", "ORD-2, 003", "ORD-2-4", "ORD-2 up to 4", "ORD-2 to **4**", "ORD-2 and ord-3", "ORD-2a, b", "ORD-2a-c", "ORD-2 (web app part)", "ORD-2 the order locks", "ORD-2–ORD-4", "ORD-2 - 4", "**ORD-2**, `ORD-3`", "[ORD-2](https://a.b), [ORD-3](https://a.b)"]
        for column, cells, expected in [("ID", [*one, "order-forms ORD-2", "order-forms: ORD-2"], "ORD-2"), ("Requirement", one, "ORD-2"),
                                        ("ID", [*several, "order-forms ORD-2, ORD-3", "none", "", "ord-2"], ""), ("Requirement", [*several, "Exports in UTF-8", "exports UTF-8", ""], "")]:
            for cell in cells:
                with self.subTest(column=column, cell=cell):
                    self.assertEqual(expected, requirement({column: cell, "Result": "PASS"}))
        self.assertEqual("", requirement({}))
        for name in ["PRC-011", "SEC-VND-01", "E2E-APP-3", "AUTH-2FA-3", "OU-02c", "CVE-2026-118028"]:
            self.assertEqual(name, requirement({"ID": name}))

    def test_a_result_reads_as_passed_failed_idle_or_unclear(self):
        for expected, results in {
            "passed": ["PASS", "**PASS**", "Passed", "APPROVE", "57 passed", "57 tests passed", "57 passed, 0 failed", "PASS, and fails without the fix", "PASS (spec follows: a new word)"],
            "failed": ["FAIL", "Failed: 2 of 9", "2 of 9 failed", "**fails**", "FAILURE", "57 passed, 2 FAILED", "57 passed, 2 failed", "4 PASS / 1 unrelated FAIL", "PASS, then REQUEST_CHANGES"],
            "idle": ["NOT IN SCOPE", "Not tested: no phone", "NOT EXERCISED", "not run", "n/a", "Skipped", "Not in this PR"],
            "unclear": ["", "ERROR", "Not met", "PENDING: the next push", "200", "CANNOT_EXERCISE"],
        }.items():
            for said in results:
                with self.subTest(said=said):
                    self.assertEqual(expected, outcome(said))

    def outcomes(self, text, report="Staging verification", before=""):
        return [(case.name, case.outcome) for case in cases(clean(f"{before}\n## {report}\n{text}"), report)]

    def test_the_column_that_holds_the_verdict_counts(self):
        text = "| Case | Result | Status |\n|---|---|---|\n| S-1 | 500 | FAIL |\n| S-2 | 200 | PASS |\n| S-3 | the email is sent | |"
        self.assertEqual([("S-1", "failed"), ("S-2", "passed"), ("S-3", "unclear")], self.outcomes(text))

    def test_an_icon_alone_is_a_result(self):
        self.assertEqual([("a", "passed"), ("b", "failed")], self.outcomes("| Test | Result |\n|---|---|\n| a | ✅ |\n| b | ❌ |", "Tests"))

    def test_a_table_inside_a_proof_is_not_one_of_cases(self):
        requirements = "## Requirements\n| ID | Status |\n|---|---|\n| ORD-2 | PASS |\n"
        proof = "| Import | Status |\n|---|---|\n| 12 | failed |"
        case = "| # | Result |\n|---|---|\n| 1 | PASS |"
        for text in (f"{case}\n\n### ORD-2: A failed read says so\n{proof}", f"{case}\n\n```\n{proof}\n```", f"### ORD-2: A failed read says so\n{proof}\n\n### All cases\n{case}"):
            with self.subTest(text=text):
                self.assertEqual([("1", "passed")], self.outcomes(text, before=requirements))

    def test_a_table_of_the_stage_report_without_a_verdict_is_not_one_of_cases(self):
        self.assertEqual([], self.outcomes("| Migration | Status |\n|---|---|\n| V3.1 | applied |"))
        self.assertEqual([("S-1", "unclear")], self.outcomes("| Case | Result |\n|---|---|\n| S-1 | ERROR |"))
        self.assertEqual([("ORD-2", "unclear")], self.outcomes("| Req | Flow | Result |\n|---|---|---|\n| ORD-2 | send | ERROR |"))
        for title, status, outcomes in [("#", "ERROR", [("1", "unclear")]), ("Scenario", "ERROR", [("1", "unclear")]), ("ID", "ERROR", [("1", "unclear")]),
                                        ("Deployment ID", "READY", []), ("Migration ID", "applied", []), ("Test company", "cleaned up", [])]:
            with self.subTest(title=title):
                self.assertEqual(outcomes, self.outcomes(f"| {title} | Status |\n|---|---|\n| 1 | {status} |"))
        self.assertEqual([("open it", "unclear")], self.outcomes("| Step | Result |\n|---|---|\n| open it | ERROR |"))
        self.assertEqual([("a", "unclear")], self.outcomes("| Test | Result |\n|---|---|\n| a | it ran |", "Tests"))


if __name__ == "__main__":
    unittest.main()
