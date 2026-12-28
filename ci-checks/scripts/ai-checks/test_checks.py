import tempfile
import unittest
from pathlib import Path

from checks import judge_checks, judge_latest, judge_requirements

CONFIG = {"tests": "^tests/", "plans": "^specs/[^/]+/", "requirements": ["a feature"], "kinds": {"a spec": "^specs/", "a feature": "^src/"},
          "checks": {"all": ["Bugs", "/code-review", "sql"], "a spec": [], "a feature": ["Bugs"]}}


def judged(names, table="", reviewed=True):
    body = f"## Reviews\n| Check | Result | Detail |\n|---|---|---|\n{table}\n"
    return {check.name: check for check in judge_checks(CONFIG, [{"filename": name} for name in names], body, reviewed)}


class Checks(unittest.TestCase):

    def test_a_spec_and_a_feature_need_a_pull_request_each(self):
        for names, verdict in [(["specs/a", "src/a"], "MISSING"), (["specs/a", "tests/a"], "OK"), (["src/a", "README"], "OK"), (["README"], "OK")]:
            with self.subTest(names=names):
                self.assertEqual(verdict, judged(names, reviewed=False)["One kind of change"].verdict)
        self.assertIn("a spec and a feature: open one for each", judged(["specs/a", "src/a"])["One kind of change"].detail)

    def test_the_user_can_agree_to_a_mix(self):
        agreed = "the build needs both (user OK 2026-12-25)"
        for row, verdict in [(f"not applicable | {agreed}", "SKIPPED"), ("not applicable | the build needs both", "MISSING"), ("not applicable | (user OK 2026-12-25)", "MISSING"), (f"FAIL | {agreed}", "MISSING"), (f"PASS | {agreed}", "MISSING")]:
            with self.subTest(row=row):
                self.assertEqual(verdict, judged(["specs/a", "src/a"], f"| One kind of change | {row} |")["One kind of change"].verdict)
        self.assertEqual("MISSING", judged(["src/a"], "| One kind of change | FAIL | two features |")["One kind of change"].verdict)

    def test_a_plan_holds_its_requirements_and_its_decision_record(self):
        rule = "| ID | Requirement |\n|---|---|\n| ORD-1 | The API shall lock a sent order. |"
        for written, gap in [({"requirements.md": rule, "adr/0001-x.md": "x"}, ""), ({"requirements.md": "- **ORD-1** The API shall lock a sent order.", "adr/0001-x.md": "x"}, ""), ({"adr/0001-x.md": "x"}, "requirements.md needs"), ({"requirements.md": rule}, "adr/ needs"),
                             ({"requirements.md": "To write.", "adr/0001-x.md": "x"}, "requirements.md needs")]:
            with self.subTest(written=written), tempfile.TemporaryDirectory() as root:
                for name, text in written.items():
                    path = Path(root) / "specs/orders" / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(text)
                found = judge_checks(CONFIG, [{"filename": "specs/orders/decisions.md"}], "", False, Path(root))[1]
                self.assertEqual("MISSING" if gap else "OK", found.verdict)
                self.assertIn(gap, found.detail)

    def requirement(self, text, name="src/a", proofs=()):
        return [check.verdict for check in judge_requirements(CONFIG, [{"filename": name}], text, set(proofs))]

    def test_a_feature_meets_a_numbered_requirement(self):
        header = "## Requirements\n| ID | Requirement | Result |\n|---|---|---|\n"
        for text, verdict in [(f"{header}| ORD-2 | The app shall lock an order. | PASS |", "OK"), (f"{header}| ORD-2 | x | PASS |\n| ORD-3 | x | NOT IN SCOPE |", "OK"), (f"{header}| ORD-2, ORD-3 | x | PASS |", "MISSING"), (f"{header}| **ORD-2** | x | PASS |", "OK"), (f"{header}| [ORD-2](https://a.b) | x | PASS |", "OK"), (f"{header}| order-forms ORD-2 | x | PASS |", "OK"),
                              ("## Requirements\nNone apply: a typo in a log line.", "MISSING"), ("## Notes\n- Requirements: none apply, a typo in a log line.", "MISSING"), ("", "MISSING"),
                              (f"## Requirements\nNone apply: a typo.\n\n{header}", "MISSING"), (header, "MISSING"), (f"{header}| ORD-2 | x | NOT IN SCOPE |", "MISSING"), (f"{header}| ORD-2 | x | FAIL |", "MISSING"),
                              (f"{header}| ORD-2 | x | |", "MISSING"), (f"{header}| the order locks | x | PASS |", "MISSING"), (f"{header}| none | x | PASS |", "MISSING"),
                              ("## Requirements\n| Requirement | Result |\n|---|---|\n| The export shall be in UTF-8. | PASS |", "MISSING"), *[(f"## Requirements\n| {columns} | Result |\n|---|---|---|\n| {row} | PASS |", status) for columns, row, status in [
                                  ("Requirement | Met at", "ORD-2: the order locks | x", "OK"), ("Requirement | Met at", "**ORD-2**: The order locks | x", "OK"), ("Requirement | Met at", "[ORD-2](https://a.b): The order locks | x", "OK"),
                                  ("ID | Met at", "ORD-1 | x | PASS |\n| ORD-2 to ORD-4 | x", "MISSING"),
                                  ("Requirement ID | Met at", "**ORD-2** | x", "OK"), ("Requirement | ID", "The order locks | ORD-2", "OK"), ("Requirement | ID", "ORD-2 | ", "MISSING"), ("Requirement | Met at", "Exports in UTF-8 | x", "MISSING")]]]:
            with self.subTest(text=text):
                self.assertEqual([verdict], self.requirement(text))

    def test_a_plan_a_document_and_a_test_meet_no_requirement(self):
        for name in ("specs/a", "README", "tests/a"):
            with self.subTest(name=name):
                self.assertEqual([], self.requirement("", name))
        self.assertEqual(["MISSING"], self.requirement("", "README", ["screenshot"]))  # a file the deploy shows, of no kind

    def test_a_requirement_shows_its_proof_whether_or_not_the_change_was_deployed(self):
        met = "## Requirements\n| ID | Result |\n|---|---|\n| ORD-2 | PASS |\n\n"
        for proof, verdict in [("", "MISSING"), ("## Staging verification\nNot deployed yet.", "MISSING"), ("## Staging verification\n### ORD-2: The order locks\nNo screenshot: nothing on the page changes.", "OK")]:
            with self.subTest(proof=proof):
                self.assertEqual([verdict], self.requirement(met + proof, proofs=["screenshot"]))

    def test_only_a_change_to_a_plan_that_is_still_there_is_asked_for_them(self):
        for name in ("src/a", "specs/removed/decisions.md"):
            with self.subTest(name=name):
                self.assertEqual(["One kind of change"], list(judged([name], reviewed=False)))

    def test_each_check_needs_a_pass_or_a_reason_it_does_not_apply(self):
        for row, verdict in [("| Bugs | PASS | tried two sends |", "OK"), ("| Bugs | FAIL | two orders |", "MISSING"), ("| Bugs | pending | |", "MISSING"), ("| Bugs | | |", "MISSING"),
                             ("| Bugs | not applicable | documents only |", "SKIPPED"), ("| Bugs | not applicable | |", "MISSING"), ("| Other | PASS | x |", "MISSING"),
                             ("| Bugs | not run | no time |", "MISSING"), ("| Bugs | NOT TESTED | no time |", "MISSING"), ("| Bugs | FAIL | a leak |\n| Bugs | PASS | ok |", "MISSING"),
                             ("| Bugs | not applicable | no code |\n| Bugs | FAIL | a leak |", "MISSING"), ("| Bugs | not applicable, no code | |", "SKIPPED"),
                             ("| Bugs | n/a | no code |", "SKIPPED"), ("| Bugs | PASS | ok |\n| Bugs | FAIL |", "MISSING"),
                             ("| Bugs | PASS | ok |\n\n| Check | Result |\n|---|---|\n| Bugs | FAIL |", "MISSING")]:
            with self.subTest(row=row):
                self.assertEqual(verdict, judged(["specs/a"], row)["Bugs"].verdict)

    def test_a_row_nobody_asked_for_must_pass_too(self):
        self.assertEqual("MISSING", judged(["specs/a"], "| Requirements | FAIL | ORD-2 has no test |")["Requirements"].verdict)

    def test_a_kind_of_change_has_checks_it_cannot_leave_out(self):
        self.assertEqual("MISSING", judged(["src/a"], "| Bugs | not applicable | too small |")["Bugs"].verdict)
        self.assertEqual("SKIPPED", judged(["src/a"], "| sql | not applicable | no database |")["sql"].verdict)

    def test_one_row_can_answer_several_checks_however_they_are_written(self):
        found = judged(["specs/a"], "| `/Code-Review`, sql, Bugs | not applicable | documents only |")
        self.assertEqual({"SKIPPED"}, {found[name].verdict for name in CONFIG["checks"]["all"]})

    def test_a_change_nobody_reviews_only_has_its_kind_checked(self):
        self.assertEqual(["One kind of change"], list(judged(["README"], reviewed=False)))

    def test_the_last_round_reviewed_the_latest_commit(self):
        def judged_rounds(*commits):
            rows = "".join(f"| {number} | {commit} | PASS | 0 | 0 |\n" for number, commit in enumerate(commits, 1))
            return judge_latest(f"## Reviews\n| Round | Commit | Verdict | New findings | Still open |\n|---|---|---|---|---|\n{rows}", "ea8a9cad4008")
        for commits, verdict in [(["ea8a9ca"], "OK"), (["`EA8A9CAD`"], "OK"), (["044b362", "ea8a9ca"], "OK"), (["ea8a9ca", "044b362"], "MISSING"),
                                 (["ea8a9"], "MISSING"), ([""], "MISSING"), (["the latest"], "MISSING"), (["ea8a9cad4008ff"], "MISSING")]:
            with self.subTest(commits=commits):
                self.assertEqual([verdict], [check.verdict for check in judged_rounds(*commits)])
        self.assertIn("ea8a9ca, but round 2 says 044b362", judged_rounds("ea8a9ca", "044b362")[0].detail)
        self.assertEqual([], judged_rounds())


if __name__ == "__main__":
    unittest.main()
