import base64
import io
import json
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from email.message import Message
from pathlib import Path
from unittest import mock

import evidence
import page
import pr_body
import reviews
import ai_checks
from checks import Check

REVIEW = ai_checks.Rule("review", "a second look", ".")


def rows(columns, found):
    return "".join(f"| {' | '.join(cells)} |\n" for cells in [columns, ["---"] * len(columns), *found]) + "\n" if found else ""


def shown(title, design, needed, findings, rounds, issues, reports=(), entries=(), checks=()):
    body = "".join(f"## {name}\n{text}\n\n" for name, text in reports) + "## Reviews\n" + rows(reviews.ROUND_COLUMNS, rounds) \
        + rows(reviews.ISSUE_COLUMNS, issues) + rows(reviews.ENTRY_COLUMNS, entries)
    return page.render(title, design, needed, findings, checks, body, {})


class Page(unittest.TestCase):

    def test_text_from_the_pull_request_is_escaped(self):
        finding = ai_checks.Finding("<b>x", "OK", "`a.py` <script>alert(1)</script>", "<del>")
        html = shown("<img src=x>", "", {"<b>x": [ai_checks.Rule("<b>x", "<u>", ".")]}, [finding],
                           [["1", "<i>", "PASS", "0", "0"]], [["R1-1", "1", "<s>", "<em>"]])
        self.assertIn("<code>a.py</code> &lt;script&gt;", html)
        for raw in ("<script>", "<img", "<b>x", "<i>", "<u>", "<del>", "<s>", "<em>"):
            self.assertNotIn(raw, html)

    def test_open_items_come_first_and_skills_used_have_their_own_list(self):
        html = shown("t", "", {}, [ai_checks.Finding("done", "OK", "x"), ai_checks.Finding("open", "MISSING", "x")], [], [])
        self.assertLess(html.index("<strong>open"), html.index("<strong>done"))
        self.assertLess(html.index("<strong>open"), html.index("Skills used (1)"))
        self.assertLess(html.index("Skills used (1)"), html.index("<strong>done"))
        self.assertNotIn("Not used, with a reason", html)
        self.assertIn('aria-label="Skills: 1 of 2,', html)
        self.assertIn("No table of rounds", shown("t", "", {}, [ai_checks.Finding("review", "MISSING", "x")], [], []))

    def test_a_pull_request_with_no_files_still_has_a_page(self):
        self.assertIn('aria-label="Skills: 0 of 0,', shown("t", "", {}, [], [], []))

    def test_a_card_gives_the_reason_and_a_round_its_own_findings_without_file_names(self):
        html = shown("t", "", {"review": [REVIEW, REVIEW]}, [ai_checks.Finding("review", "OK", "x", "It was read twice.")],
                           [["1", "c1", "FAIL", "1", "0"], ["2", "c2", "PASS", "0", "0"]], [["R1-1", "1", "a bug", "FIXED"]])
        self.assertIn("<ul><li>a second look</li></ul>", html)
        self.assertNotIn("a.py", html)
        self.assertIn("Passed</span><span>It was read twice.</span>", html)
        first, second = html.split("Round 1")[1].split("Round 2")
        self.assertIn("a bug", first)
        self.assertIn("No findings listed", second)

    def test_a_round_is_shown_as_passed_only_when_nothing_is_open(self):
        for row, icon in [("PASS 0 0", "✅"), ("PASS 0 3", "❌"), ("FAIL 1 0", "❌"), ("pending", "⏳")]:
            cells = (row.split() + ["", ""])[:3]
            with self.subTest(row=row):
                html = shown("t", "", {}, [], [["1", "c", *cells]], [])
                self.assertIn(f'<span class="icon">{icon}</span>', html)
                self.assertEqual(row != "pending", "still open" in html)

    def test_a_cell_keeps_code_and_an_escaped_bar(self):
        self.assertEqual(["review", "Used: 12 cases in `ASpec`", "x `a|b`"], pr_body.split(r"| `review` | Used: 12 cases in `ASpec` | x `a\|b` |"))

    def test_a_report_shows_each_case_failures_first_without_where_it_was_met(self):
        requirements = "\n| ID | Requirement | Status | Met at | Proved by |\n|---|---|---|---|---|\n" \
                       "| Q-1 | An empty order is refused | PASS | `A.java:4` | sent one |\n| Q-2 | Only the owner sees it | **FAIL** | x | <i> |\n" \
                       "| Q-3 | | NOT IN SCOPE | | the next one |\n"
        html = shown("t", "", {}, [], [], [], [("Requirements", requirements), ("Tests", ""), ("Staging verification", "Not deployed yet.\n\n---\nfooter")],
                           [["Q-1", "PASS", "I sent an empty order and it was refused."]])
        self.assertIn("Requirements (1 failed, 1 not run or not in scope, 1 passed)", html)
        self.assertIn("1 failed under Requirements</p>", html)
        self.assertLess(html.index("Only the owner"), html.index("An empty order"))
        self.assertIn("<strong>Proved by</strong> sent one", html)
        self.assertIn("&lt;i&gt;", html)
        self.assertNotIn("A.java", html)
        self.assertIn("No report yet.", html)
        self.assertIn("Not deployed yet.</p>", html)

    def test_cards_of_one_section_share_a_name_so_one_is_open_at_a_time(self):
        table = "| ID | Requirement | Status |\n|---|---|---|\n| Q-1 | a | PASS |\n| Q-2 | b | PASS |\n"
        html = shown("t", "", {}, [ai_checks.Finding("x", "OK", "x")], [["1", "c", "PASS", "0", "0"]], [], [("Requirements", table)])
        self.assertEqual(2, html.count('<details name="Requirements">'))
        self.assertEqual((1, 1), (html.count('<details name="skills">'), html.count('<details name="rounds">')))

    def test_a_stage_table_opens_to_what_happened(self):
        html = shown("t", "", {}, [], [], [], [("Staging verification", "| Case | Result | Verdict |\n|---|---|---|\n| Accept | it closed | PASS |\n")], [["Accept", "PASS", "I accepted it and it closed."]])
        self.assertIn("(1 passed)", html)
        self.assertIn("<strong>Result</strong> it closed", html)

    def test_the_page_opens_with_a_tab_and_its_numbers_for_each_report(self):
        def table(*results):
            return "| ID | Result |\n|---|---|\n" + "".join(f"| C-{place} | {result} |\n" for place, result in enumerate(results))
        findings = [ai_checks.Finding("a", "OK", "x"), ai_checks.Finding("b", "MISSING", "x")]
        reports = [("Requirements", table("PASS", "FAIL", "PASS", "NOT IN SCOPE")), ("Tests", table("PASS")), ("Staging verification", "Not deployed yet.")]
        rounds, issues = [["1", "c", "FAIL", "2", "0"], ["2", "d", "PASS", "0", "0"]], [["R1-1", "1", "x", "FIXED"], ["R1-2", "1", "x", "FIXED (unverified)"]]
        html = shown("t", "", {}, findings, rounds, issues, reports, [["C-0", "PASS", "I tried it."]] * 2)
        for style, label in [("todo", "Skills: 1 of 2, accounted for"), ("todo", "Requirements: 1 of 3, 1 failed, 1 waiting, 1 not run or not in scope"),
                             ("ok", "Tests: 1 of 1, passed"), ("review", "Staging verification: 0 of 0, no report yet"), ("todo", "Findings fixed: 1 of 2, 2 rounds, passed")]:
            with self.subTest(label=label):
                self.assertRegex(html, f'<label class="{style}"><input (checked )?type="radio" name="tab" aria-label="{label}">')
        for finding, report, name in [(findings[1], reports[1], "Skills"), (findings[0], reports[1], "Skills"), (findings[0], reports[0], "Requirements")]:
            with self.subTest(opens=name, finding=finding.skill):
                html = shown("t", "", {}, [finding], [["1", "c", "PASS", "0", "0"]], [], [report], [["C-0", "PASS", "I tried it."]])
                self.assertEqual([name], re.findall(r'<input checked [^>]*aria-label="([\w ]+):', html))

    def test_the_page_opens_on_a_report_that_waits_for_the_reviewer(self):
        found = [ai_checks.Finding("a", "OK", "x")]
        html = shown("t", "", {}, found, [["1", "c", "PASS", "0", "0"]], [], [("Tests", "| Test | Result |\n|---|---|\n| a | PASS |")])
        self.assertEqual(["Tests"], re.findall(r'<input checked [^>]*aria-label="([\w ]+):', html))

    def test_a_change_that_needs_no_review_opens_on_its_skills(self):
        for skipped in ([], [ai_checks.Finding("review", "REVIEW", "a typo (user OK 2026-12-25)")]):
            with self.subTest(skipped=skipped):
                html = shown("t", "", {}, [ai_checks.Finding("pr-body", "OK", "x"), *skipped], [], [])
                self.assertIn('<label class="review"><input type="radio" name="tab" aria-label="Findings fixed: 0 of 0, no review needed">', html)
                self.assertEqual(["Skills"], re.findall(r'<input checked [^>]*aria-label="([\w ]+):', html))

    def test_every_finding_counted_is_shown(self):
        html = shown("t", "", {}, [], [["1", "c", "PASS", "0", "0"]], [["C-1", "/code-review", "a leak", "FIXED"]])
        self.assertIn("Findings fixed: 1 of 1", html)
        self.assertIn("a leak", html.split("Found outside the rounds")[1])
        self.assertNotIn("Found outside the rounds", shown("t", "", {}, [], [["1", "c", "FAIL", "1", "0"]], [["R1-1", "1", "a leak", "FIXED"]]))

    def test_two_cases_with_one_name_each_wait_for_their_pass(self):
        report = [("Tests", "| Test | What it proves | Result |\n|---|---|---|\n| a | b | PASS |\n| a | c | PASS |")]
        for count, said in [(1, "2 waiting for the reviewer"), (2, "2 passed")]:
            with self.subTest(count=count):
                self.assertIn(f"Tests ({said})", shown("t", "", {}, [], [], [], report, [["a", "PASS", "I ran it."]] * count))

    def test_a_result_that_says_neither_is_shown_as_unclear(self):
        html = shown("t", "", {}, [], [], [], [("Tests", "| Test | Result |\n|---|---|\n| a | it answered |\n| b | |")])
        self.assertIn("Tests: 0 of 2, 2 unclear", html)
        self.assertIn("it answered</span>", html)
        self.assertIn("No result</span>", html)

    def test_a_requirement_or_journey_not_tested_counts_as_one_to_fix(self):
        for report in ("Requirements", "Journeys"):
            with self.subTest(report=report):
                html = shown("t", "", {}, [], [], [], [(report, "| ID | Requirement | Status |\n|---|---|---|\n| Q-1 | x | NOT TESTED |\n| Q-2 | x | NOT IN SCOPE |")])
                self.assertIn(f"{report}: 0 of 1, 1 unclear", html)

    def test_the_checks_tab_lists_each_check_open_ones_first(self):
        html = shown("t", "", {}, [], [], [], checks=[Check("Bugs", "OK", "tried <b>"), Check("Removals", "SKIPPED", "nothing removed"), Check("Security", "MISSING", "no result")])
        self.assertIn("Checks: 1 of 2, 1 to fix, 1 do not apply", html)
        self.assertIn("tried &lt;b&gt;", html)
        self.assertEqual(["Security", "Bugs", "Removals"], re.findall(r'class="check">.*?<strong>(\w+)', html))

    def test_the_reviewer_decides_what_passed(self):
        report = [("Requirements", "| ID | Requirement | Status |\n|---|---|---|\n| Q-1 | locked | PASS |\n")]
        for entry, said in [(["Q-1", "PASS", "I tried it."], "1 passed"), (["Q-1", "FAIL", "It opened."], "1 failed"), (["Q-2", "PASS", "Another one."], "1 waiting for the reviewer")]:
            with self.subTest(entry=entry):
                html = shown("t", "", {}, [], [], [], report, [entry])
                self.assertIn(f"Requirements ({said})", html)
                self.assertEqual(entry[0] == "Q-1", entry[2] in html)
                self.assertEqual(said == "1 failed", "1 failed under Requirements" in html)

    def test_a_card_opens_to_its_proof_however_the_cell_writes_the_id(self):
        for cell, heading in [("ORD-2", "ORD-2"), ("**ORD-2**", "ORD-2"), ("[ORD-2](https://a.b)", "ORD-2, ORD-3")]:
            with self.subTest(cell=cell):
                html = shown("t", "", {}, [], [], [], [("Requirements", rows(["ID", "Result"], [[cell, "PASS"]])), ("Staging verification", f"### {heading}: Sent\nThe buyer sees the price.")])
                self.assertEqual(1, html.split('<div class="proof">')[1].split("</details>")[0].count("The buyer sees the price."))

    def test_icons_in_a_table_do_not_change_what_it_says(self):
        body = pr_body.clean("| Round | Verdict |\n|---|---|\n| 1 | ✅ PASS |\n| 2 | ⚠️ **x** |")
        self.assertEqual([["1", "PASS"], ["2", "**x**"]], pr_body.table(body, ["Round", "Verdict"]))

    def test_the_request_names_the_commit_and_carries_the_verdict_and_the_proof(self):
        image = "00000000-0000-4000-8000-000000000000"
        answer = io.BytesIO(b"sharp")
        answer.headers = Message()
        answer.headers["Content-Type"] = "image/png"
        body = ("Design: #12\n\n## Requirements\n| ID | Requirement | Status |\n|---|---|---|\n| ORD-2 | locked | PASS |\n\n## Staging verification\n"
                f"### ORD-2: A sent order is locked\n![The locked order](https://github.com/user-attachments/assets/{image})\n\n"
                "## Reviews\n| Entry | Verdict | Why |\n|---|---|---|\n| ORD-2 | PASS | I opened the picture and the order is locked. |\n\n"
                "| Round | Commit | Verdict | New findings | Still open |\n|---|---|---|---|---|\n| 1 | c4f3 | FAIL | 1 | 0 |\n\n"
                "| ID | Round | Finding | Status |\n|---|---|---|---|\n| R1-1 | 1 | the price could leak | FIXED |")
        with tempfile.TemporaryDirectory() as folder:
            event, files, html, artifact = (Path(folder) / name for name in ("event", "files", "html", "artifact"))
            event.write_text(json.dumps({"pull_request": {"title": "t", "body": body, "head": {"sha": "abc"}}}))
            files.write_text(json.dumps([{"filename": "docs/a.md", "status": "modified", "patch": "+x"}]))
            html.write_text(f'"https://private-user-images.githubusercontent.com/1/2-{image}.png?jwt=x"')
            with mock.patch.dict("os.environ", GITHUB_STEP_SUMMARY=str(Path(folder) / "summary")), redirect_stdout(io.StringIO()), \
                    mock.patch.object(evidence, "fetch", return_value=answer):
                ai_checks.main(event, files, html, artifact)
            request = json.loads(artifact.read_text())
        self.assertEqual(("embedded_html", "abc"), (request["type"], request["commit_oid"]))
        for part in ("I opened the picture and the order is locked.", "A sent order is locked", f"data:image/png;base64,{base64.b64encode(b'sharp').decode()}",
                     "Design: #12", "c4f3", "the price could leak"):
            with self.subTest(part=part):
                self.assertIn(part, request["body"])


if __name__ == "__main__":
    unittest.main()
